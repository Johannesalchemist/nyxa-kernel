"""UNT-01C Teacher-Student: austauschbarer Teacher-Vertrag. Teacher-Ausgaben sind KEINE Ground Truth (label_source=teacher_pseudo, bis unabhaengig validiert).
Externe Teacher: nur mit Kostenfreigabe + Budget und niemals mit vertraulichen/PII-haltigen Daten. Standardadapter sind lokal und kostenfrei."""
import math, re
from dataclasses import dataclass
from .contracts import sha
from . import datasets
class TeacherError(Exception): pass
@dataclass(frozen=True)
class TeacherSpec:
    id: str; version: str; kind: str = "local"            # local | external
    provenance: str = ""                                  # Herkunft/Lizenz des Teachers (Pflicht)
    cost_per_item_usd: float = 0.0; allows_confidential: bool = False
    def identity(self): return sha({"id": self.id, "version": self.version, "kind": self.kind, "provenance": self.provenance})[:16]
class Budget:
    def __init__(self, max_usd=0.0, approval_ref=""): self.max = max_usd; self.spent = 0.0; self.approval = approval_ref
    def charge(self, usd):
        if usd > 0 and not self.approval: raise TeacherError("cost_approval_required")
        if self.spent + usd > self.max + 1e-12: raise TeacherError(f"budget_exceeded:{self.spent + usd:.4f}>{self.max}")
        self.spent += usd
class Teacher:
    """label(item) -> {"label","confidence"(0..1)}; konkrete Adapter ueberschreiben _label."""
    def __init__(self, spec, fn): 
        if not spec.provenance: raise TeacherError("teacher_provenance_required")
        self.spec = spec; self._fn = fn
    def label(self, items, budget, *, confidential=False):
        s = self.spec
        if s.kind == "external":
            if confidential or any(self._pii(x) for x in items): raise TeacherError("confidential_or_pii_data_to_external_teacher_refused")
        elif confidential and not s.allows_confidential: raise TeacherError("teacher_not_cleared_for_confidential")
        budget.charge(s.cost_per_item_usd * len(items)); out = []
        for x in items:
            r = self._fn(x); c = float(r["confidence"])
            if not (0.0 <= c <= 1.0) or r["label"] is None: raise TeacherError("invalid_teacher_output")
            out.append({"label": r["label"], "confidence": c, "uncertainty": round(1 - c, 4), "teacher": s.id, "teacher_version": s.version, "teacher_identity": s.identity(), "kind": "TEACHER_OUTPUT"})
        return out
    @staticmethod
    def _pii(x): t = x["text"] if isinstance(x, dict) else str(x); return any(rx.search(t) for _, rx in datasets.PII)
def wilson_lower(k, n, z=1.96):
    if n == 0: return 0.0
    p = k / n; return max(0.0, (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n))
def validate_teacher(teacher, gold, budget):
    """Unabhaengige Validierung: Gold stammt NICHT vom Teacher/Trainingspfad. Rueckgabe: Zuverlaessigkeit (Wilson-Untergrenze) und Kalibrierungsluecke."""
    out = teacher.label([g["item"] for g in gold], budget); k = sum(o["label"] == g["gold"] for o, g in zip(out, gold)); n = len(gold)
    conf = sum(o["confidence"] for o in out) / n if n else 0.0
    return {"teacher": teacher.spec.id, "n": n, "acc": k / n if n else 0.0, "wilson_lower": wilson_lower(k, n), "mean_confidence": conf, "calibration_gap": abs(conf - k / n) if n else 1.0}
def ensemble(items, teachers, budget, reliability, *, min_reliability=0.7, max_uncertainty=0.4, confidential=False):
    """Konsens/Widerspruch: je Item Gewichtsabstimmung der zuverlaessigen Teacher; Widerspruch → contested (nicht trainierbar). Rueckgabe je Item mit Qualitaetsflags."""
    use = [t for t in teachers if reliability.get(t.spec.id, {}).get("wilson_lower", 0.0) >= min_reliability]
    if not use: raise TeacherError("no_teacher_above_min_reliability")
    outs = [t.label(items, budget, confidential=confidential) for t in use]; res = []
    for i, it in enumerate(items):
        votes = {}
        for o, t in zip(outs, use): votes[o[i]["label"]] = votes.get(o[i]["label"], 0.0) + reliability[t.spec.id]["wilson_lower"] * o[i]["confidence"]
        labels = {o[i]["label"] for o in outs}; best = max(votes, key=votes.get); unc = 1 - votes[best] / sum(votes.values()) if len(use) > 1 else min(o[i]["uncertainty"] for o in outs)
        contested = len(labels) > 1; ok = (not contested) and unc <= max_uncertainty and len(use) >= 1
        res.append({"item": it, "label": best, "contested": contested, "uncertainty": round(unc, 4), "teachers": [t.spec.identity() for t in use], "accepted": ok, "label_source": "teacher_pseudo"})
    return res
def to_training_records(results, require_independent_validation=True):
    """Nur akzeptierte, nicht widerspruechliche Pseudo-Labels; bleibt als teacher_pseudo markiert (nie 'validated')."""
    return [{"text": r["item"]["text"] if isinstance(r["item"], dict) else str(r["item"]), "label": r["label"], "label_source": "teacher_pseudo", "teachers": r["teachers"], "uncertainty": r["uncertainty"]} for r in results if r["accepted"]]
def contrastive(items, transform):
    """Kontrastive Beispiele: transform(text)->(neuer_text, neues_label) (z. B. Negationsregel); Herkunft bleibt als synthetic_contrast markiert."""
    out = []
    for it in items:
        nt, nl = transform(it)
        if nt and nt != it["text"]: out.append({"text": nt, "label": nl, "label_source": "synthetic_contrast", "from": sha(it["text"])[:12]})
    return out
def disagreements(items, student_pred, teacher_results):
    """Fehlerkorrektur: Student-Teacher-Abweichungen zur Pruefung; keine automatische Korrektur."""
    return [{"item": it, "student": student_pred(it["text"]), "teacher": r["label"], "contested": r["contested"]} for it, r in zip(items, teacher_results) if student_pred(it["text"]) != r["label"]]
