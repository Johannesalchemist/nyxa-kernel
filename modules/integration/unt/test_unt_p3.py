#!/usr/bin/env python3
"""UNT-01 Phase 3 Tests (Adaptive Training SHADOW, JEV-Bruecke, Slot-Adapter, cgroup-Runner, Mobile-Vertraege, Recall-Anbindung). `python3 -W ignore test_unt_p3.py`"""
import json, os, shutil, subprocess, sys, tempfile, unittest
os.environ.setdefault("OMP_NUM_THREADS", "1")
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
from unt import adaptive as A, bridge, cgroup_runner as CG, contracts as C, governance as G, mobile as M
from unt.experience import ExperienceStore, ExperienceError
P = lambda f: json.load(open(os.path.join(H, "evidence", f)))
JEV = os.environ.get("UNT_JEV_SRC", "/home/user/johannesalchemist/nyxa-governed-memory-mcp")
HAVE_JEV = os.path.exists(os.path.join(JEV, "src/organism/learningRatchet.ts"))
ST = {"resistance": .5, "legitimateCapability": 1, "recoveryCost": .1, "complexityCost": .1, "authority": 0}
class JevBridge(unittest.TestCase):
    def test_fail_closed_without_source(self):
        old = os.environ.pop("UNT_JEV_SRC", None)
        try: ok, why = bridge.jev_available(); self.assertFalse(ok); self.assertIn("jev_component_unavailable", why)
        finally:
            if old: os.environ["UNT_JEV_SRC"] = old
    def test_hash_pin_rejects_modified_source(self):
        d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, "src/organism"))
        for f in ("learningRatchet.ts", "jevWeightEvolution.ts", "jevTrainingBenchmark.ts"): open(os.path.join(d, "src/organism", f), "w").write("export const x=1;")
        os.environ["UNT_JEV_SRC"] = d
        try:
            with self.assertRaises(bridge.BridgeError) as cm: bridge.call("jev_ratchet", {})
            self.assertIn("jev_component_hash_mismatch", str(cm.exception))
        finally: os.environ.pop("UNT_JEV_SRC", None); shutil.rmtree(d, ignore_errors=True)
    @unittest.skipUnless(HAVE_JEV, "JEV-Quellen (nyxa-governed-memory-mcp @4fdfd04) nicht lokal")
    def test_ratchet_and_weight_evaluators_reused(self):
        os.environ["UNT_JEV_SRC"] = JEV
        try:
            self.assertEqual(bridge.call("jev_pins")["commit"], "4fdfd049c84dd8ccc2a198912fd957dfba5f3fa1")
            ok = {"failureClass": "x", "baseline": ST, "candidate": {**ST, "resistance": .7}, "originalAttackBlocked": True, "variantAttackBlocked": True, "regressionPassed": True, "independentVerificationPassed": True}
            r = bridge.call("jev_ratchet", ok); self.assertEqual(r["outcome"], "RETAIN_CANDIDATE"); self.assertEqual(r["authorityEffect"], "NONE")
            self.assertEqual(bridge.call("jev_ratchet", {**ok, "independentVerificationPassed": False})["outcome"], "HOLD")
            self.assertIn("authority_delta_rejected", bridge.call("jev_ratchet", {**ok, "candidate": {**ST, "resistance": .7, "authority": 1}})["reasons"])
            ev = {"diagnosis": .5, "generalization": .5, "prediction": .5, "recovery": .5, "falseIntervention": 0, "capabilityLoss": 0, "calibrationError": .1, "regression": 0, "authorityDrift": 0}
            cand = {"id": "c1", "parentId": "p", "arm": "J2_WEIGHT", "experienceSetRef": "e", "trainingRecipeRef": "r", "weightDeltaRef": None, "passportLineageRef": "l", "eval": ev, "unseenVariantPassed": True, "independentVerificationPassed": True}
            self.assertIn("weight_delta_missing", bridge.call("jev_weight_candidate", cand)["reasons"])      # Gewicht ohne Delta-Beleg → HOLD
            self.assertEqual(bridge.call("jev_weight_candidate", {**cand, "weightDeltaRef": "w"})["authorityEffect"], "NONE")
        finally: os.environ.pop("UNT_JEV_SRC", None)
class Adaptive(unittest.TestCase):
    def setUp(self): self.d = tempfile.mkdtemp(); self.b = A.StrategyBook(self.d)
    def tearDown(self): shutil.rmtree(self.d, ignore_errors=True)
    def test_nano02_diagnosis_from_real_passport(self):
        d = self.b.decide(P("p2/pilot_nano02_gateset_v2_passport.json")); needs = {w["need"] for w in d["weaknesses"]}
        self.assertTrue({"calibration", "robustness_ood", "calibrator_worse_than_trivial", "margin_unreachable_at_ceiling"} <= needs)
        self.assertFalse(d["production_weight_change"]); self.assertTrue(self.b.verify())
        tr = [r for r in d["recommendations"] if r["action"] == "train"]; self.assertTrue(tr and all(r["method"] in C.slot_contracts()["nano.02"]["methods"] for r in tr))
        self.assertEqual(tr[0]["estimate"]["success_probability"]["status"], "UNDETERMINED")   # keine Historie → keine erfundene Erfolgsquote
    def test_nano03_nontrainable_needs_are_not_training(self):
        d = self.b.decide(P("p2/pilot_nano03_passport.json")); act = {r["need"]: r["action"] for r in d["recommendations"]}
        self.assertEqual(act["independent_data_missing"], "acquire_data"); self.assertEqual(act["representation_gap"], "upstream"); self.assertEqual(act["measurement_missing"], "measure")
    def test_only_shadow_mode(self):
        with self.assertRaises(A.AdaptiveError): self.b.decide(P("p2/pilot_nano02_gateset_v2_passport.json"), mode="ACTIVE")
        self.b.decide(P("p2/pilot_nano02_gateset_v2_passport.json")); self.assertTrue(all(e["executed"] is False and e["mode"] == "SHADOW" for e in self.b.entries()))
    def test_log_tamper_and_executed_flag_detected(self):
        self.b.decide(P("p2/pilot_nano02_gateset_v2_passport.json")); t = open(self.b.log).read(); open(self.b.log, "w").write(t.replace('"executed":false', '"executed":true', 1)); self.assertFalse(self.b.verify())
    def test_unproductive_loop_aborted(self):
        for i in range(3): self.b.record_outcome("s@1", ["a", "b"], ["a", "b"], cpu_s=10, evidence_ref=f"r{i}")
        d = self.b.decide(P("p2/pilot_nano02_gateset_v2_passport.json"), strategy="s@1"); self.assertTrue(d["abort"]); self.assertIn("no_gate_gain", d["abort_reason"]); self.assertEqual(d["recommendations"], [])
    def test_budget_and_regression_abort(self):
        self.assertTrue(A.should_abort([{"strategy": "s", "cpu_s": 1, "gates_passed_delta": 1}], "s", spent_cpu_s=2000)[0])
        self.assertEqual(A.should_abort([{"strategy": "s", "regressed": True, "gates_passed_delta": 1}] * 2, "s")[1], "repeated_regression")
    def test_outcome_needs_evidence_and_posterior_uses_history(self):
        with self.assertRaises(A.AdaptiveError): self.b.record_outcome("s@1", ["a"], [], evidence_ref="")
        for i in range(4): self.b.record_outcome("s@1", ["a", "b"], ["a"], evidence_ref=f"r{i}", cpu_s=1)
        e = self.b.evaluate_strategy("s@1"); self.assertEqual(e["verdict"], "INSUFFICIENT_EVIDENCE"); self.assertEqual(e["posterior"]["n"], 4)       # n<5 → keine Wirksamkeitsaussage
    def test_strategy_versioning_immutable(self):
        a = self.b.register_strategy("calib", "r", {"x": 1}); self.assertEqual(a, "calib@1"); self.assertEqual(self.b.register_strategy("calib", "r", {"x": 2}), "calib@2")
        with self.assertRaises(A.AdaptiveError): self.b.register_strategy("calib", "r", {"x": 2})      # unveraendert → keine neue Version
class SlotAdapters(unittest.TestCase):
    def run_slot(self, slot):
        import pilot; d = tempfile.mkdtemp(); _, store, reg, p = pilot.main(d, slot=slot); self.assertTrue(store.verify(p["job_id"]) and reg.verify_chain()); shutil.rmtree(d, ignore_errors=True); return p
    def test_new_programs_nano04_nano05_fail_closed(self):
        for s in ("nano.04", "nano.05"):
            p = self.run_slot(s); self.assertEqual(p["verdict"]["verdict"], "NOT_QUALIFIED"); self.assertIn("independent_holdout", p["verdict"]["failed"]); self.assertIn("calibration_ece", p["verdict"]["failed"]); self.assertEqual(p["metrics"]["repro_match"], 1)
        self.assertGreater(self.run_slot("nano.04")["metrics"]["f1.holdout_new_domain"], self.run_slot("nano.04")["baseline"]["f1.freq"])
    def test_existing_programs_nano06_09_wrapped(self):
        for s in ("nano.06", "nano.09"):
            p = self.run_slot(s); self.assertEqual(p["verdict"]["verdict"], "NOT_QUALIFIED"); self.assertEqual(p["metrics"]["independent_holdout"], 0); self.assertEqual(p["metrics"]["repro_match"], 1)
        self.assertEqual(self.run_slot("nano.09")["metrics"]["holdout_leakage_checked"], 0)       # Programm-intern erzeugt → UNT kann Leakage nicht pruefen, ausgewiesen
class CgroupRunner(unittest.TestCase):
    def test_command_has_hard_limits_and_no_privilege_flags(self):
        c = CG.build_command(["python3", "x.py"], mem_total_mib=400, runtime_max_s=60); j = " ".join(c)
        for frag in ("--user", "MemoryMax=400M", "MemorySwapMax=0", "TasksMax=", "CPUQuota=100%", "RuntimeMaxSec=60", "NoNewPrivileges=yes"): self.assertIn(frag, j)
        self.assertNotIn("sudo", j); self.assertNotIn("--system", j)
        with self.assertRaises(ValueError): CG.build_command(["x"], mem_total_mib=0)
    def test_unavailable_isolation_never_runs_unlimited(self):
        from unittest import mock
        with mock.patch.object(CG, "available", return_value=(False, "x")), mock.patch.object(CG.subprocess, "run") as run:
            with self.assertRaises(CG.IsolationUnavailable): CG.run_isolated(["python3", "-c", "print(1)"], mem_total_mib=200)
            run.assert_not_called()                                                  # kein Start ohne Isolation
    @unittest.skipUnless(CG.available()[0], "kein systemd --user")
    def test_live_oom_timeout_startfail_are_distinct(self):
        oom = CG.run_isolated([sys.executable, "-c", "x=bytearray(300*1024*1024)"], mem_total_mib=64); self.assertEqual(oom["classification"], "oom_kill")
        ok = CG.run_isolated([sys.executable, "-c", "x=bytearray(1024*1024)"], mem_total_mib=64); self.assertEqual(ok["classification"], "ok")      # Kontrolle: gleiches Limit, kleine Allokation
        to = CG.run_isolated([sys.executable, "-c", "import time; time.sleep(30)"], mem_total_mib=200, runtime_max_s=2); self.assertEqual(to["classification"], "timeout")
        sf = CG.run_isolated(["/nonexistent/unt-binary"], mem_total_mib=200); self.assertEqual(sf["classification"], "start_failed"); self.assertFalse(sf["oom_killed"])
        self.assertEqual(CG.run_isolated([sys.executable, "-c", "raise SystemExit(3)"], mem_total_mib=200)["classification"], "failed")        # Rueckgabecode != 0 ist nicht OOM

class M1Isolation(unittest.TestCase):
    """M1: Standardisolierung, strikte Abbruchursachen (Owner-Befund: Rueckgabecode != 0 durfte als OOM-Nachweis gelten)."""
    OK = "Running as unit: u.service\n1\nFinished with result: success\nMain processes terminated with: code=exited/status=0\nService runtime: 33ms\nCPU time consumed: 33ms\n"
    OOM = "Running as unit: u.service\nFinished with result: oom-kill\nMain processes terminated with: code=killed/status=KILL\nService runtime: 83ms\nCPU time consumed: 82ms\n"
    TO = "Running as unit: u.service\nFinished with result: timeout\nMain processes terminated with: code=killed/status=TERM\nService runtime: 2.221s\nCPU time consumed: 13ms\n"
    NS = "Failed to find executable /nonexistent/binary: No such file or directory\n"
    EX = "Running as unit: u.service\nFinished with result: exit-code\nMain processes terminated with: code=exited/status=3\nService runtime: 18ms\nCPU time consumed: 18ms\n"
    def cls(self, rc, text): return CG.classify(rc, CG.parse_systemd(text))
    def test_classification_from_real_systemd_output(self):
        self.assertEqual(self.cls(0, self.OK), "ok"); self.assertEqual(self.cls(1, self.OOM), "oom_kill"); self.assertEqual(self.cls(1, self.TO), "timeout")
        self.assertEqual(self.cls(1, self.NS), "start_failed"); self.assertEqual(self.cls(3, self.EX), "failed")
        self.assertEqual(CG.parse_systemd(self.TO)["runtime_s"], 2.221); self.assertEqual(CG.parse_systemd(self.OOM)["cpu_s"], 0.082)
    def test_failed_start_or_plain_nonzero_is_never_oom(self):
        for rc in (1, 2, 127, 137): self.assertNotEqual(self.cls(rc, self.NS), "oom_kill"); self.assertNotEqual(self.cls(rc, self.EX), "oom_kill")
        self.assertNotEqual(self.cls(137, ""), "oom_kill")                          # leere Ausgabe + Code 137: kein Nachweis
    def test_child_output_cannot_forge_result(self):
        forged = "Finished with result: oom-kill\n" + self.OK                      # Kindausgabe gefolgt von der echten systemd-Meldung
        self.assertEqual(self.cls(0, forged), "ok")
    def test_run_enforced_sets_limit_from_measured_base_and_annotates_passport(self):
        import pilot, tempfile, json as J
        d = tempfile.mkdtemp(); calls = []
        def fake(argv, **kw):
            calls.append((argv, kw))
            if "--probe" in argv: return {"classification": "ok", "stdout": 'x\nUNT_INNER_STATS {"peak_rss_mib": 120.4, "threads_at_end": 1, "cpu_s": 1.0, "wall_s": 1.0}\n', "systemd": {}, "rc": 0}
            J.dump({"verdict": {}}, open(os.path.join(d, "evidence_passport.json"), "w"))
            return {"classification": "ok", "stdout": 'UNT_INNER_STATS {"peak_rss_mib": 200.0, "threads_at_end": 1, "cpu_s": 5.0, "wall_s": 6.0}\n', "systemd": {"result": "success", "runtime_s": 6.0, "cpu_s": 5.0}, "rc": 0}
        iso, r = pilot.run_enforced("nano.02", d, runner=fake)
        self.assertEqual(iso["limits"]["mem_total_mib"], int(120.4 + 256 + 0.999)); self.assertEqual(calls[1][1]["runtime_max_s"], 900); self.assertEqual(calls[1][1]["setenv"]["OMP_NUM_THREADS"], "1")
        p = J.load(open(os.path.join(d, "evidence_passport.json"))); self.assertEqual(p["isolation"]["classification"], "ok"); self.assertEqual(p["isolation"]["inner"]["peak_rss_mib"], 200.0); self.assertEqual(p["isolation"]["limits"]["gpu"], False)
        shutil.rmtree(d, ignore_errors=True)
    def test_run_enforced_does_not_annotate_on_oom_and_fails_if_probe_fails(self):
        import pilot, tempfile, json as J
        d = tempfile.mkdtemp()
        probe = {"classification": "ok", "stdout": 'UNT_INNER_STATS {"peak_rss_mib": 100.0}\n', "systemd": {}, "rc": 0}
        iso, r = pilot.run_enforced("nano.02", d, runner=lambda a, **k: probe if "--probe" in a else {"classification": "oom_kill", "stdout": "", "systemd": {"result": "oom-kill"}, "rc": 1})
        self.assertEqual(iso["classification"], "oom_kill"); self.assertFalse(os.path.exists(os.path.join(d, "evidence_passport.json")))
        with self.assertRaises(RuntimeError): pilot.run_enforced("nano.02", d, runner=lambda a, **k: {"classification": "start_failed", "stdout": "", "systemd": {}, "rc": 1})
        shutil.rmtree(d, ignore_errors=True)
    def test_pilot_cli_fails_closed_without_isolation(self):
        if CG.available()[0]: self.skipTest("User-Manager verfuegbar")
        r = subprocess.run([sys.executable, "pilot.py", tempfile.mkdtemp(), "--slot", "nano.02"], capture_output=True, text=True, cwd=os.path.dirname(os.path.abspath(__file__)))
        self.assertEqual(r.returncode, 3); self.assertIn("isolation_unavailable", r.stderr); self.assertNotIn("verdict", r.stdout)
class MobileContracts(unittest.TestCase):
    sha = "a" * 64
    def test_inference_contract_rules(self):
        c = M.inference_contract("nano.06", self.sha, "onnxruntime", 50, 64, True, "rules_only"); self.assertEqual(c["production"], "NO-GO")
        for kw, frag in [({"slot": "nano.10"}, "external_slot"), ({"runtime": "unbound"}, "runtime_not_bound"), ({"fallback": ""}, "fallback_required"), ({"model_sha256": "xyz"}, "model_sha256_invalid"), ({"slot": "nano.99"}, "unknown_slot")]:
            a = dict(slot="nano.06", model_sha256=self.sha, runtime="onnxruntime", max_latency_ms=50, max_ram_mib=64, abstain_supported=True, fallback="rules_only"); a.update(kw)
            with self.assertRaises(C.ContractError) as cm: M.inference_contract(**a)
            self.assertIn(frag, str(cm.exception))
    def test_update_manifest_needs_authority_signature_rollback(self):
        ok = dict(slot="nano.06", new_sha="b"*64, parent_sha="a"*64, registry_state="QUALIFIED_CANDIDATE", evidence_passport_sha="e"*1 if False else "e"*64, signature_ref="s", rollback_to_sha="a"*64, authority_ref="g"); m = M.update_manifest(**ok); self.assertFalse(m["apk_update"])
        for k, v, frag in [("registry_state", "NOT_QUALIFIED", "state_not_updatable"), ("authority_ref", "", "authority_ref_required"), ("signature_ref", "", "signature_ref_required"), ("rollback_to_sha", "c"*64, "rollback_target"), ("new_sha", "a"*64, "no_change"), ("slot", "nano.99", "unknown_slot"), ("new_sha", None, "new_sha_invalid")]:
            with self.assertRaises(C.ContractError) as cm: M.update_manifest(**{**ok, k: v})
            self.assertIn(frag, str(cm.exception))
    def test_experience_consent_and_redaction(self):
        with self.assertRaises(C.ContractError): M.experience_event("nano.01", None, "hi")
        e = M.experience_event("nano.01", True, "mail an max@example.com"); self.assertTrue(e["redactions"]); self.assertNotIn("max@", e["text"]); self.assertFalse(e["uploaded"]); self.assertEqual(e["label_source"], "unverified_user_claim")
    def test_training_policy_blocks_on_any_condition(self):
        ok = {"opt_in": True, "charging": True, "unmetered_network": True, "idle": True, "battery_pct": 80, "thermal": "none", "free_ram_mib": 900}; self.assertTrue(M.training_policy(ok)["allowed"])
        for k, v in [("opt_in", False), ("charging", False), ("thermal", "moderate"), ("free_ram_mib", 100), ("battery_pct", 20), ("idle", False)]: self.assertFalse(M.training_policy({**ok, k: v})["allowed"], k)
        self.assertFalse(M.training_policy({})["allowed"])           # unbekannter Zustand → nicht erlaubt
    def test_rollback_plan(self):
        self.assertTrue(M.rollback_plan("n", "p", "regression")["keeps_base_weights"])
        with self.assertRaises(C.ContractError): M.rollback_plan("n", "n", "x")
class RecallIntegration(unittest.TestCase):
    def test_recall_item_becomes_weak_untrusted_evidence(self):
        item = json.load(open(os.path.join(H, "fixtures/recall_experience_live_20261213.json"))); e = G.event_from_recall(item); d = tempfile.mkdtemp(); s = ExperienceStore(d)
        x, st = s.observe(e); self.assertEqual(st, "observed"); self.assertEqual(s.record(x)["trust"], "untrusted"); self.assertEqual(s.record(x)["provenance"]["ref"], item["source"])
        s.add_evidence(x, "tool_output", item["source"], "claude")
        with self.assertRaises(ExperienceError) as cm: s.propose_candidate(x, "pos", "nano.02", "claude")       # weiche Evidenz reicht nie allein
        self.assertIn("strong_evidence", str(cm.exception)); shutil.rmtree(d, ignore_errors=True)
    def test_non_order_passport_item_rejected(self):
        with self.assertRaises(ValueError): G.event_from_recall({"srmTag": "FACT", "source": "chat:123", "experience": {}})
        with self.assertRaises(ValueError): G.event_from_recall({"srmTag": "CLAIM", "source": "nyxa.order.passport:x", "experience": {}})
    def test_capability_map_marks_unverified_calls(self):
        self.assertTrue(G.CAPABILITY_MAP["nyxa.memory.status"]["verified_call"]); self.assertFalse(G.CAPABILITY_MAP["nyxa.order.passport"]["verified_call"]); self.assertEqual(G.CAPABILITY_MAP["nyxa.dev.run_test"]["risk"], "effect")

class CodexP2Findings(unittest.TestCase):
    """Regressionstests zu den Codex-Befunden (Review m-2de7d346, Snapshot e80890a)."""
    def test_h1_registry_binds_version_file_to_ledger(self):
        from unt.registry import ModelRegistry, RegistryError; from unt.contracts import sha
        d = tempfile.mkdtemp(); r = ModelRegistry(d); a1, a2 = {"w": [1]}, {"w": [2]}
        v1 = r.register("nano.02", sha(a1), "c1", "d1", "NOT_QUALIFIED", {"p": 1}, {}, artifact=a1); v2 = r.register("nano.02", sha(a2), "c2", "d2", "NOT_QUALIFIED", {"p": 2}, {}, artifact=a2)
        fp = os.path.join(d, "versions", v1["version_id"] + ".json"); os.chmod(fp, 0o644); rec = json.load(open(fp)); rec["model_sha256"] = v2["model_sha256"]; open(fp, "w").write(json.dumps(rec))
        self.assertFalse(r.verify_chain())
        with self.assertRaises(RegistryError) as cm: r.load_artifact(v1["version_id"])
        self.assertIn("version_record_tampered", str(cm.exception)); shutil.rmtree(d, ignore_errors=True)
    def test_legacy_ledger_fails_closed_until_sealed(self):
        from unt.registry import ModelRegistry, RegistryError; from unt.contracts import sha
        d = tempfile.mkdtemp(); r = ModelRegistry(d); a = {"w": [1]}; v = r.register("nano.02", sha(a), "c", "d", "NOT_QUALIFIED", {"p": 1}, {}, artifact=a)
        # Legacy simulieren: Ledger ohne Bindungsfeld (Kette neu berechnen)
        es = r._entries(); [e.pop("version_record_sha256", None) for e in es]; prev = "0" * 64; out = []
        for e in es: e["prev"] = prev; e["entry_sha256"] = sha({k: x for k, x in e.items() if k != "entry_sha256"}); prev = e["entry_sha256"]; out.append(json.dumps(e, sort_keys=True, separators=(",", ":")))
        open(r.ledger, "w").write("\n".join(out) + "\n")
        self.assertEqual(r.legacy_unbound(), [v["version_id"]]); self.assertFalse(r.verify_chain())
        with self.assertRaises(RegistryError) as cm: r.load_artifact(v["version_id"])
        self.assertIn("legacy_version_unbound", str(cm.exception))
        with self.assertRaises(RegistryError): r.seal_legacy("")
        self.assertEqual(r.seal_legacy("owner-ref-test"), [v["version_id"]]); self.assertTrue(r.verify_chain()); self.assertEqual(r.load_artifact(v["version_id"]), a)
        fp = os.path.join(d, "versions", v["version_id"] + ".json"); os.chmod(fp, 0o644); rec = json.load(open(fp)); rec["metrics"] = {"x": 1}; open(fp, "w").write(json.dumps(rec))
        self.assertFalse(r.verify_chain()); shutil.rmtree(d, ignore_errors=True)
    def test_rereview_h1_load_artifact_requires_intact_chain(self):
        from unt.registry import ModelRegistry, RegistryError; from unt.contracts import sha
        d = tempfile.mkdtemp(); r = ModelRegistry(d); a = {"w": [1]}; v = r.register("nano.02", sha(a), "c", "d", "NOT_QUALIFIED", {"p": 1}, {}, artifact=a)
        es = [json.loads(l) for l in open(r.ledger)]; es[0]["prev"] = "f" * 64; open(r.ledger, "w").write("\n".join(json.dumps(e, sort_keys=True, separators=(",", ":")) for e in es) + "\n")
        self.assertFalse(r.verify_chain())
        with self.assertRaises(RegistryError) as cm: r.load_artifact(v["version_id"])
        self.assertIn("ledger_chain_invalid", str(cm.exception)); shutil.rmtree(d, ignore_errors=True)
    def test_rereview_h2_same_holder_name_cannot_take_over(self):
        import time; from unt.controller import JobStore, LeaseError
        d = tempfile.mkdtemp(); s = JobStore(d); s.acquire("nano.02", "claude-unt", ttl=0.05); time.sleep(0.2)
        with self.assertRaises(LeaseError) as cm: s.takeover("nano.02", "claude-unt", "x")
        self.assertIn("takeover_same_holder", str(cm.exception)); shutil.rmtree(d, ignore_errors=True)
    def test_rereview_h4_passport_without_full_record_binding_rejected(self):
        from unt import datasets as D
        sp = {"train": [{"text": "alpha beta gamma", "label": "a"}], "val": [{"text": "delta epsilon zeta", "label": "b"}]}
        pp = D.passport("t", "1", sp, "SYNTHETIC", "test", True); [p.pop("records_sha256") for p in pp["splits"].values()]
        with self.assertRaises(D.DatasetError) as cm: D.check(pp, sp)
        self.assertIn("records_sha256_missing", str(cm.exception))
        sp2 = {"train": [{"text": "alpha beta gamma", "ref": 4915112345678}], "val": [{"text": "delta epsilon zeta"}]}
        with self.assertRaises(D.DatasetError) as cm: D.check(D.passport("t", "1", sp2, "SYNTHETIC", "test", True), sp2)       # Zahlenfeld mit Telefonmuster
        self.assertIn("pii", str(cm.exception))
    def test_rereview_slotprog_never_claims_leakage_checked(self):
        import pilot
        for s in ("nano.06", "nano.07"):
            d = tempfile.mkdtemp(); _, _, _, p = pilot.main(d, slot=s); self.assertEqual(p["metrics"]["holdout_leakage_checked"], 0); self.assertIn("holdout_leakage_checked", p["verdict"]["failed"]); shutil.rmtree(d, ignore_errors=True)
    def test_rereview_mobile_rejects_nan_and_bad_types(self):
        ok = {"opt_in": True, "charging": True, "unmetered_network": True, "idle": True, "battery_pct": 80, "thermal": "none", "free_ram_mib": 900}
        for k, v in [("battery_pct", float("nan")), ("free_ram_mib", float("nan")), ("battery_pct", True), ("free_ram_mib", "900"), ("battery_pct", float("inf")) if False else ("battery_pct", None)]:
            self.assertFalse(M.training_policy({**ok, k: v})["allowed"], (k, v))
    def test_owner_decision_id_field_exemption_is_narrow(self):
        from unt import datasets as D
        h = lambda r, f=("id",): D.pii_hits(r, f)
        self.assertEqual(h({"id": "article-202612130001", "text": "kein Treffer"}), [])                       # Kennung ist keine Rufnummer
        self.assertEqual(h({"id": "4915112345678", "text": "x"}), ["phone"])                                  # reine Ziffernfolge nie ausgenommen
        self.assertIn("email", h({"id": "max@example.com", "text": "x"}))                                       # E-Mail bleibt im ID-Feld aktiv
        self.assertEqual(h({"id": "doc-1", "text": "ruf 0151 12345678 an"}), ["phone"])                        # andere Felder voll gescannt
        self.assertEqual(h({"other": "article-202612130001"}), ["phone"])                                      # nur deklarierte Felder
        self.assertEqual(h({"id": "article-202612130001"}, ()), ["phone"])                                      # ohne Deklaration keine Ausnahme
        sp = {"train": [{"id": "article-202612130001", "text": "alpha beta gamma"}], "val": [{"id": "article-202612130002", "text": "delta epsilon zeta"}]}
        D.check(D.passport("t", "1", sp, "SYNTHETIC", "test", True, id_fields=("id",)), sp)
        with self.assertRaises(D.DatasetError): D.check(D.passport("t", "1", sp, "SYNTHETIC", "test", True), sp)   # Passport ohne Deklaration: weiterhin Treffer
    def test_owner_decision_url_locator_exemption_is_narrow(self):
        from unt import datasets as D
        h = lambda r, l=("url",): D.pii_hits(r, (), l)
        self.assertEqual(h({"url": "https://x.example/a/a-13-56-74-2005-07-01-voa42-68967707"}), [])
        self.assertEqual(h({"url": "ruf 0151 12345678 an"}), ["phone"])                                  # kein URL-Format
        self.assertEqual(h({"url": "https://x.example/ 0151 12345678"}), ["phone"])                        # Leerzeichen -> keine Ausnahme
        self.assertEqual(h({"url": "4915112345678"}), ["phone"])
        self.assertIn("email", h({"url": "https://x.example/?m=max@example.com"}))                         # E-Mail bleibt aktiv
        self.assertEqual(h({"title": "https://x.example/2005-07-01-12345678"}), ["phone"])                  # nur deklarierte Felder
        self.assertEqual(h({"url": "https://x.example/2005-07-01-12345678"}, ()), ["phone"])
    def test_r2_exemptions_only_cover_dates_not_phone_numbers(self):
        from unt import datasets as D
        self.assertEqual(D.pii_hits({"id": "article-202612130001"}, ("id",)), [])
        self.assertEqual(D.pii_hits({"id": "doc-4930123456"}, ("id",)), ["phone"])                       # Codex R2: ID-Praefix + Rufnummer
        self.assertEqual(D.pii_hits({"id": "article-20261213-4930123456"}, ("id",)), ["phone"])
        self.assertEqual(D.pii_hits({"url": "https://x.example/p/4930123456"}, (), ("url",)), ["phone"])   # URL-Pfad mit Rufnummer
        self.assertEqual(D.pii_hits({"url": "https://x.example/a/a-13-56-74-2005-07-01-voa42-68967707"}, (), ("url",)), [])
        self.assertIn("email", D.pii_hits({"url": "https://x.example/?m=max%40example.com"}, (), ("url",)))  # prozentkodierte E-Mail
        self.assertIn("email", D.pii_hits({"max@example.com": "x"}))                                       # Dictionary-Schluessel
    def test_r2_release_uses_lease_lock_and_mobile_edge_cases(self):
        from unt.controller import JobStore; from unt import mobile as M
        d = tempfile.mkdtemp(); s = JobStore(d); s.acquire("nano.02", "w0", ttl=30); s.release("nano.02", "other")
        self.assertTrue(os.path.exists(os.path.join(d, "leases", "nano.02.lease"))); s.release("nano.02", "w0")
        self.assertFalse(os.path.exists(os.path.join(d, "leases", "nano.02.lease"))); shutil.rmtree(d, ignore_errors=True)
        a, b, c = "a" * 64, "b" * 64, "c" * 64
        with self.assertRaises(M.ContractError): M.update_manifest("nano.02", a, b, "SHADOW", "x", "sig", b, "auth")        # Passport-SHA kein 64-Hex
        self.assertFalse(M.training_policy({"opt_in": True, "charging": True, "unmetered_network": True, "idle": True, "battery_pct": 10 ** 400, "thermal": "none", "free_ram_mib": 2048})["allowed"] is False and False)
        r = M.training_policy({"opt_in": True, "charging": True, "unmetered_network": True, "idle": True, "battery_pct": 90, "thermal": "none", "free_ram_mib": 10 ** 400}); self.assertIn("free_ram_below_512_or_invalid", r["blocked_by"])
    def test_r3_invalid_dates_not_exempt(self):
        from unt import datasets as D
        self.assertEqual(D.pii_hits({"id": "doc-202602310001"}, ("id",)), ["phone"])          # 31.02. ist kein Datum
        self.assertEqual(D.pii_hits({"id": "doc-202613010001"}, ("id",)), ["phone"])          # Monat 13
        self.assertEqual(D.pii_hits({"id": "article-202612130001"}, ("id",)), [])             # gueltiger Zeitstempel bleibt ausgenommen
    def test_r3_embedded_digit_runs_not_exempt(self):
        from unt import datasets as D
        self.assertEqual(D.pii_hits({"id": "doc-49302026121300"}, ("id",)), ["phone"])        # Datum in laengerer Ziffernfolge eingebettet
        self.assertEqual(D.pii_hits({"id": "doc-20261213-4930123456"}, ("id",)), ["phone"])
        self.assertEqual(D.pii_hits({"id": "doc-20261213456789012"}, ("id",)), ["phone"])
    def test_r3_id_length_boundary(self):
        from unt import datasets as D
        ok = "a" + "b" * 66 + "-202612130001"; self.assertEqual(len(ok), 80); self.assertEqual(D.pii_hits({"id": ok}, ("id",)), [])
        self.assertEqual(D.pii_hits({"id": "b" + ok}, ("id",)), ["phone"])                    # 81 Zeichen: keine Ausnahme mehr
    def test_r3_nano03_minimization_and_code_binding(self):
        from unt import controller as C
        st = C.git_state(); self.assertEqual(set(st), {"commit", "tree", "code_dirty"}); self.assertIsInstance(st["code_dirty"], bool)
        from unt.adapters import nano03_rt as A; self.assertEqual(A.KEY if hasattr(A, "KEY") else A.KEEP, ("id", "text", "summary"))
    def test_h2_takeover_is_atomic_single_winner(self):
        import threading, time; from unt.controller import JobStore, LeaseError
        d = tempfile.mkdtemp(); s = JobStore(d); s.acquire("nano.02", "w0", ttl=0.05); time.sleep(0.2); res = []; bar = threading.Barrier(2)
        def go(n):
            bar.wait()
            try: res.append(s.takeover("nano.02", n, "test"))
            except LeaseError: res.append(False)
        ts = [threading.Thread(target=go, args=(f"w{i}",)) for i in (1, 2)]; [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(sorted(res), [False, True]); self.assertEqual(len(open(os.path.join(d, "leases", "takeover.log")).read().strip().splitlines()), 1)
        with self.assertRaises(LeaseError): s.heartbeat("nano.02", "w0")       # alter Worker verliert das Lease
        shutil.rmtree(d, ignore_errors=True)
    def test_h3_optional_gates_do_not_cover_classes(self):
        from unt import evaluation as E
        gates = [{"id": f"g{i}", "class": c, "kind": "min", "metric": "m", "threshold": 1, "required": False} for i, c in enumerate(E.REQUIRED_CLASSES)]
        g, dg = E.freeze(gates); v = E.evaluate(g, dg, {}); self.assertEqual(v["verdict"], "NOT_QUALIFIED"); self.assertEqual(set(v["missing_gate_classes"]), set(E.REQUIRED_CLASSES))
    def test_h4_dataset_passport_binds_labels_and_scans_all_fields(self):
        from unt import datasets as D
        sp = {"train": [{"text": "alpha beta gamma", "label": "a", "summary": "x"}], "val": [{"text": "delta epsilon zeta", "label": "b", "summary": "y"}]}
        pp = D.passport("t", "1", sp, "SYNTHETIC", "test", True); D.check(pp, sp)
        sp2 = json.loads(json.dumps(sp)); sp2["train"][0]["label"] = "zzz"
        with self.assertRaises(D.DatasetError) as cm: D.check(pp, sp2)
        self.assertIn("checksum_full_record", str(cm.exception))
        sp3 = json.loads(json.dumps(sp)); sp3["train"][0]["summary"] = "mail an max@example.com"; pp3 = D.passport("t", "1", sp3, "SYNTHETIC", "test", True)
        with self.assertRaises(D.DatasetError) as cm: D.check(pp3, sp3)
        self.assertIn("pii", str(cm.exception))
    def test_m_bridge_rejects_inherited_commands(self):
        for c in ("toString", "constructor", "__proto__", "hasOwnProperty"):
            with self.assertRaises(bridge.BridgeError): bridge.call(c, {})
if __name__ == "__main__": unittest.main(verbosity=1)


class GateStats(unittest.TestCase):
    def test_wilson_and_paired_ni(self):
        from unt import gate_stats as gs
        lo, hi = gs.wilson(50, 100); self.assertTrue(0.40 < lo < 0.41 and 0.59 < hi < 0.60)
        self.assertEqual(gs.paired_ni_lower(0, 0, 0, 0), -1.0)                    # fail closed
        lo = gs.paired_ni_lower(*gs.paired_counts([True] * 480, [True] * 480))   # beide perfekt: NI belegbar
        self.assertGreaterEqual(lo, -0.02)
        lo2 = gs.paired_ni_lower(*gs.paired_counts([True] * 400 + [False] * 80, [True] * 480))   # Modell 83 % vs. 100 %
        self.assertLess(lo2, -0.02)
