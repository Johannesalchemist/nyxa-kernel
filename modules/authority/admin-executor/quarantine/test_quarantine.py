"""Regression tests for the quarantine patch against the exact live runner (stubbed crypto/executor imports, real stage logic)."""
import json, os, sys, tempfile, types, unittest, importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.modules["cryptography"] = types.ModuleType("cryptography"); haz = types.ModuleType("cryptography.hazmat"); prim = types.ModuleType("cryptography.hazmat.primitives")
prim.serialization = types.SimpleNamespace(); sys.modules["cryptography.hazmat"] = haz; sys.modules["cryptography.hazmat.primitives"] = prim
sys.modules["admin_executor"] = types.SimpleNamespace(OPERATION="nyxa-admin-bundle-v1", ACTION="nyxa_admin_bundle_apply")
def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / name); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
R = load("admin_runner.quarantine.py")
ROOT = os.geteuid() == 0
class T(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()); [(self.d / n).mkdir() for n in ("inbox", "store", "pub", "ledger", "q")]
        os.chmod(self.d / "ledger", 0o700); os.chmod(self.d / "q", 0o700)
    def sub(self, name, display="ok", body=b"#!/bin/bash\necho hi\n"):
        (self.d / "inbox" / f"{name}.sh").write_bytes(body); (self.d / "inbox" / f"{name}.json").write_text(json.dumps({"display": display}))
        if ROOT:   # the runner refuses root-owned submissions (no laundering); simulate the unprivileged submitter
            for s in (".sh", ".json"): os.chown(self.d / "inbox" / f"{name}{s}", 65534, 65534)
    def run_stage(self, q=True): return R.stage(self.d / "inbox", self.d / "store", self.d / "pub", self.d / "ledger", self.d / "q" if q else None)
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_rejected_display_is_quarantined_inbox_empty(self):
        self.sub("bad", display="x" * 401); out = self.run_stage()
        self.assertEqual(out[0]["error"], "display_invalid"); self.assertIn("quarantined", out[0])
        self.assertEqual(list((self.d / "inbox").iterdir()), [])                      # no retrigger loop
        q = sorted(p.name for p in (self.d / "q").iterdir()); self.assertEqual(len(q), 3); self.assertTrue(any(n.endswith(".reason.json") for n in q))
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_resubmitted_same_sha_is_quarantined(self):
        self.sub("a"); self.assertIn("bundle", self.run_stage()[0]); self.sub("a2"); out = self.run_stage()
        self.assertIn("quarantined", out[0]); self.assertEqual(list((self.d / "inbox").iterdir()), [])
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_success_unchanged_and_without_quarantine_config_old_behaviour(self):
        self.sub("ok"); out = self.run_stage(); self.assertIn("bundle", out[0]); self.assertEqual(list((self.d / "q").iterdir()), [])
        self.sub("bad", display=""); out = self.run_stage(q=False); self.assertNotIn("quarantined", out[0]); self.assertEqual(len(list((self.d / "inbox").iterdir())), 2)
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_unsafe_quarantine_dir_is_refused_and_reported(self):
        os.chmod(self.d / "q", 0o777); self.sub("bad", display=""); out = self.run_stage()
        self.assertEqual(out[0]["quarantine_error"], "quarantine_unsafe"); self.assertEqual(len(list((self.d / "inbox").iterdir())), 2)
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_symlink_submission_is_moved_not_followed(self):
        target = self.d / "secret"; target.write_text("root secret"); os.symlink(target, self.d / "inbox" / "evil.json"); out = self.run_stage()
        self.assertIn("quarantined", out[0]); self.assertEqual(target.read_text(), "root secret")
        self.assertTrue(any(p.is_symlink() for p in (self.d / "q").iterdir()))   # the link itself was moved, target untouched
    def test_patcher_refuses_drift(self):
        import subprocess; t = self.d / "x.py"; t.write_text("x"); r = subprocess.run([sys.executable, str(HERE / "patch_quarantine.py"), str(t), str(self.d / "y.py")], capture_output=True)
        self.assertNotEqual(r.returncode, 0)
if __name__ == "__main__": unittest.main()
