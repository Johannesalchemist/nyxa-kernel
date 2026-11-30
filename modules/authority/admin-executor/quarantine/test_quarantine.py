"""Regression tests for the quarantine patch against the exact live runner (stubbed crypto/executor imports, real stage logic)."""
import hashlib, json, os, sys, time, tempfile, types, unittest, importlib.util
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
    def entries(self): return sorted((self.d / "q").iterdir())
    def reason(self, e): return json.loads((e / "reason.json").read_text())
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_rejected_display_is_quarantined_inbox_empty(self):
        self.sub("bad", display="x" * 401); out = self.run_stage()
        self.assertEqual(out[0]["error"], "display_invalid"); self.assertIn("quarantined", out[0])
        self.assertEqual(list((self.d / "inbox").iterdir()), [])                      # no retrigger loop
        [e] = self.entries(); self.assertEqual(sorted(p.name for p in e.iterdir()), ["reason.json", "submission.json", "submission.sh"])
        r = self.reason(e); self.assertEqual(r["submission"], "bad.json")
        self.assertEqual(r["validated_sha256"]["json"], hashlib.sha256((e / "submission.json").read_bytes()).hexdigest())
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_resubmitted_same_sha_is_quarantined(self):
        self.sub("a"); self.assertIn("bundle", self.run_stage()[0]); self.assertEqual(self.entries(), [])   # success leaves no claim dir
        self.sub("a2"); out = self.run_stage()
        self.assertIn("quarantined", out[0]); self.assertEqual(list((self.d / "inbox").iterdir()), [])
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_success_unchanged_and_without_quarantine_config_old_behaviour(self):
        self.sub("ok"); out = self.run_stage(); self.assertIn("bundle", out[0]); self.assertEqual(self.entries(), [])
        self.sub("bad", display=""); out = self.run_stage(q=False); self.assertNotIn("quarantined", out[0]); self.assertEqual(len(list((self.d / "inbox").iterdir())), 2)
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_unsafe_quarantine_dir_falls_back_to_old_behaviour(self):
        os.chmod(self.d / "q", 0o777); self.sub("bad", display=""); out = self.run_stage()
        self.assertEqual(out[0]["quarantine_error"], "quarantine_unsafe"); self.assertEqual(len(list((self.d / "inbox").iterdir())), 2)
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_symlink_submission_is_claimed_not_followed_not_retained(self):
        target = self.d / "secret"; target.write_text("root secret"); os.symlink(target, self.d / "inbox" / "evil.json"); out = self.run_stage()
        self.assertIn("quarantined", out[0]); self.assertEqual(target.read_text(), "root secret")
        [e] = self.entries(); self.assertEqual([p.name for p in e.iterdir()], ["reason.json"])
        self.assertEqual(self.reason(e)["discarded"][0]["regular"], False); self.assertEqual(list((self.d / "inbox").iterdir()), [])
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_oversize_content_is_never_retained(self):
        self.sub("big", body=b"x" * 300_000); out = self.run_stage(); self.assertEqual(out[0]["error"], "submission_untrusted_file")
        [e] = self.entries(); self.assertFalse((e / "submission.sh").exists()); self.assertEqual(self.reason(e)["discarded"][0]["size"], 300_000)
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_count_cap_evicts_oldest_and_retention_prunes(self):
        old = self.d / "q" / f"{1}-{'0'*32}"; old.mkdir(mode=0o700); (old / "reason.json").write_text("{}")   # far beyond retention
        for i in range(R.Q_MAX_ENTRIES - 1): (self.d / "q" / f"{time.time_ns() - 10**9 + i}-{i:032x}").mkdir(mode=0o700)
        first_fresh = sorted(self.entries())[1].name
        self.sub("bad", display=""); out = self.run_stage()
        self.assertIn(old.name, out[0]["evicted"]); self.assertLessEqual(len(self.entries()), R.Q_MAX_ENTRIES)
        self.assertIn("quarantined", out[0])
        self.sub("bad2", display=""); out = self.run_stage(); self.assertIn(first_fresh, out[0]["evicted"]); self.assertEqual(len(self.entries()), R.Q_MAX_ENTRIES)
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_long_multibyte_name_fixed_length_basename(self):
        name = "\u00e4" * 120   # 240 bytes stem, 245 with .json: valid in the inbox, would overflow NAME_MAX with a prefix
        self.sub(name, display=""); out = self.run_stage(); self.assertIn("quarantined", out[0]); self.assertEqual(len(out[0]["quarantined"].encode()), 52)
        self.assertEqual(self.reason(self.entries()[0])["submission"], name + ".json"); self.assertEqual(list((self.d / "inbox").iterdir()), [])
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_trigger_claim_failure_drops_trigger(self):
        self.sub("bad", display=""); real = os.rename
        def boom(a, b, *k):
            if str(a).endswith("bad.json"): raise PermissionError("x")
            return real(a, b, *k)
        R.os.rename = boom
        try: out = self.run_stage()
        finally: R.os.rename = real
        self.assertTrue(out[0]["trigger_dropped"]); self.assertFalse((self.d / "inbox" / "bad.json").exists()); self.assertEqual(self.entries(), [])
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_reason_write_failure_keeps_inbox_clean(self):
        self.sub("bad", display=""); real = R._q_record
        R._q_record = lambda *a: (_ for _ in ()).throw(OSError("disk full"))
        try: out = self.run_stage()
        finally: R._q_record = real
        self.assertIn("quarantine_error", out[0]); self.assertIn("claimed", out[0]); self.assertEqual(list((self.d / "inbox").iterdir()), [])
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_swap_after_claim_does_not_reach_validation(self):
        self.sub("bad", display=""); out = self.run_stage(); self.sub("bad", display="swapped-later")
        [e] = self.entries(); self.assertEqual(json.loads((e / "submission.json").read_text())["display"], "")   # claimed generation kept
        self.assertEqual(len(list((self.d / "inbox").iterdir())), 2)   # the new pair is a new submission, untouched until next run
    def test_patcher_refuses_drift(self):
        import subprocess; t = self.d / "x.py"; t.write_text("x"); r = subprocess.run([sys.executable, str(HERE / "patch_quarantine.py"), str(t), str(self.d / "y.py")], capture_output=True)
        self.assertNotEqual(r.returncode, 0)
if __name__ == "__main__": unittest.main()
