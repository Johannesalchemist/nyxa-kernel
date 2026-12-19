"""UNT-01E Experience Learning: Observation → Evidence → Learning Candidate → Validation → Training Dataset → Model Candidate → Independent Evaluation.
Nutzt die bestehende continuity-Logik ueber die JSON-Bruecke (Provenienz, Trust, Quarantaene, Validierung durch Nicht-Autoren). Modellantworten und Nutzerfeedback sind Behauptungen, keine Wahrheit."""
import json, os, time
from .contracts import canon, sha
from . import bridge
STATES = ["OBSERVATION", "EVIDENCE", "LEARNING_CANDIDATE", "VALIDATED", "TRAINING_DATASET", "MODEL_CANDIDATE", "INDEPENDENT_EVALUATION"]
SIDE = {"REJECTED", "QUARANTINED"}
NEXT = {s: {STATES[i + 1], "REJECTED"} for i, s in enumerate(STATES[:-1])}; NEXT["INDEPENDENT_EVALUATION"] = set(); NEXT["OBSERVATION"].add("QUARANTINED")
EPISTEMIC = ("observation", "fact", "interpretation", "hypothesis")
STRONG_EVIDENCE = {"test_run", "human", "independent_evaluator"}; WEAK_EVIDENCE = {"tool_output", "model_output", "user_feedback"}
class ExperienceError(Exception): pass
class ExperienceStore:
    def __init__(self, root): self.root = root; os.makedirs(root, exist_ok=True); self.log = os.path.join(root, "events.jsonl"); open(self.log, "a").close()
    def events(self): return [json.loads(l) for l in open(self.log) if l.strip()]
    def _add(self, exp_id, to, actor, data):
        es = self.events(); cur = self.state(exp_id, es)
        if cur is None and to != "OBSERVATION": raise ExperienceError("unknown_experience")
        if cur is not None and to not in NEXT.get(cur, set()) and to not in ("REPEAT", "EVIDENCE_ADDED"): raise ExperienceError(f"illegal_transition:{cur}->{to}")
        e = {"seq": len(es) + 1, "prev": es[-1]["event_sha256"] if es else "0" * 64, "exp_id": exp_id, "to": to, "actor": actor, "data": data}
        e["event_sha256"] = sha(e); open(self.log, "a").write(canon(e) + "\n"); return e
    def verify(self):
        prev = "0" * 64
        for i, e in enumerate(self.events(), 1):
            if e["seq"] != i or e["prev"] != prev or sha({k: v for k, v in e.items() if k != "event_sha256"}) != e["event_sha256"]: return False
            prev = e["event_sha256"]
        return True
    def state(self, exp_id, es=None):
        st = None
        for e in (es if es is not None else self.events()):
            if e["exp_id"] == exp_id and e["to"] in set(STATES) | SIDE: st = e["to"]
        return st
    def _first(self, exp_id): return next(e for e in self.events() if e["exp_id"] == exp_id and e["to"] == "OBSERVATION")
    def record(self, exp_id): return self._first(exp_id)["data"]["record"]
    # --- 1. Observation: Provenienz Pflicht; Dedup ueber Inhalt+Quelle; Wiederholung erhoeht nie das Gewicht
    def observe(self, event, epistemic="observation", claim_source="agent"):
        if epistemic not in EPISTEMIC: raise ExperienceError("epistemic_tag_required")
        rec = bridge.call("capture", event)
        if rec is None: raise ExperienceError("kind_not_recorded")
        exp_id = rec["id"]; es = self.events(); dup = [e for e in es if e["exp_id"] == exp_id and e["to"] == "OBSERVATION"]
        if dup:
            n = 1 + sum(1 for e in es if e["exp_id"] == exp_id and e["to"] == "REPEAT"); self._add(exp_id, "REPEAT", event["agent"], {"count": n, "weight_added": 0})
            return exp_id, "repeat_ignored"
        e = self._add(exp_id, "OBSERVATION", event["agent"], {"record": rec, "epistemic": epistemic, "claim_source": claim_source, "claim_status": "UNVERIFIED_CLAIM", "content_sha256": sha(rec["content"])})
        if rec["quarantined"]: self._add(exp_id, "QUARANTINED", "continuity", {"reason": "instruction_like_untrusted"}); return exp_id, "quarantined"
        return exp_id, "observed"
    def repeats(self, exp_id): return sum(1 for e in self.events() if e["exp_id"] == exp_id and e["to"] == "REPEAT")
    def _check_integrity(self, exp_id):
        f = self._first(exp_id)
        if sha(f["data"]["record"]["content"]) != f["data"]["content_sha256"]: raise ExperienceError("record_tampered")
    # --- 2. Evidence
    def add_evidence(self, exp_id, kind, ref, actor):
        self._check_integrity(exp_id)
        if kind not in STRONG_EVIDENCE | WEAK_EVIDENCE: raise ExperienceError("unknown_evidence_kind")
        st = self.state(exp_id)
        if st == "OBSERVATION": self._add(exp_id, "EVIDENCE", actor, {"kind": kind, "ref": ref, "strong": kind in STRONG_EVIDENCE})
        elif st == "EVIDENCE": self._add(exp_id, "EVIDENCE_ADDED", actor, {"kind": kind, "ref": ref, "strong": kind in STRONG_EVIDENCE})
        else: raise ExperienceError(f"evidence_not_allowed_in:{st}")
    def _evidence(self, exp_id): return [e["data"] for e in self.events() if e["exp_id"] == exp_id and e["to"] in ("EVIDENCE", "EVIDENCE_ADDED")]
    # --- 3. Lernkandidat (Beleg noetig; nur schwache Belege reichen nicht)
    def propose_candidate(self, exp_id, label, slot, proposer):
        self._check_integrity(exp_id)
        if not any(x["strong"] for x in self._evidence(exp_id)): raise ExperienceError("strong_evidence_required")
        self._add(exp_id, "LEARNING_CANDIDATE", proposer, {"label": label, "slot": slot, "proposer": proposer})
    # --- 4. Validierung: nicht durch den Vorschlagenden; ueber continuity.validate (nur trusted+active; erlaubte Validatoren)
    def validate(self, exp_id, by, evidence, validator_id, at=None):
        self._check_integrity(exp_id); cand = next(e for e in self.events() if e["exp_id"] == exp_id and e["to"] == "LEARNING_CANDIDATE")
        if validator_id == cand["data"]["proposer"]: raise ExperienceError("validator_must_differ_from_proposer")
        v = bridge.call("validate", {"record": self.record(exp_id), "validation": {"by": by, "evidence": evidence, "at": at or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}})
        self._add(exp_id, "VALIDATED", validator_id, {"validation": v["validation"]})
    # --- 5. Trainingsdatensatz (nur validierte Erfahrungen)
    def to_dataset(self, exp_ids, name, actor):
        recs = []
        for x in exp_ids:
            if self.state(x) != "VALIDATED": raise ExperienceError(f"not_validated:{x}")
            self._check_integrity(x); c = next(e for e in self.events() if e["exp_id"] == x and e["to"] == "LEARNING_CANDIDATE")["data"]; r = self.record(x)
            recs.append({"text": r["content"], "label": c["label"], "slot": c["slot"], "exp_id": x, "label_source": "validated_experience", "provenance": r["provenance"]})
        for x in exp_ids: self._add(x, "TRAINING_DATASET", actor, {"dataset": name})
        return recs
    def mark_model_candidate(self, exp_ids, version_id, actor):
        for x in exp_ids: self._add(x, "MODEL_CANDIDATE", actor, {"version_id": version_id})
    def mark_independent_evaluation(self, exp_ids, report_sha256, evaluator, actor):
        for x in exp_ids: self._add(x, "INDEPENDENT_EVALUATION", actor, {"report_sha256": report_sha256, "evaluator": evaluator})
