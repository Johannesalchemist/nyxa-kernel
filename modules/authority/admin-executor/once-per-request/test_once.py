"""Regression tests: at most one effective execution per request (bundle sha), independent of how many owner grants exist."""
import importlib.util, json, os, sys, threading, unittest, uuid
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parent))
import test_admin_executor as T                       # reuse grant/binding/bundle helpers of the existing suite
spec = importlib.util.spec_from_file_location("admin_executor_once", HERE / "admin_executor.once.py"); X = importlib.util.module_from_spec(spec); spec.loader.exec_module(X)
from ledger_backfill import backfill, uncertain, reserved_without_receipt
class Once(T.AdminExecutor):
    def setUp(self):
        super().setUp()   # bundles now run from a private snapshot: test scripts must name their state dir explicitly
        (self.ledger / "ledger-initialized").write_text("{}")
        self._g, self._b = T.GOOD, T.BADVERIFY
        T.GOOD = T.GOOD.replace('$(dirname "$0")', self.d); T.BADVERIFY = T.BADVERIFY.replace('$(dirname "$0")', self.d)
    def tearDown(self): T.GOOD, T.BADVERIFY = self._g, self._b
    def run_(self, env, b, p, **kw): kw.setdefault("subject", T.subj(b)); return X.execute(env, b, p, self.pub, self.ledger, self.receipts, T.HOST, now=self.now, **kw)
    def test_approved_bundle_runs_once_then_replay_denied(self):   # inherited semantics + one STARTED record per execution
        p, s = T.bundle(self.d, T.GOOD); b = T.binding(p, s); g = T.grant(self.key, b, self.now)
        self.assertEqual(self.run_(g, b, p)["status"], "APPLIED"); self.assertEqual(self.run_(g, b, p)["reason"], "grant_already_used")
        self.assertEqual(len(list(self.receipts.iterdir())), 3)
    def test_second_grant_same_request_denied(self):
        p, s = T.bundle(self.d, T.GOOD); b = T.binding(p, s)
        self.assertEqual(self.run_(T.grant(self.key, b, self.now), b, p)["status"], "APPLIED")
        r = self.run_(T.grant(self.key, b, self.now), b, p); self.assertEqual((r["status"], r["reason"]), ("DENIED", "request_already_reserved"))
    def test_second_offer_of_same_request_denied(self):          # a renewed offer (new proposal_id) of the SAME bytes
        p, s = T.bundle(self.d, T.GOOD); b = T.binding(p, s); self.run_(T.grant(self.key, b, self.now), b, p)
        b2 = T.binding(p, s); r = self.run_(T.grant(self.key, b2, self.now), b2, p); self.assertEqual(r["reason"], "request_already_reserved")
    def test_renewal_with_new_bytes_is_a_new_request(self):
        p, s = T.bundle(self.d, T.GOOD); b = T.binding(p, s); self.run_(T.grant(self.key, b, self.now), b, p)
        p2, s2 = T.bundle(self.d, T.GOOD + "# renewal\n"); b2 = T.binding(p2, s2); self.assertEqual(self.run_(T.grant(self.key, b2, self.now), b2, p2)["status"], "APPLIED")
    def test_parallel_grants_execute_exactly_once(self):
        p, s = T.bundle(self.d, '#!/bin/bash\ncase "$1" in --apply) echo x >> "%s/count";; --verify) true;; esac\n' % self.d); b = T.binding(p, s)
        gs = [T.grant(self.key, b, self.now) for _ in range(8)]; out = []
        th = [threading.Thread(target=lambda g=g: out.append(self.run_(g, b, p)["status"])) for g in gs]; [t.start() for t in th]; [t.join() for t in th]
        self.assertEqual(out.count("APPLIED"), 1); self.assertEqual(len((Path(self.d) / "count").read_text().splitlines()), 1)
    def test_crash_after_reservation_fails_closed(self):
        p, s = T.bundle(self.d, T.GOOD); b = T.binding(p, s); real = X.run_bundle
        X.run_bundle = lambda *a, **k: (_ for _ in ()).throw(KeyboardInterrupt())   # process dies after the reservation
        try:
            with self.assertRaises(KeyboardInterrupt): self.run_(T.grant(self.key, b, self.now), b, p)
        finally: X.run_bundle = real
        self.assertEqual(self.run_(T.grant(self.key, b, self.now), b, p)["reason"], "request_already_reserved")
        self.assertFalse((Path(self.d) / "state").exists())
        self.assertEqual(len(backfill(self.ledger, self.receipts, dry=True)["orphaned_grant_reservations"]), 0)   # STARTED names the grant
        u = uncertain(self.receipts); self.assertEqual(len(u), 1); self.assertEqual(list(u.values()), [s])   # explicit UNCERTAIN, not success
    def test_backfill_blocks_old_requests(self):
        p, s = T.bundle(self.d, T.GOOD); b = T.binding(p, s)
        T.X.execute(T.grant(self.key, b, self.now), b, p, self.pub, self.ledger, self.receipts, T.HOST, now=self.now, subject=T.subj(b))  # OLD executor
        self.assertEqual(backfill(self.ledger, self.receipts)["markers_created"], 1); self.assertEqual(backfill(self.ledger, self.receipts)["markers_created"], 0)
        self.assertEqual(self.run_(T.grant(self.key, b, self.now), b, p)["reason"], "request_already_reserved")
    def test_runs_verified_snapshot_not_stored_path(self):
        p, s = T.bundle(self.d, '#!/bin/bash\ncase "$1" in --apply) echo "$0" > "%s/ran";; --verify) true;; esac\n' % self.d); b = T.binding(p, s)
        self.assertEqual(self.run_(T.grant(self.key, b, self.now), b, p)["status"], "APPLIED")
        ran = (Path(self.d) / "ran").read_text().strip(); self.assertNotEqual(ran, str(p)); self.assertFalse(Path(ran).exists())   # snapshot removed afterwards
    def test_reserved_request_does_not_burn_grant(self):
        p, s = T.bundle(self.d, T.GOOD); b = T.binding(p, s); self.run_(T.grant(self.key, b, self.now), b, p)
        g = T.grant(self.key, b, self.now); self.assertEqual(self.run_(g, b, p)["reason"], "request_already_reserved")
        self.assertFalse((self.ledger / f"grant-{g['claims']['grant_id']}").exists())
    def test_legacy_orphan_grant_marker_blocks_its_artifact(self):
        p, s = T.bundle(self.d, T.GOOD); b = T.binding(p, s)
        (self.ledger / f"grant-{uuid.uuid4()}").write_text(json.dumps({"at": 1, "artifact": s}))   # legacy crash: marker, no receipt
        r = backfill(self.ledger, self.receipts); self.assertEqual(r["markers_created"], 1); self.assertEqual(r["unmapped_orphans"], [])
        self.assertEqual(self.run_(T.grant(self.key, b, self.now), b, p)["reason"], "request_already_reserved")
    def test_ledger_io_error_fails_closed(self):
        p, s = T.bundle(self.d, T.GOOD); b = T.binding(p, s); os.chmod(self.ledger, 0o500)
        try:
            if os.geteuid() == 0: self.skipTest("root ignores directory permissions")
            self.assertEqual(self.run_(T.grant(self.key, b, self.now), b, p)["reason"], "ledger_io_error")
        finally: os.chmod(self.ledger, 0o700)
        self.assertFalse((Path(self.d) / "state").exists())
    def test_uninitialised_or_untrusted_ledger_refused(self):
        p, s = T.bundle(self.d, T.GOOD); b = T.binding(p, s); (self.ledger / "ledger-initialized").unlink()
        self.assertEqual(self.run_(T.grant(self.key, b, self.now), b, p)["reason"], "ledger_not_initialized")
        (self.ledger / "ledger-initialized").write_text("{}"); os.chmod(self.ledger, 0o750)
        try: self.assertEqual(self.run_(T.grant(self.key, b, self.now), b, p)["reason"], "ledger_untrusted")
        finally: os.chmod(self.ledger, 0o700)
        self.assertFalse((Path(self.d) / "state").exists())
    def test_success_leaves_no_uncertain_execution(self):
        p, s = T.bundle(self.d, T.GOOD); b = T.binding(p, s); self.assertEqual(self.run_(T.grant(self.key, b, self.now), b, p)["status"], "APPLIED")
        self.assertEqual(uncertain(self.receipts), {})
        self.assertEqual(sorted(json.loads(r.read_text())["status"] for r in self.receipts.iterdir()), ["APPLIED", "STARTED"])
    def test_backfill_initialises_and_refuses_unmapped_orphans(self):
        (self.ledger / "ledger-initialized").unlink(); (self.ledger / f"grant-{uuid.uuid4()}").write_text("not json")
        r = backfill(self.ledger, self.receipts); self.assertEqual(len(r["unmapped_orphans"]), 1); self.assertFalse((self.ledger / "ledger-initialized").exists())
    def test_oversize_bundle_refused_before_reservation(self):
        p, s = T.bundle(self.d, "#" * 300_000 + "\n"); b = T.binding(p, s)
        self.assertEqual(self.run_(T.grant(self.key, b, self.now), b, p)["reason"], "bundle_too_large"); self.assertFalse(any(self.ledger.glob("artifact-*")))
    def test_crash_between_reservation_and_started_is_reported(self):
        p, s = T.bundle(self.d, T.GOOD); b = T.binding(p, s); real = X.write_receipt
        X.write_receipt = lambda *a, **k: (_ for _ in ()).throw(KeyboardInterrupt())
        try:
            with self.assertRaises(KeyboardInterrupt): self.run_(T.grant(self.key, b, self.now), b, p)
        finally: X.write_receipt = real
        self.assertEqual(list(reserved_without_receipt(self.ledger, self.receipts)), [s]); self.assertEqual(uncertain(self.receipts), {})
        self.assertEqual(self.run_(T.grant(self.key, b, self.now), b, p)["reason"], "request_already_reserved")
    def test_live_snapshot_never_removed(self):
        import tempfile
        live = Path(tempfile.mkdtemp(prefix="nyxa-admin-run-")); (live / "owner.pid").write_text(str(os.getpid()))
        dead = Path(tempfile.mkdtemp(prefix="nyxa-admin-run-")); (dead / "owner.pid").write_text("999999")
        try:
            p, s = T.bundle(self.d, T.GOOD); b = T.binding(p, s); self.run_(T.grant(self.key, b, self.now), b, p)
            self.assertTrue(live.exists()); self.assertFalse(dead.exists())
        finally:
            import shutil; shutil.rmtree(live, ignore_errors=True)
if __name__ == "__main__": unittest.main()
