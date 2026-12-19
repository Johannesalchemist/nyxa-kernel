#!/usr/bin/env python3
"""NYXA mobile gateway: governed Sophia brain access for enrolled Android devices (Server B).

Security model
  * Device identity: an EC P-256 key pair generated in the Android Keystore (non-exportable). The APK contains no
    secret; the device sends only its public key at enrollment.
  * Enrollment: POST /v1/enroll stores a PENDING record and returns an enrollment id + short code shown on the phone.
    The gateway itself can never approve: approvals and revocations are files in root-owned directories that only the
    admin executor writes after a passkey-approved admin bundle (Human Gate). The gateway user can only read them.
  * Every request is signed: ECDSA-SHA256 over "METHOD\nPATH\nTIMESTAMP\nNONCE\nSHA256(body)". Timestamp window
    +-120 s, nonces single-use, per-device rate limit, approval expiry, revocation checked on every request.
  * Transport: binds to 127.0.0.1 only; TLS terminates at the existing Caddy (HTTPS only, HSTS).
  * Upstream: the existing Room brain (POST /api/room/message) with a dedicated service identity read from a
    root-owned credential file at start. Replies are returned with source NYXA_SOPHIA_BRAIN plus provenance;
    an upstream failure is reported as failure, never replaced by a generated answer.
"""
import base64, hashlib, http.server, json, os, re, secrets, threading, time, urllib.request
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

STATE = os.environ.get("MG_STATE", "/var/lib/nyxa-mobile-gateway")      # gateway-writable: pending/, nonces
GRANTS = os.environ.get("MG_GRANTS", "/etc/nyxa-mobile-gateway/grants")  # root-owned: approved/<device>.json, revoked/<device>.json
BIND = ("127.0.0.1", int(os.environ.get("MG_PORT", "7103")))
UPSTREAM = os.environ.get("MG_UPSTREAM", "http://127.0.0.1:3000/api/room/message")
CRED_FILE = os.environ.get("MG_UPSTREAM_CREDENTIAL_FILE", "/etc/nyxa-mobile-gateway/upstream.credential")
WINDOW, RATE, MAX_BODY, MAX_PENDING = 120, 20, 16 * 1024, 20
MAX_AUDIT, ENROLL_PER_MIN, MAX_CONN, PENDING_TTL = 20 * 1024 * 1024, 10, 32, 900   # pending enrollments expire after 15 min   # disk / enrollment-flood / thread exhaustion caps
DEVICE = re.compile(r"^[a-f0-9]{64}$")
lock = threading.Lock(); seen = {}; hits = {}; enroll_hits = []
conns = threading.BoundedSemaphore(MAX_CONN)


def device_id(pub_der: bytes) -> str:
    return hashlib.sha256(pub_der).hexdigest()


def canonical(method, path, ts, nonce, body: bytes) -> bytes:
    return f"{method}\n{path}\n{ts}\n{nonce}\n{hashlib.sha256(body).hexdigest()}".encode()


def load_json(p):
    try:
        with open(p) as f: return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError): return None


def grant_for(dev, now=None):
    """Return (grant, reason). A grant is valid only if approved, unexpired, scoped for chat and not revoked."""
    now = now or time.time()
    if load_json(f"{GRANTS}/revoked/{dev}.json") is not None: return None, "revoked"
    g = load_json(f"{GRANTS}/approved/{dev}.json")
    if not g: return None, "not_approved"
    if g.get("device_id") != dev: return None, "grant_mismatch"
    # Grants are durable: either explicitly permanent (until revoked) or time-limited. Revocation always wins (checked above).
    if g.get("permanent") is not True and float(g.get("expires_at", 0)) < now: return None, "expired"
    if "chat" not in g.get("scopes", []): return None, "scope"
    return g, "ok"


def verify_request(method, path, headers, body, now=None):
    """Pure verification used by the HTTP handler and the tests. Returns (device, grant) or raises PermissionError."""
    now = now or time.time()
    dev = headers.get("X-Device-Id", ""); ts = headers.get("X-Timestamp", ""); nonce = headers.get("X-Nonce", "")
    sig = headers.get("X-Signature", "")
    if not DEVICE.match(dev) or not re.fullmatch(r"\d{10}", ts) or not re.fullmatch(r"[A-Za-z0-9_-]{16,64}", nonce):
        raise PermissionError("malformed")
    if abs(now - int(ts)) > WINDOW: raise PermissionError("stale")
    g, why = grant_for(dev, now)
    if not g: raise PermissionError(why)
    pub = serialization.load_der_public_key(base64.b64decode(g["public_key"]))
    if not isinstance(pub, ec.EllipticCurvePublicKey) or pub.curve.name != "secp256r1": raise PermissionError("key_type")
    if device_id(base64.b64decode(g["public_key"])) != dev: raise PermissionError("grant_mismatch")
    try: pub.verify(base64.b64decode(sig), canonical(method, path, ts, nonce, body), ec.ECDSA(hashes.SHA256()))
    except (InvalidSignature, ValueError): raise PermissionError("signature")
    with lock:
        for k in [k for k, t in seen.items() if t < now - 2 * WINDOW]: seen.pop(k)
        if (dev, nonce) in seen: raise PermissionError("replay")
        seen[(dev, nonce)] = now
        h = [t for t in hits.get(dev, []) if t > now - 60]
        if len(h) >= RATE: raise PermissionError("rate")
        hits[dev] = h + [now]
    return dev, g


def enroll(body: dict):
    pub_b64 = str(body.get("public_key", ""))
    der = base64.b64decode(pub_b64, validate=True)
    pub = serialization.load_der_public_key(der)
    if not isinstance(pub, ec.EllipticCurvePublicKey) or pub.curve.name != "secp256r1": raise ValueError("EC P-256 key required")
    dev = device_id(der); label = re.sub(r"[^A-Za-z0-9 ._-]", "", str(body.get("label", "android")))[:40]
    rec = {"enrollment_id": "enr-" + secrets.token_hex(8), "device_id": dev, "public_key": pub_b64, "label": label,
           "code": secrets.token_hex(3).upper(), "requested_at": int(time.time()), "state": "PENDING"}
    rec["expires_at"] = rec["requested_at"] + PENDING_TTL
    os.makedirs(f"{STATE}/pending", exist_ok=True)
    purge_pending()
    old = load_json(f"{STATE}/pending/{dev}.json")
    if old:  # stable record: re-enrolling must not rotate the code the owner's approval bundle pins
        return {k: old[k] for k in ("enrollment_id", "device_id", "code", "state", "expires_at")}
    with lock:
        now = time.time(); enroll_hits[:] = [t for t in enroll_hits if t > now - 60]
        if len(enroll_hits) >= ENROLL_PER_MIN: raise ValueError("enrollment rate limit")
        enroll_hits.append(now)
    if len(os.listdir(f"{STATE}/pending")) >= MAX_PENDING:
        raise ValueError("too many pending enrollments")
    tmp = f"{STATE}/pending/.{dev}.tmp"
    with open(tmp, "w") as f: json.dump(rec, f)
    os.replace(tmp, f"{STATE}/pending/{dev}.json")
    return {k: rec[k] for k in ("enrollment_id", "device_id", "code", "state", "expires_at")}


def purge_pending(now=None):
    """Delete pending enrollments older than PENDING_TTL (never touches grants). Returns the number removed."""
    now = now or time.time(); n = 0; d = f"{STATE}/pending"
    try: names = os.listdir(d)
    except FileNotFoundError: return 0
    for f in names:
        r = load_json(f"{d}/{f}") if f.endswith(".json") and not f.startswith(".") else None
        if f.startswith(".") or r is None or float(r.get("requested_at", 0)) + PENDING_TTL < now:
            try: os.unlink(f"{d}/{f}"); n += 1
            except OSError: pass
    return n


def upstream_reply(message: str, dev: str):
    cred = open(CRED_FILE).read().strip()
    req = urllib.request.Request(UPSTREAM, method="POST", data=json.dumps({"message": message, "channel": "nyxa-mobile",
                                 "device": dev[:16]}).encode(), headers={"Content-Type": "application/json", "Authorization": "Bearer " + cred})
    with urllib.request.urlopen(req, timeout=60) as r: data = json.loads(r.read(256 * 1024))
    return parse_room_reply(data)


def parse_room_reply(data):
    """Room answers {ok, responses:[{agent, agentKey, message}]}. Returns (text, agents); never invents content."""
    parts = [(str(r.get("agent") or r.get("agentKey") or "?"), r.get("message")) for r in data.get("responses") or []
             if isinstance(r, dict) and isinstance(r.get("message"), str) and r["message"].strip()]
    if not parts: raise RuntimeError("upstream returned no reply")
    text = parts[0][1] if len(parts) == 1 else "\n\n".join(f"{a}: {m}" for a, m in parts)
    return text, [a for a, _ in parts]


def audit(rec):
    rec["at"] = int(time.time()); p = f"{STATE}/audit.jsonl"
    with lock:
        try:
            if os.path.getsize(p) > MAX_AUDIT: os.replace(p, p + ".1")   # bounded: unauthenticated denials cannot fill the disk
        except FileNotFoundError: pass
        with open(p, "a") as f: f.write(json.dumps(rec) + "\n")


def credential_days_left():
    """Days until the upstream service identity expires (decoded, not verified; never returns the token). None if unreadable."""
    try:
        t = open(CRED_FILE).read().strip().split(".")[1]; t += "=" * (-len(t) % 4)
        return int((json.loads(base64.urlsafe_b64decode(t))["exp"] - time.time()) // 86400)
    except Exception: return None


class H(http.server.BaseHTTPRequestHandler):
    timeout = 10   # slow clients cannot hold a thread

    def handle(self):
        if not conns.acquire(blocking=False):
            try: self.request.sendall(b"HTTP/1.1 503 Service Unavailable\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            except OSError: pass
            return
        try: super().handle()
        except OSError: pass
        finally: conns.release()

    def j(self, n, o):
        b = json.dumps(o).encode(); self.send_response(n); self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def body(self):
        n = int(self.headers.get("Content-Length", "0"))
        if n <= 0 or n > MAX_BODY: raise ValueError("body size")
        return self.rfile.read(n)

    def do_GET(self):
        if self.path == "/v1/health": return self.j(200, {"ok": True, "service": "nyxa-mobile-gateway", "scope": "liveness_only", "credential_days_left": credential_days_left()})
        return self.j(404, {"error": "not found"})

    def do_POST(self):
        try:
            raw = self.body()
            if self.path == "/v1/enroll":
                r = enroll(json.loads(raw)); audit({"event": "enroll", "device": r["device_id"], "enrollment": r["enrollment_id"]})
                return self.j(202, r)
            if self.path == "/v1/status":   # signed, no upstream call: lets the app show PENDING / ACTIVE / REVOKED without spending a chat turn
                try: dev, g = verify_request("POST", self.path, self.headers, raw)
                except PermissionError as e:
                    return self.j(401 if str(e) in ("signature", "stale", "malformed", "replay") else 403, {"error": str(e)})
                return self.j(200, {"ok": True, "state": "ACTIVE", "grant_id": g.get("grant_id"), "permanent": g.get("permanent") is True,
                                    "expires_at": None if g.get("permanent") is True else g.get("expires_at"), "server_time": int(time.time())})
            if self.path == "/v1/chat":
                try: dev, g = verify_request("POST", self.path, self.headers, raw)
                except PermissionError as e:
                    audit({"event": "deny", "reason": str(e), "device": self.headers.get("X-Device-Id", "")[:64]})
                    return self.j(401 if str(e) in ("signature", "stale", "malformed", "replay") else 403, {"error": str(e)})
                msg = str(json.loads(raw).get("message", "")).strip()[:4000]
                if not msg: return self.j(400, {"error": "message required"})
                try: text, agents = upstream_reply(msg, dev)
                except Exception as e:
                    audit({"event": "upstream_fail", "device": dev, "error": type(e).__name__}); return self.j(502, {"error": "sophia brain unavailable"})
                audit({"event": "chat", "device": dev, "grant": g.get("grant_id"), "in_sha256": hashlib.sha256(msg.encode()).hexdigest(),
                       "out_sha256": hashlib.sha256(text.encode()).hexdigest()})
                return self.j(200, {"source": "NYXA_SOPHIA_BRAIN", "message": text,
                                    "provenance": {"gateway": "nyxa-mobile-gateway", "grant_id": g.get("grant_id"), "upstream": "room/message", "agents": agents,
                                                   "at": int(time.time())}})
            return self.j(404, {"error": "not found"})
        except (ValueError, json.JSONDecodeError) as e:
            return self.j(400, {"error": str(e)[:200]})

    def log_message(self, *a): pass


def _purge_loop():
    while True:
        try:
            n = purge_pending()
            if n: audit({"event": "pending_expired", "count": n})
        except Exception: pass
        time.sleep(60)


if __name__ == "__main__":
    os.makedirs(STATE, exist_ok=True)
    threading.Thread(target=_purge_loop, daemon=True).start()
    http.server.ThreadingHTTPServer(BIND, H).serve_forever()
