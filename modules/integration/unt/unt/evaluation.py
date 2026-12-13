"""UNT-01G Independent Evaluation Gates. Gates werden VOR dem Training eingefroren (Digest); Auswertung verweigert veraenderte Gates.
Fail closed: ein verlangtes, nicht gemessenes Kriterium gilt als NICHT bestanden."""
from .contracts import sha
KINDS = ("min", "max", "beats_baseline", "no_regression")
def freeze(gates):
    """gates: Liste von {id, kind, metric, threshold|margin, baseline_metric?, required}. Rueckgabe: (gates, digest)."""
    for g in gates:
        assert g["kind"] in KINDS and "id" in g and "metric" in g, g
    return gates, sha(gates)
REQUIRED_CLASSES = ("baseline", "holdout_generalization", "calibration", "robustness", "regression", "resources", "privacy", "reproducibility")
def evaluate(gates, digest, metrics, baseline=None, previous=None):
    """metrics: {name: value}. baseline/previous: {name: value}. Rueckgabe: Verdict + Gate-Ergebnisse."""
    if sha(gates) != digest: raise ValueError("gates_changed_after_freeze")
    res = []
    for g in gates:
        m = metrics.get(g["metric"]); ok = False; why = ""
        if m is None: why = "NOT_MEASURED"
        elif g["kind"] == "min": ok = m >= g["threshold"]; why = f"{m:.4g} >= {g['threshold']}"
        elif g["kind"] == "max": ok = m <= g["threshold"]; why = f"{m:.4g} <= {g['threshold']}"
        elif g["kind"] == "beats_baseline":
            b = (baseline or {}).get(g.get("baseline_metric", g["metric"]))
            if b is None: why = "BASELINE_NOT_MEASURED"
            else: ok = m >= b + g.get("margin", 0.0); why = f"{m:.4g} >= baseline {b:.4g} + {g.get('margin', 0.0)}"
        elif g["kind"] == "no_regression":
            p = (previous or {}).get(g["metric"])
            if p is None: why = "NO_PREDECESSOR" ; ok = g.get("allow_no_predecessor", False)
            else: ok = m >= p - g.get("tolerance", 0.0); why = f"{m:.4g} >= predecessor {p:.4g} - {g.get('tolerance', 0.0)}"
        res.append({"id": g["id"], "class": g.get("class", ""), "ok": bool(ok), "required": g.get("required", True), "detail": why})
    failed = [r["id"] for r in res if r["required"] and not r["ok"]]
    classes = {g.get("class") for g in gates if g.get("required", True)}      # optionale Gates decken keine Klasse ab (Codex P2-H3)
    missing_classes = [c for c in REQUIRED_CLASSES if c not in classes]
    verdict = "QUALIFIED_CANDIDATE" if not failed and not missing_classes else "NOT_QUALIFIED"
    return {"verdict": verdict, "failed": failed, "missing_gate_classes": missing_classes, "gates": res, "gates_digest": digest}
