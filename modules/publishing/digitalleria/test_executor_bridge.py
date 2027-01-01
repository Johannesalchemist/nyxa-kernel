"""Executor bridge (Server B) end-to-end in isolation: stage -> (gate grant) -> ship -> Server A publisher.receive -> receipt."""
import io, json, os, shutil, sys, tempfile, time, unittest
from pathlib import Path
import test_publishing as TPUB  # sets up isolated pages root, lock, state, test gate key and DGL_PUBLISH_HOST
import executor_bridge as EB, publisher as P, article_package as AP

class Bridge(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp(dir=TPUB.T)); [ (self.t / d).mkdir() for d in ("outbox", "store", "inbox", "issued", "subjects", "ledger", "receipts") ]
    def submit(self, slug):
        src = TPUB.make_pkg(slug=slug); dst = self.t / "outbox" / slug; shutil.copytree(src, dst)
        if os.geteuid() == 0: [os.chown(p, 1000, 1000) for p in dst.iterdir()]
        (dst / "READY").write_text("1"); return src
    def test_stage_validates_and_requests_approval(self):
        self.submit("bridge-ok"); [r] = EB.stage(self.t / "outbox", self.t / "store", self.t / "inbox")
        self.assertIn("package", r, r); req = json.loads(next((self.t / "inbox").iterdir()).read_text())
        self.assertEqual(req["operation"], "nyxa-digitalleria-publish-v1"); self.assertEqual(req["target"], "digitalleria:test-host-a:/digitalleria-dialogues/bridge-ok")
        self.assertEqual(AP.digest(self.t / "store" / r["package"]), r["package"]); self.assertEqual(list((self.t / "outbox").iterdir()), [])
    def test_stage_refuses_symlink_and_invalid(self):
        d = self.t / "outbox" / "evil"; d.mkdir(); os.symlink("/etc/passwd", d / "manifest.json"); (d / "READY").write_text("1")
        [r] = EB.stage(self.t / "outbox", self.t / "store", self.t / "inbox"); self.assertIn("error", r); self.assertEqual(list((self.t / "inbox").iterdir()), [])
    def test_ship_end_to_end_once_and_tamper_detected(self):
        # the transport path never skips the host check and uses the fixed trust anchor: emulate a real host identity
        import socket; host = socket.gethostname(); old = (P.HOST, EB.PUBLISH_HOST, P.INSTALL)
        P.HOST = EB.PUBLISH_HOST = host; os.environ["DGL_PUBLISH_UID"] = str(os.geteuid())
        inst = Path(tempfile.mkdtemp(dir=TPUB.T)); (inst / "state").mkdir(); shutil.copy(TPUB.T / "gate.pem", inst / "state" / "human-gate-public.pem"); P.INSTALL = inst
        self.addCleanup(lambda: (setattr(P, "HOST", old[0]), setattr(EB, "PUBLISH_HOST", old[1]), setattr(P, "INSTALL", old[2])))
        self.submit("bridge-e2e"); [r] = EB.stage(self.t / "outbox", self.t / "store", self.t / "inbox"); pkg = self.t / "store" / r["package"]
        g, s = TPUB.grant_for(pkg); (self.t / "issued" / f"{g['claims']['grant_id']}.json").write_text(json.dumps(g)); (self.t / "subjects" / f"{g['claims']['grant_id']}.json").write_text(json.dumps(s))
        def transport(payload, cfg):  # stands in for the ssh forced command: Server A publisher.receive
            out = io.StringIO(); orig = P.verify; P.verify = lambda pkg, fetch=None: {"verified": True, "findings": []}
            try: res = P.receive(io.StringIO(payload.decode()))
            except Exception as e: res = {"refused": str(e)}
            finally: P.verify = orig; os.environ.pop("DGL_TRANSPORT", None)
            return json.dumps(res).encode()
        [rc] = EB.ship(self.t / "issued", self.t / "subjects", self.t / "ledger", self.t / "receipts", self.t / "store", {}, transport)
        self.assertEqual(rc["status"], "PUBLISHED", rc); self.assertTrue((TPUB.T / "pages" / "digitalleria-dialogues" / "bridge-e2e").exists())
        self.assertEqual(EB.ship(self.t / "issued", self.t / "subjects", self.t / "ledger", self.t / "receipts", self.t / "store", {}, transport), [])  # never twice
        # a second grant for a package whose staged copy was altered -> refused before any transport
        self.submit("bridge-tamper"); [r2] = EB.stage(self.t / "outbox", self.t / "store", self.t / "inbox"); p2 = self.t / "store" / r2["package"]
        g2, s2 = TPUB.grant_for(p2); (p2 / "de.md").write_text("tampered"); (self.t / "issued" / f"{g2['claims']['grant_id']}.json").write_text(json.dumps(g2)); (self.t / "subjects" / f"{g2['claims']['grant_id']}.json").write_text(json.dumps(s2))
        [rc2] = EB.ship(self.t / "issued", self.t / "subjects", self.t / "ledger", self.t / "receipts", self.t / "store", {}, lambda *a: self.fail("transport must not run"))
        self.assertEqual((rc2["status"], rc2["reason"]), ("FAILED", "staged_package_mismatch"))
    def test_non_publish_grants_ignored(self):
        (self.t / "issued" / "x.json").write_text(json.dumps({"claims": {"action": "nyxa_admin_bundle_apply", "grant_id": "0"}}))
        self.assertEqual(EB.ship(self.t / "issued", self.t / "subjects", self.t / "ledger", self.t / "receipts", self.t / "store", {}, lambda *a: self.fail()), [])

if __name__ == "__main__": unittest.main()
