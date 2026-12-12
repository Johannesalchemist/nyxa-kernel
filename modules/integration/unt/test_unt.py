#!/usr/bin/env python3
"""UNT-01 Tests inkl. Red-Team-Faelle (fail closed). `python3 test_unt.py`"""
import json, os, shutil, sys, tempfile, threading, unittest
os.environ.setdefault("OMP_NUM_THREADS", "1")
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
from unt import contracts as C, datasets as D, evaluation as E
from unt.controller import JobStore, LeaseError, run_job
from unt.registry import ModelRegistry, RegistryError
def job(**kw):
    d = dict(slot="nano.02", method="relational", gates_digest="x", dataset_ref="d"); d.update(kw); return C.TrainingJob(**d)
class Contracts(unittest.TestCase):
    def test_all_twelve_slots_have_contract(self):
        c = C.slot_contracts(); self.assertEqual(sorted(c), [f"nano.{i:02d}" for i in range(1, 13)])
        for i in (10, 11, 12): self.assertFalse(c[f"nano.{i:02d}"]["trainable"]); self.assertTrue(c[f"nano.{i:02d}"]["not_trainable_reason"])
        for i in (1, 2, 3, 4, 5, 6, 7, 8, 9): self.assertTrue(c[f"nano.{i:02d}"]["trainable"])
    def test_rejections(self):
        for kw, frag in [({"slot": "nano.10"}, "slot_not_trainable"), ({"slot": "nano.99"}, "unknown_slot"), ({"method": "small_nn", "slot": "nano.04"}, "method_not_allowed"), ({"production": True}, "production_flag"),
                         ({"backend": "runpod"}, "cost_approval"), ({"gates_digest": ""}, "gates_must_be_frozen"), ({"dataset_ref": ""}, "dataset_ref"),
                         ({"limits": dict(C.PILOT_LIMITS, extra_mem_mib=512)}, "limit_above_pilot_cap"), ({"limits": dict(C.PILOT_LIMITS, gpu=True)}, "gpu_requires"), ({"limits": dict(C.PILOT_LIMITS, cost_usd=1.0)}, "cost_requires")]:
            with self.assertRaises(C.ContractError, msg=str(kw)) as cm: C.validate_job(job(**kw))
            self.assertIn(frag, str(cm.exception))
    def test_limit_exception_allows_higher_cap(self): C.validate_job(job(limits=dict(C.PILOT_LIMITS, max_seconds=1800), limit_exception_ref="owner-grant-x"))
class Datasets(unittest.TestCase):
    def mk(self, tr, va, **kw):
        sp = {"train": [{"text": t} for t in tr], "val": [{"text": t} for t in va], **{k: [{"text": t} for t in v] for k, v in kw.items()}}
        return D.passport("t", "1", sp, "CLEARED", {"src": "x"}, False), sp
    def test_clean_passes(self): pp, sp = self.mk(["alpha beta gamma delta"], ["one two three four"]); self.assertTrue(D.check(pp, sp)["ok"])
    def test_exact_leak_blocked(self):
        pp, sp = self.mk(["Same text here ok"], ["same   text here OK!"]); 
        with self.assertRaises(D.DatasetError): D.check(pp, sp)
    def test_pii_blocked(self):
        pp, sp = self.mk(["write max@example.com now please"], ["something else entirely different"])
        with self.assertRaises(D.DatasetError): D.check(pp, sp)
    def test_checksum_tamper_blocked(self):
        pp, sp = self.mk(["alpha beta gamma delta"], ["one two three four"]); sp["train"].append({"text": "added later"})
        with self.assertRaises(D.DatasetError): D.check(pp, sp)
    def test_license_blocked_unless_restricted_allowed(self):
        sp = {"train": [{"text": "alpha beta gamma delta"}], "val": [{"text": "one two three four"}]}; pp = D.passport("t", "1", sp, "UNCLEARED_RESEARCH_ONLY", {"s": 1}, False)
        with self.assertRaises(D.DatasetError): D.check(pp, sp)
        self.assertTrue(D.check(pp, sp, allow_restricted=True)["ok"])
        pp2 = D.passport("t", "1", sp, "UNKNOWN", {"s": 1}, False)
        with self.assertRaises(D.DatasetError): D.check(pp2, sp, allow_restricted=True)
    def test_missing_provenance_blocked(self):
        sp = {"train": [{"text": "a b c d e"}], "val": [{"text": "f g h i j"}]}; pp = D.passport("t", "1", sp, "CLEARED", {}, False)
        with self.assertRaises(D.DatasetError): D.check(pp, sp)
class Evaluation(unittest.TestCase):
    G = [{"id": "g1", "class": c, "kind": "min", "metric": "m", "threshold": 0.5} for c in E.REQUIRED_CLASSES]
    def test_pass(self): g, d = E.freeze(self.G); self.assertEqual(E.evaluate(g, d, {"m": 0.9})["verdict"], "QUALIFIED_CANDIDATE")
    def test_unmeasured_fails_closed(self):
        g, d = E.freeze(self.G); r = E.evaluate(g, d, {}); self.assertEqual(r["verdict"], "NOT_QUALIFIED"); self.assertTrue(all(x["detail"] == "NOT_MEASURED" for x in r["gates"]))
    def test_gates_changed_after_freeze_rejected(self):
        g, d = E.freeze(self.G); g2 = json.loads(json.dumps(g)); g2[0]["threshold"] = 0.1
        with self.assertRaises(ValueError): E.evaluate(g2, d, {"m": 0.2})
    def test_missing_gate_class_not_qualified(self):
        g, d = E.freeze(self.G[:-1]); self.assertEqual(E.evaluate(g, d, {"m": 0.9})["verdict"], "NOT_QUALIFIED")
    def test_baseline_and_regression(self):
        gs = [{"id": "b", "class": "baseline", "kind": "beats_baseline", "metric": "m", "margin": 0.1}, {"id": "r", "class": "regression", "kind": "no_regression", "metric": "m", "tolerance": 0.0}]
        g, d = E.freeze(gs); r = E.evaluate(g, d, {"m": 0.7}, baseline={"m": 0.65}, previous={"m": 0.8}); self.assertEqual(sorted(r["failed"]), ["b", "r"])
class Controller(unittest.TestCase):
    def setUp(self): self.d = tempfile.mkdtemp(); self.s = JobStore(self.d)
    def tearDown(self): shutil.rmtree(self.d, ignore_errors=True)
    def test_state_machine(self):
        self.s.transition("j", "CREATED"); self.s.transition("j", "LEASED")
        with self.assertRaises(C.ContractError): self.s.transition("j", "TRAINING")
        self.s.transition("j", "PAUSED"); self.s.transition("j", "LEASED"); self.s.transition("j", "ABORTED")
        with self.assertRaises(C.ContractError): self.s.transition("j", "LEASED")
        self.assertTrue(self.s.verify("j"))
    def test_eventlog_tamper_detected(self):
        self.s.transition("j", "CREATED"); self.s.transition("j", "LEASED"); p = self.s._p("j", "events.jsonl"); t = open(p).read().replace("LEASED", "ABORTED", 1); open(p, "w").write(t); self.assertFalse(self.s.verify("j"))
    def test_lease_excludes_concurrent(self):
        self.s.acquire("nano.02", "a"); 
        with self.assertRaises(LeaseError): self.s.acquire("nano.02", "b")
        self.s.heartbeat("nano.02", "a")
        with self.assertRaises(LeaseError): self.s.heartbeat("nano.02", "b")
        self.s.release("nano.02", "b"); 
        with self.assertRaises(LeaseError): self.s.acquire("nano.02", "c")   # fremder Release wirkungslos
        self.s.release("nano.02", "a"); self.assertTrue(self.s.acquire("nano.02", "c"))
    def test_lease_race_single_winner(self):
        wins = []
        def f(i):
            try: self.s.acquire("nano.05", f"h{i}"); wins.append(i)
            except LeaseError: pass
        ts = [threading.Thread(target=f, args=(i,)) for i in range(8)]; [t.start() for t in ts]; [t.join() for t in ts]; self.assertEqual(len(wins), 1)
    def test_checkpoint_roundtrip_and_hash(self):
        h = self.s.checkpoint("j", "s1", {"a": 1}); st, h2 = self.s.load_checkpoint("j", "s1"); self.assertEqual((st, h), ({"a": 1}, h2))
class Registry(unittest.TestCase):
    def setUp(self): self.d = tempfile.mkdtemp(); self.r = ModelRegistry(self.d)
    def tearDown(self): shutil.rmtree(self.d, ignore_errors=True)
    def reg(self, m, verdict="QUALIFIED_CANDIDATE", score=0.9): return self.r.register("nano.02", m, "c", "d", verdict, {"p": m}, {"val_acc": score})
    def test_immutable_and_chain(self):
        v = self.reg("m1")
        with self.assertRaises(RegistryError): self.reg("m1")
        self.assertTrue(self.r.verify_chain()); self.assertEqual(self.r.state(v["version_id"]), "QUALIFIED_CANDIDATE")
        with open(self.r.ledger, "a") as f: pass
        t = open(self.r.ledger).read().replace("QUALIFIED_CANDIDATE", "SHADOW", 1); open(self.r.ledger, "w").write(t); self.assertFalse(self.r.verify_chain())
    def test_not_qualified_cannot_shadow(self):
        v = self.reg("m1", "NOT_QUALIFIED")
        with self.assertRaises(RegistryError): self.r.shadow(v["version_id"], "grant-1")
    def test_shadow_needs_authority_and_promotion_refused(self):
        v = self.reg("m1")
        with self.assertRaises(RegistryError): self.r.shadow(v["version_id"], "")
        self.r.shadow(v["version_id"], "grant-1"); self.assertEqual(self.r.active("nano.02"), v["version_id"])
        with self.assertRaises(RegistryError) as cm: self.r.promote(v["version_id"], "grant-1", "human-1")
        self.assertIn("production_not_enabled", str(cm.exception))
    def test_regression_blocks_shadow_and_rollback_works(self):
        a = self.reg("m1", score=0.9); self.r.shadow(a["version_id"], "g1")
        w = self.reg("m2", score=0.8)
        with self.assertRaises(RegistryError) as cm: self.r.shadow(w["version_id"], "g2")
        self.assertIn("regression", str(cm.exception))
        b = self.reg("m3", score=0.95); self.r.shadow(b["version_id"], "g3"); self.assertEqual(self.r.active("nano.02"), b["version_id"])
        self.r.rollback("nano.02", "g4"); self.assertEqual(self.r.active("nano.02"), a["version_id"]); self.assertTrue(self.r.verify_chain())
        with self.assertRaises(RegistryError): self.r.rollback("nano.02", "g5")
class PilotE2E(unittest.TestCase):
    def test_pilot_cycle_reproducible_and_fail_closed(self):
        import pilot
        out = []
        for i in range(2):
            d = tempfile.mkdtemp(); out.append((d,) + pilot.main(d)[2:]); 
        p1, p2 = out[0][2], out[1][2]
        self.assertEqual(p1["model_sha256"], p2["model_sha256"]); self.assertEqual(p1["verdict"]["verdict"], "NOT_QUALIFIED"); self.assertIn("calibration_ece", p1["verdict"]["failed"])
        self.assertEqual(p1["production"], "NO-GO"); self.assertLessEqual(p1["resources"]["extra_peak_rss_mib"], 256); self.assertLessEqual(p1["resources"]["wall_s"], 900)
        for d in (out[0][0], out[1][0]): shutil.rmtree(d, ignore_errors=True)
    def test_modified_gates_after_freeze_rejected_in_run(self):
        import pilot
        from unt.adapters import nano02_ref as A
        d = tempfile.mkdtemp(); gates, digest = A.gates(None)
        j = C.TrainingJob(slot="nano.02", method="relational", adapter="x", seeds=(21,), dataset_ref="x", gates_digest="0" * 64)
        class Ad: prepare = staticmethod(A.prepare); gates = staticmethod(A.gates); baseline = staticmethod(A.baseline); train = staticmethod(A.train); evaluate = staticmethod(A.evaluate)
        s = JobStore(os.path.join(d, "s")); r = ModelRegistry(os.path.join(d, "r"))
        with self.assertRaises(C.ContractError): run_job(j, Ad, s, r)
        self.assertEqual(s.state(j.job_id()), "FAILED"); self.assertFalse(os.path.exists(os.path.join(d, "s", "leases", "nano.02.lease"))); shutil.rmtree(d, ignore_errors=True)
if __name__ == "__main__": unittest.main(verbosity=1)
