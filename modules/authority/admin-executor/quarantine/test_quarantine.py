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
        [e] = self.entries(); self.assertEqual(sorted(p.name for p in e.iterdir()), ["reason.json", "submission.json.kept", "submission.sh.kept"])
        r = self.reason(e); self.assertEqual(r["submission"], "bad.json"); self.assertEqual(r["uid"], 65534)
        for n in ("submission.json", "submission.sh"):   # retained = root-owned 0600 copies of the bytes read
            k = e / (n + ".kept"); st = k.lstat(); self.assertEqual((st.st_uid, st.st_mode & 0o777), (0, 0o600))
            self.assertEqual(r["kept_sha256"][n], hashlib.sha256(k.read_bytes()).hexdigest())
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
        self.assertEqual(self.reason(e)["discarded"][0]["file"], "submission.json"); self.assertEqual(list((self.d / "inbox").iterdir()), [])
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_oversize_content_is_never_retained(self):
        self.sub("big", body=b"x" * 300_000); out = self.run_stage(); self.assertEqual(out[0]["error"], "submission_untrusted_file")
        [e] = self.entries(); self.assertEqual(sorted(p.name for p in e.iterdir()), ["reason.json", "submission.json.kept"]); self.assertEqual(self.reason(e)["discarded"][0]["size"], 300_000)
    def fake_entry(self, born, uid, i):
        e = self.d / "q" / f"{born}-{i:032x}"; e.mkdir(mode=0o700); (e / "reason.json").write_text(json.dumps({"uid": uid})); return e
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_retention_and_per_submitter_cap(self):
        old = self.fake_entry(1, 65534, 0)                                   # far beyond retention
        now = time.time_ns(); other = [self.fake_entry(now - 10**9 + i, 1234, 1000 + i) for i in range(10)]
        mine = [self.fake_entry(now - 10**8 + i, 65534, 2000 + i) for i in range(R.Q_MAX_PER_UID)]
        self.sub("bad", display=""); out = self.run_stage()
        self.assertIn(old.name, out[0]["evicted"]); self.assertIn(mine[0].name, out[0]["evicted"])
        self.assertTrue(all(e.exists() for e in other))                      # a submitter cannot evict someone else's evidence
        self.assertEqual(sum(1 for e in self.entries() if self.reason(e).get("uid") == 65534), R.Q_MAX_PER_UID)
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_global_cap(self):
        now = time.time_ns(); first = [self.fake_entry(now - 10**9 + i, 1000 + i, i) for i in range(R.Q_MAX_ENTRIES)]
        self.sub("bad", display=""); out = self.run_stage(); self.assertIn(first[0].name, out[0]["evicted"]); self.assertEqual(len(self.entries()), R.Q_MAX_ENTRIES)
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_success_does_not_prune(self):
        now = time.time_ns(); self.fake_entry(1, 65534, 0); self.sub("ok"); out = self.run_stage(); self.assertNotIn("evicted", out[0]); self.assertEqual(len(self.entries()), 1)
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_directory_submissions_are_removed_not_retained(self):
        for name in ("d1.json", "d2.sh"):
            d = self.d / "inbox" / name; d.mkdir(); (d / "big").write_bytes(b"x" * 10_000); os.chown(d, 65534, 65534)
        (self.d / "inbox" / "d2.json").write_text(json.dumps({"display": "ok"})); os.chown(self.d / "inbox" / "d2.json", 65534, 65534)
        out = self.run_stage(); self.assertTrue(all("quarantined" in o for o in out), out)
        self.assertEqual(list((self.d / "inbox").iterdir()), [])
        for e in self.entries(): self.assertTrue(all(p.is_file() and not p.is_symlink() for p in e.iterdir())); self.assertFalse(any(p.is_dir() for p in e.iterdir()))
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_growth_after_record_cannot_reach_retained_copy(self):
        self.sub("bad", display=""); f = open(self.d / "inbox" / "bad.sh", "ab"); out = self.run_stage()
        f.write(b"y" * 1_000_000); f.flush(); f.close(); [e] = self.entries()
        self.assertLessEqual((e / "submission.sh.kept").stat().st_size, 256_000); self.assertFalse((e / "submission.sh").exists())
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_pair_owner_mismatch_rejected(self):
        self.sub("p"); os.chown(self.d / "inbox" / "p.sh", 1234, 1234); out = self.run_stage()
        self.assertEqual(out[0]["error"], "pair_owner_mismatch"); self.assertEqual(list((self.d / "inbox").iterdir()), [])
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_failed_sidecar_claim_leaves_no_stale_sh(self):
        self.sub("bad", display=""); real = os.rename
        def boom(a, b, *k):
            if str(a).endswith("bad.sh"): raise PermissionError("x")
            return real(a, b, *k)
        R.os.rename = boom
        try: out = self.run_stage()
        finally: R.os.rename = real
        self.assertTrue(self.reason(self.entries()[0])["sh_dropped"]); self.assertEqual(list((self.d / "inbox").iterdir()), [])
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
        self.assertTrue(out[0]["trigger_dropped"]); self.assertTrue(out[0]["sh_dropped"]); self.assertEqual(list((self.d / "inbox").iterdir()), []); self.assertEqual(self.entries(), [])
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
        [e] = self.entries(); self.assertEqual(json.loads((e / "submission.json.kept").read_text())["display"], "")   # claimed generation kept
        self.assertEqual(len(list((self.d / "inbox").iterdir())), 2)   # the new pair is a new submission, untouched until next run
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_deep_directory_removal_is_bounded_and_resumable(self):
        d = self.d / "inbox" / "deep.json"; cur = d
        for i in range(40): cur = cur / "x"
        cur.mkdir(parents=True); os.chown(d, 65534, 65534)
        out = self.run_stage(); self.assertEqual(list((self.d / "inbox").iterdir()), [])     # claimed: trigger gone, no loop
        self.assertIn("quarantine_rm_budget", json.dumps(out))
        R.Q_RM_DEPTH = 64
        try:
            for e in self.entries(): R._q_drop_entry(e)                          # later pruning finishes the job
        finally: R.Q_RM_DEPTH = 32
        self.assertEqual(self.entries(), [])
    @unittest.skipUnless(ROOT, "ownership checks need root")
    def test_quarantine_inside_inbox_is_not_a_submission(self):
        q = self.d / "inbox" / ".quarantine"; q.mkdir(mode=0o700); self.sub("bad", display="")
        out = R.stage(self.d / "inbox", self.d / "store", self.d / "pub", self.d / "ledger", q)
        self.assertEqual(len(out), 1); self.assertIn("quarantined", out[0]); self.assertEqual(sorted(p.name for p in (self.d / "inbox").iterdir()), [".quarantine"])
        self.assertEqual(R.stage(self.d / "inbox", self.d / "store", self.d / "pub", self.d / "ledger", q), [])   # nothing retriggers
    def test_patcher_refuses_drift(self):
        import subprocess; t = self.d / "x.py"; t.write_text("x"); r = subprocess.run([sys.executable, str(HERE / "patch_quarantine.py"), str(t), str(self.d / "y.py")], capture_output=True)
        self.assertNotEqual(r.returncode, 0)
if __name__ == "__main__": unittest.main()
