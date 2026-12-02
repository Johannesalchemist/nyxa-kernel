"""Regression tests: at most one effective execution per request (bundle sha), independent of how many owner grants exist."""
import importlib.util, json, os, sys, threading, unittest, uuid
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parent))
import test_admin_executor as T                       # reuse grant/binding/bundle helpers of the existing suite
spec = importlib.util.spec_from_file_location("admin_executor_once", HERE / "admin_executor.once.py"); X = importlib.util.module_from_spec(spec); spec.loader.exec_module(X)
from ledger_backfill import backfill
class Once(T.AdminExecutor):
    def run_(self, env, b, p, **kw): kw.setdefault("subject", T.subj(b)); return X.execute(env, b, p, self.pub, self.ledger, self.receipts, T.HOST, now=self.now, **kw)
    def test_second_grant_same_request_denied(self):
        p, s = T.bundle(self.d, T.GOOD); b = T.binding(p, s)
        self.assertEqual(self.run_(T.grant(self.key, b, self.now), b, p)["status"], "APPLIED")
        r = self.run_(T.grant(self.key, b, self.now), b, p); self.assertEqual((r["status"], r["reason"]), ("DENIED", "request_already_executed"))
    def test_second_offer_of_same_request_denied(self):          # a renewed offer (new proposal_id) of the SAME bytes
        p, s = T.bundle(self.d, T.GOOD); b = T.binding(p, s); self.run_(T.grant(self.key, b, self.now), b, p)
        b2 = T.binding(p, s); r = self.run_(T.grant(self.key, b2, self.now), b2, p); self.assertEqual(r["reason"], "request_already_executed")
    def test_renewal_with_new_bytes_is_a_new_request(self):
        p, s = T.bundle(self.d, T.GOOD); b = T.binding(p, s); self.run_(T.grant(self.key, b, self.now), b, p)
        p2, s2 = T.bundle(self.d, T.GOOD + "# renewal\n"); b2 = T.binding(p2, s2); self.assertEqual(self.run_(T.grant(self.key, b2, self.now), b2, p2)["status"], "APPLIED")
    def test_parallel_grants_execute_exactly_once(self):
        p, s = T.bundle(self.d, '#!/bin/bash\ncase "$1" in --apply) echo x >> "$(dirname "$0")/count";; --verify) true;; esac\n'); b = T.binding(p, s)
        gs = [T.grant(self.key, b, self.now) for _ in range(8)]; out = []
        th = [threading.Thread(target=lambda g=g: out.append(self.run_(g, b, p)["status"])) for g in gs]; [t.start() for t in th]; [t.join() for t in th]
        self.assertEqual(out.count("APPLIED"), 1); self.assertEqual(len((Path(self.d) / "count").read_text().splitlines()), 1)
    def test_crash_after_reservation_fails_closed(self):
        p, s = T.bundle(self.d, T.GOOD); b = T.binding(p, s); real = X.run_bundle
        X.run_bundle = lambda *a, **k: (_ for _ in ()).throw(KeyboardInterrupt())   # process dies after the reservation
        try:
            with self.assertRaises(KeyboardInterrupt): self.run_(T.grant(self.key, b, self.now), b, p)
        finally: X.run_bundle = real
        self.assertEqual(self.run_(T.grant(self.key, b, self.now), b, p)["reason"], "request_already_executed")
        self.assertFalse((Path(self.d) / "state").exists())
        self.assertEqual(len(backfill(self.ledger, self.receipts, dry=True)["orphaned_grant_reservations"]), 1)
    def test_backfill_blocks_old_requests(self):
        p, s = T.bundle(self.d, T.GOOD); b = T.binding(p, s)
        T.X.execute(T.grant(self.key, b, self.now), b, p, self.pub, self.ledger, self.receipts, T.HOST, now=self.now, subject=T.subj(b))  # OLD executor
        self.assertEqual(backfill(self.ledger, self.receipts)["markers_created"], 1); self.assertEqual(backfill(self.ledger, self.receipts)["markers_created"], 0)
        self.assertEqual(self.run_(T.grant(self.key, b, self.now), b, p)["reason"], "request_already_executed")
if __name__ == "__main__": unittest.main()
