import base64, importlib, json, os, sys, tempfile, time, unittest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec


def load(tmp):
    os.environ["MG_STATE"] = tmp + "/state"; os.environ["MG_GRANTS"] = tmp + "/grants"
    sys.path.insert(0, os.path.dirname(__file__))
    import mobile_gateway as mg
    return importlib.reload(mg)


class GatewayTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(); self.mg = load(self.tmp)
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.der = self.key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
        self.dev = self.mg.device_id(self.der)

    def approve(self, **over):
        os.makedirs(self.tmp + "/grants/approved", exist_ok=True)
        g = {"grant_id": "g1", "device_id": self.dev, "public_key": base64.b64encode(self.der).decode(),
             "scopes": ["chat"], "expires_at": time.time() + 3600, **over}
        json.dump(g, open(f"{self.tmp}/grants/approved/{self.dev}.json", "w"))

    def signed(self, body=b'{"message":"hi"}', ts=None, nonce=None, key=None):
        ts = str(int(ts or time.time())); nonce = nonce or base64.urlsafe_b64encode(os.urandom(16)).decode().rstrip("=")
        sig = (key or self.key).sign(self.mg.canonical("POST", "/v1/chat", ts, nonce, body), ec.ECDSA(hashes.SHA256()))
        return {"X-Device-Id": self.dev, "X-Timestamp": ts, "X-Nonce": nonce, "X-Signature": base64.b64encode(sig).decode()}, body

    def deny(self, reason, h, b):
        with self.assertRaises(PermissionError) as c: self.mg.verify_request("POST", "/v1/chat", h, b)
        self.assertEqual(reason, str(c.exception))

    def test_enroll_is_pending_and_cannot_self_approve(self):
        r = self.mg.enroll({"public_key": base64.b64encode(self.der).decode(), "label": "Pixel"})
        self.assertEqual("PENDING", r["state"]); self.assertEqual(self.dev, r["device_id"])
        self.deny("not_approved", *self.signed())

    def test_valid_signed_request_passes_once(self):
        self.approve(); h, b = self.signed()
        self.assertEqual(self.dev, self.mg.verify_request("POST", "/v1/chat", h, b)[0])
        self.deny("replay", h, b)

    def test_rejections(self):
        self.approve()
        self.deny("stale", *self.signed(ts=time.time() - 600))
        h, b = self.signed(); self.deny("signature", h, b'{"message":"tampered"}')
        self.deny("signature", *self.signed(key=ec.generate_private_key(ec.SECP256R1())))

    def test_revocation_expiry_scope(self):
        self.approve(expires_at=time.time() - 1); self.deny("expired", *self.signed())
        self.approve(scopes=["read"]); self.deny("scope", *self.signed())
        self.approve(); os.makedirs(self.tmp + "/grants/revoked", exist_ok=True)
        open(f"{self.tmp}/grants/revoked/{self.dev}.json", "w").write("{}"); self.deny("revoked", *self.signed())

    def test_rate_limit(self):
        self.approve()
        for _ in range(self.mg.RATE): self.mg.verify_request("POST", "/v1/chat", *self.signed())
        self.deny("rate", *self.signed())

    def test_room_reply_parsing_never_invents(self):
        self.assertEqual(("Hallo", ["Sophia"]), self.mg.parse_room_reply({"responses": [{"agent": "Sophia", "message": "Hallo"}]}))
        t, a = self.mg.parse_room_reply({"responses": [{"agent": "Sophia", "message": "A"}, {"agent": "Oracle", "message": "B"}]})
        self.assertEqual(["Sophia", "Oracle"], a); self.assertIn("Oracle: B", t)
        for bad in ({}, {"responses": []}, {"responses": [{"agent": "x", "message": "  "}]}, {"error": "x"}):
            with self.assertRaises(RuntimeError): self.mg.parse_room_reply(bad)

    def test_non_p256_key_refused_at_enroll(self):
        k = ec.generate_private_key(ec.SECP384R1()).public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
        with self.assertRaises(ValueError): self.mg.enroll({"public_key": base64.b64encode(k).decode()})

    def test_parallel_replay_exactly_one_wins(self):
        import threading
        self.approve(); h, b = self.signed(); res = []
        def go():
            try: self.mg.verify_request("POST", "/v1/chat", h, b); res.append("ok")
            except PermissionError as e: res.append(str(e))
        ts = [threading.Thread(target=go) for _ in range(16)]
        [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(1, res.count("ok")); self.assertEqual(15, res.count("replay"))

    def test_parallel_rate_limit_holds(self):
        import threading
        self.approve(); res = []
        def go():
            h, b = self.signed()
            try: self.mg.verify_request("POST", "/v1/chat", h, b); res.append("ok")
            except PermissionError as e: res.append(str(e))
        ts = [threading.Thread(target=go) for _ in range(40)]
        [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(self.mg.RATE, res.count("ok")); self.assertEqual(40 - self.mg.RATE, res.count("rate"))

    def test_revocation_takes_effect_on_next_request(self):
        self.approve(); self.mg.verify_request("POST", "/v1/chat", *self.signed())
        os.makedirs(self.tmp + "/grants/revoked", exist_ok=True)
        json.dump({"device_id": self.dev}, open(f"{self.tmp}/grants/revoked/{self.dev}.json", "w"))
        self.deny("revoked", *self.signed())

    def test_permanent_grant_has_no_expiry_but_is_revocable(self):
        self.approve(permanent=True, expires_at=0)
        self.mg.verify_request("POST", "/v1/chat", *self.signed())
        self.assertEqual("ok", self.mg.grant_for(self.dev, time.time() + 10 * 365 * 86400)[1])
        os.makedirs(self.tmp + "/grants/revoked", exist_ok=True)
        json.dump({}, open(f"{self.tmp}/grants/revoked/{self.dev}.json", "w"))
        self.assertEqual("revoked", self.mg.grant_for(self.dev)[1])

    def test_no_escalation_foreign_grant_or_other_scope(self):
        other = ec.generate_private_key(ec.SECP256R1())
        oder = other.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
        self.approve(public_key=base64.b64encode(oder).decode())      # grant file carries another device's key
        self.deny("grant_mismatch", *self.signed())
        self.approve(scopes=["admin"]); self.deny("scope", *self.signed())
        self.approve(); h, b = self.signed(); h["X-Device-Id"] = "../" * 21 + "a"; self.deny("malformed", h, b)

    def test_enroll_code_is_stable_and_flood_is_capped(self):
        a = self.mg.enroll({"public_key": base64.b64encode(self.der).decode()})
        b = self.mg.enroll({"public_key": base64.b64encode(self.der).decode()})
        self.assertEqual(a["code"], b["code"])                         # re-enroll cannot rotate the pinned code
        n = 0
        with self.assertRaises(ValueError):
            for _ in range(self.mg.MAX_PENDING + self.mg.ENROLL_PER_MIN + 5):
                k = ec.generate_private_key(ec.SECP256R1()); d = k.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
                self.mg.enroll({"public_key": base64.b64encode(d).decode()}); n += 1
        self.assertLessEqual(n, self.mg.ENROLL_PER_MIN)

    def test_audit_is_bounded_and_credential_days(self):
        self.mg.MAX_AUDIT = 200; os.makedirs(self.tmp + "/state", exist_ok=True)
        for i in range(50): self.mg.audit({"event": "deny", "i": i})
        self.assertLess(os.path.getsize(self.tmp + "/state/audit.jsonl"), 600)
        payload = base64.urlsafe_b64encode(json.dumps({"exp": int(time.time()) + 20 * 86400 + 60}).encode()).decode().rstrip("=")
        open(self.tmp + "/cred", "w").write("x." + payload + ".y"); self.mg.CRED_FILE = self.tmp + "/cred"
        self.assertEqual(20, self.mg.credential_days_left()); self.mg.CRED_FILE = self.tmp + "/none"
        self.assertIsNone(self.mg.credential_days_left())

    def test_pending_expires_after_15_minutes_and_grants_survive(self):
        r = self.mg.enroll({"public_key": base64.b64encode(self.der).decode()})
        self.assertEqual(900, r["expires_at"] - json.load(open(f"{self.tmp}/state/pending/{self.dev}.json"))["requested_at"])
        self.assertEqual(0, self.mg.purge_pending(time.time() + 600))          # 10 min: still there
        self.approve()
        self.assertEqual(1, self.mg.purge_pending(time.time() + 901))          # 15 min+: removed
        self.assertFalse(os.path.exists(f"{self.tmp}/state/pending/{self.dev}.json"))
        self.assertTrue(os.path.exists(f"{self.tmp}/grants/approved/{self.dev}.json"))   # approvals are never purged
        r2 = self.mg.enroll({"public_key": base64.b64encode(self.der).decode()})        # re-enroll after expiry gets a fresh record
        self.assertEqual("PENDING", r2["state"])

    def test_http_end_to_end_enroll_status_chat_with_fake_upstream(self):
        import http.server, threading, urllib.request, urllib.error
        class Up(http.server.BaseHTTPRequestHandler):
            def do_POST(s):
                assert s.headers["Authorization"] == "Bearer test-cred"
                b = json.dumps({"ok": True, "responses": [{"agent": "Sophia", "message": "Hallo Johannes"}]}).encode()
                s.send_response(200); s.send_header("Content-Length", str(len(b))); s.end_headers(); s.wfile.write(b)
            def log_message(s, *a): pass
        up = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Up); threading.Thread(target=up.serve_forever, daemon=True).start()
        open(self.tmp + "/cred", "w").write("test-cred")
        self.mg.UPSTREAM = f"http://127.0.0.1:{up.server_address[1]}/"; self.mg.CRED_FILE = self.tmp + "/cred"
        gw = http.server.ThreadingHTTPServer(("127.0.0.1", 0), self.mg.H); threading.Thread(target=gw.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{gw.server_address[1]}"
        def call(path, body, headers=None):
            rq = urllib.request.Request(base + path, data=body, headers={"Content-Type": "application/json", **(headers or {})}, method="POST")
            try:
                with urllib.request.urlopen(rq, timeout=5) as r: return r.status, json.loads(r.read())
            except urllib.error.HTTPError as e: return e.code, json.loads(e.read())
        def signed_call(path, body):
            ts = str(int(time.time())); nonce = base64.urlsafe_b64encode(os.urandom(16)).decode().rstrip("=")
            sig = self.key.sign(self.mg.canonical("POST", path, ts, nonce, body), ec.ECDSA(hashes.SHA256()))
            return call(path, body, {"X-Device-Id": self.dev, "X-Timestamp": ts, "X-Nonce": nonce, "X-Signature": base64.b64encode(sig).decode()})
        code, r = call("/v1/enroll", json.dumps({"public_key": base64.b64encode(self.der).decode(), "label": "Pixel"}).encode())
        self.assertEqual((202, "PENDING"), (code, r["state"]))
        self.assertEqual(403, signed_call("/v1/status", b"{}")[0])                      # pending is not approved
        self.assertEqual(401, call("/v1/chat", b'{"message":"x"}')[0])                  # unsigned
        self.approve(permanent=True, expires_at=0)
        code, r = signed_call("/v1/status", b"{}"); self.assertEqual((200, "ACTIVE", True), (code, r["state"], r["permanent"]))
        code, r = signed_call("/v1/chat", b'{"message":"Hallo"}')
        self.assertEqual((200, "NYXA_SOPHIA_BRAIN", "Hallo Johannes"), (code, r["source"], r["message"]))
        gw.shutdown(); up.shutdown()

    def test_canonical_golden_shared_with_android_client(self):
        # The same literal is asserted in the Android unit test (GatewayProtocolTest); both sides must sign exactly these bytes.
        self.assertEqual('POST\n/v1/chat\n1700000000\nAAAAAAAAAAAAAAAAAAAAAA\n25e238f65eecac838e9480ae7b7d81a48922ed52858dc691c73d3efdb06d5ca5'.encode(), self.mg.canonical("POST", "/v1/chat", "1700000000", "AAAAAAAAAAAAAAAAAAAAAA", b'{"message":"Hallo"}'))

if __name__ == "__main__":
    unittest.main()
