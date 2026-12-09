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


if __name__ == "__main__":
    unittest.main()
