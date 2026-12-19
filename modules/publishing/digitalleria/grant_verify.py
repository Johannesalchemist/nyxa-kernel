#!/usr/bin/env python3
"""Human Gate grant verification for Digitalleria publishing. Same claim contract and canonical JSON as
modules/authority/admin-executor/admin_executor.py and the issuer (nyxa-human-authority-grant-v2, Ed25519), with
publishing-specific action/target. The grant binds to the exact package digest and the exact public target."""
import base64, hashlib, json, re

OPERATION = "nyxa-digitalleria-publish-v1"
ACTION = "digitalleria_article_publish"
CLAIMS = {"schema", "grant_id", "issuer", "principal", "credential_fingerprint", "action", "target", "artifact_sha256", "artifact_path",
          "nonce", "issued_at", "expires_at", "max_executions", "audit_correlation", "transaction_digest", "user_verification", "origin", "rp_id"}
TX_FIELDS = ("operation_id", "action", "target", "artifact_sha256", "artifact_path", "display", "ttl_seconds")
SUBJECT_FIELDS = set(TX_FIELDS) | {"proposal_id", "proposal_expires_at"}
HEX = re.compile(r"^[0-9a-f]{64}$"); UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")

class Denied(Exception):
    pass

def canonical(v):
    if isinstance(v, list): return "[" + ",".join(canonical(x) for x in v) + "]"
    if isinstance(v, dict): return "{" + ",".join(json.dumps(k, ensure_ascii=False, separators=(",", ":")) + ":" + canonical(v[k]) for k in sorted(v)) + "}"
    return json.dumps(v, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
sha = lambda b: hashlib.sha256(b).hexdigest()

def target_for(host, category, slug):
    return f"digitalleria:{host}:/{category}/{slug}"

def verify(envelope, subject, *, package_digest, target, public_key, now):
    """Raises Denied(reason) or returns claims. The subject is the exact offer the owner confirmed (persisted by the gate)."""
    if not isinstance(envelope, dict) or set(envelope) != {"algorithm", "claims", "signature"} or envelope["algorithm"] != "Ed25519": raise Denied("envelope_invalid")
    c = envelope["claims"]
    if not isinstance(c, dict) or set(c) != CLAIMS: raise Denied("claims_invalid")
    if not isinstance(subject, dict) or set(subject) != SUBJECT_FIELDS: raise Denied("subject_invalid")
    if subject["operation_id"] != OPERATION or subject["action"] != ACTION: raise Denied("subject_scope_invalid")
    if subject["target"] != target or c["target"] != target: raise Denied("target_mismatch")
    if subject["artifact_sha256"] != package_digest or c["artifact_sha256"] != package_digest: raise Denied("content_changed_after_approval")
    if (c["schema"] != "nyxa-human-authority-grant-v2" or c["issuer"] != "webauthn://auth.future24.eu" or c["principal"] != "nyxa-owner" or
        c["origin"] != "https://auth.future24.eu" or c["rp_id"] != "auth.future24.eu" or c["user_verification"] is not True or c["max_executions"] != 1 or
        c["action"] != ACTION or c["artifact_path"] != subject["artifact_path"] or c["transaction_digest"] != sha(canonical(subject).encode()) or
        not UUID.fullmatch(str(c["grant_id"])) or not isinstance(c["nonce"], str) or not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", c["nonce"]) or
        not HEX.fullmatch(str(c["credential_fingerprint"])) or not UUID.fullmatch(str(subject["proposal_id"]))):
        raise Denied("grant_scope_invalid")
    if (type(c["issued_at"]) is not int or type(c["expires_at"]) is not int or c["issued_at"] > now + 30 or c["expires_at"] <= now or c["expires_at"] <= c["issued_at"] or c["issued_at"] < now - 300 or
        c["expires_at"] - c["issued_at"] > min(300, int(subject["ttl_seconds"]))): raise Denied("grant_expired_or_time_invalid")
    sig = envelope["signature"]
    if not isinstance(sig, str) or not re.fullmatch(r"[A-Za-z0-9_-]{86}", sig): raise Denied("signature_encoding")
    try: public_key.verify(base64.urlsafe_b64decode(sig + "=="), canonical(c).encode())
    except Exception: raise Denied("signature_invalid")
    return c
