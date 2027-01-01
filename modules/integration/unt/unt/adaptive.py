"""UNT-01F Adaptive Training (nur SHADOW). Erkennt Schwaechen aus vorhandener Evidenz (Evidence Passports), bestimmt Lernbedarf, waehlt Verfahren aus dem Slot-Vertrag,
schaetzt Daten-/Ressourcenbedarf und Erfolgsaussicht MIT Unsicherheit, bricht unproduktive Schleifen ab und versioniert Lernstrategien.
Grenzen: Entscheidungen werden nur protokolliert (executed=False). Kein Training, keine Gewichtsaenderung, keine Promotion. Modus != SHADOW wird verweigert.
Schaetzungen sind Heuristiken mit ausgewiesener Basis, keine Messung. Hash-verkettetes Protokoll."""
import json, math, os, time
from .contracts import canon, sha, slot_contracts, PILOT_LIMITS
MODE = "SHADOW"
class AdaptiveError(Exception): pass
# ---- 1. Schwaechen aus Gate-Ergebnissen + Metriken (nur Evidenz, keine Annahmen)
NEED_BY_GATE_CLASS = {"calibration": "calibration", "robustness": "robustness_ood", "holdout_generalization": "generalization", "baseline": "baseline_margin", "regression": "regression", "resources": "resources", "privacy": "privacy", "reproducibility": "reproducibility"}
def diagnose(passport):
    """Liste von Schwaechen {gate, class, need, metric, observed, detail, evidence_ref}; nur fehlgeschlagene, erforderliche Gates. NOT_MEASURED wird als eigene Schwaeche gefuehrt (nicht als Leistung)."""
    ver = passport["verdict"]; m = passport.get("metrics", {}); base = passport.get("baseline", {}); out = []
    for g in ver["gates"]:
        if g["ok"] or not g.get("required", True): continue
        need = "measurement_missing" if g["detail"] in ("NOT_MEASURED", "BASELINE_NOT_MEASURED") else NEED_BY_GATE_CLASS.get(g["class"], "unknown")
        out.append({"gate": g["id"], "class": g["class"], "need": need, "detail": g["detail"], "evidence_ref": f"passport:{passport['job_id']}#{g['id']}"})
    # Strukturelle Befunde, die kein Training behebt
    for w in out:
        if w["gate"].startswith("fresh_independent_holdout") or w["need"] == "generalization" and "fresh" in w["gate"]: w["need"] = "independent_data_missing"
        if w["class"] == "baseline" and "margin" in w["gate"]:
            fam = w["gate"].split("_")[3] if w["gate"].count("_") > 3 else ""; acc = [v for k, v in m.items() if k.startswith("acc.") and fam and fam in k]
            bb = [v for k, v in m.items() if k.startswith("bb.") and fam and fam in k] or [v for k, v in base.items() if k.startswith("bb.") and fam and fam in k]
            if acc and bb and min(acc) >= 0.999 and min(bb) >= 0.999: w["need"] = "margin_unreachable_at_ceiling"
    for w in out:
        if w["gate"] == "ls_parse_coverage_min": w["need"] = "representation_gap"
        if w["gate"] in ("sem_beats_posonly_ci_lo", "sem_beats_best_baseline") and m.get("sem_minus_pos_ci_hi") is not None and m["sem_minus_pos_ci_hi"] < 0: w["need"] = "representation_gap"; w["detail"] += f" | semantische Merkmale signifikant schlechter (CI hi {m['sem_minus_pos_ci_hi']:.3f})"
    if "brier_trivial_baseline" in m and "brier" in m and m["brier"] > m["brier_trivial_baseline"]: out.append({"gate": "brier_vs_trivial", "class": "calibration", "need": "calibrator_worse_than_trivial", "detail": f"{m['brier']} > {m['brier_trivial_baseline']}", "evidence_ref": f"passport:{passport['job_id']}#metrics.brier"})
    return out
# ---- 2. Lernbedarf → Verfahren (nur aus dem Slot-Vertrag zulaessige Methoden); nicht trainierbare Bedarfe werden als Nicht-Training-Aktion ausgewiesen
NEED_ACTION = {
    "calibration": ("train", "statistical", "Kalibrator auf separaten Kalibrierdaten neu anpassen/regularisieren; Basis: ECE/Brier/LogLoss ueber Schwelle"),
    "calibrator_worse_than_trivial": ("train", "statistical", "Merkmalsraum des Kalibrators reduzieren (auf Praediktor-Margin begrenzen) und gegen triviale Wahrscheinlichkeit pruefen"),
    "robustness_ood": ("train", "statistical", "Abstention/Unbekannt-Erkennung mit OOD-Negativen aus getrennten Familien trainieren"),
    "generalization": ("train", "relational", "Mehr Familien-/Konstruktionsvielfalt im Training"),
    "regression": ("hold", None, "Regression gegen Vorgaenger untersuchen, nicht weiter trainieren"),
    "reproducibility": ("fix", None, "Determinismus herstellen (Seeds, Reihenfolge) bevor trainiert wird"),
    "resources": ("fix", None, "Ressourcen reduzieren (Merkmale/Daten) oder Limit-Ausnahme beantragen"),
    "privacy": ("fix", None, "PII-Quelle entfernen; kein Training"),
    "representation_gap": ("upstream", None, "Vorgelagerte semantische Schicht (LS/LS-ROLE-01) verbessern; weiteres Training der Nano-Schicht behebt die Repraesentationsluecke nicht notwendigerweise"),
    "independent_data_missing": ("acquire_data", None, "Unabhaengigen Holdout beschaffen/freigeben lassen; kein Training noetig oder moeglich"),
    "margin_unreachable_at_ceiling": ("redesign_gate", None, "Gate ist im Ceiling nicht erreichbar; neue Vorregistrierung (v7) statt Training"),
    "baseline_margin": ("train", "relational", "Staerkere Merkmale/Training gegen beste Baseline"),
    "measurement_missing": ("measure", None, "Fehlende Messung implementieren; bis dahin gilt nicht bestanden"),
    "unknown": ("hold", None, "Unbekannte Gate-Klasse"),
}
def plan(slot, weaknesses):
    allowed = set(slot_contracts()[slot]["methods"]); items = []
    for w in weaknesses:
        kind, method, why = NEED_ACTION.get(w["need"], NEED_ACTION["unknown"])
        if kind == "train" and method not in allowed: kind, method, why = "hold", None, f"Methode {method} fuer {slot} nicht im Vertrag ({sorted(allowed)}): {why}"
        items.append({"gate": w["gate"], "need": w["need"], "action": kind, "method": method, "rationale": why, "evidence_ref": w["evidence_ref"]})
    return items
# ---- 3. Bedarfs- und Erfolgsschaetzung mit Unsicherheit (Heuristik; Basis wird ausgewiesen)
def beta_posterior(successes, failures):
    if successes + failures == 0: return {"mean": None, "lo": 0.0, "hi": 1.0, "n": 0, "status": "UNDETERMINED", "basis": "keine Historie fuer diese Strategie; keine Erfolgsaussicht ableitbar"}
    a, b = 1 + successes, 1 + failures; mean = a / (a + b); sd = math.sqrt(a * b / ((a + b) ** 2 * (a + b + 1))); return {"mean": round(mean, 3), "lo": round(max(0, mean - 1.64 * sd), 3), "hi": round(min(1, mean + 1.64 * sd), 3), "n": successes + failures, "basis": "Beta(1,1)-Prior + bisherige Ergebnisse dieser Strategie"}
def estimate(passport, action, history=()):
    res = passport.get("resources", {}); wall = float(res.get("wall_s", 0)); rss = float(res.get("extra_peak_rss_mib", 0)); n = passport.get("metrics", {})
    runs = [h for h in history if h.get("strategy") == action["strategy"]]; post = beta_posterior(sum(1 for h in runs if h["improved"]), sum(1 for h in runs if not h["improved"]))
    ex = {"cpu_s": {"est": round(wall * 1.5, 1), "range": [round(wall, 1), round(wall * 3, 1)], "basis": "letzter Lauf x 1,0-3,0 (Heuristik)"}, "extra_rss_mib": {"est": round(rss * 1.3, 1), "range": [round(rss, 1), round(rss * 2, 1)], "basis": "letzter Peak x 1,0-2,0 (Heuristik)"},
          "within_pilot_limits": wall * 3 <= PILOT_LIMITS["max_seconds"] and rss * 2 <= PILOT_LIMITS["extra_mem_mib"], "cost_usd": 0.0}
    need_n = {"calibration": "Kalibrierdaten >= 300 getrennt von Training/Holdout", "robustness_ood": "OOD-Negative >= 100 aus >= 2 getrennten Familien", "generalization": "zusaetzliche Konstruktionsfamilien >= 3"}.get(action["need"], "nicht bestimmbar")
    return {"data_need": {"text": need_n, "basis": "Regel aus Gate-Konfiguration, keine Messung"}, "resources": ex, "success_probability": post, "uncertainty_note": "Ohne Historie ist die Erfolgsaussicht nahezu unbestimmt (Prior); keine Zusage."}
# ---- 4. Abbruch unproduktiver Schleifen
def should_abort(history, strategy, window=3, min_gain=0.0, max_attempts=6, spent_cpu_s=0.0, cpu_budget_s=1800.0):
    runs = [h for h in history if h.get("strategy") == strategy]
    if len(runs) >= max_attempts: return True, "max_attempts_reached"
    if spent_cpu_s > cpu_budget_s: return True, "cpu_budget_exhausted"
    last = runs[-window:]
    if len(last) == window and all(h.get("gates_passed_delta", 0) <= min_gain for h in last): return True, f"no_gate_gain_in_last_{window}_attempts"
    if len(last) >= 2 and all(h.get("regressed") for h in last[-2:]): return True, "repeated_regression"
    return False, "continue"
# ---- 5. Strategien (versioniert, unveraenderlich) und Protokoll
class StrategyBook:
    def __init__(self, root): self.root = root; os.makedirs(root, exist_ok=True); self.log = os.path.join(root, "adaptive.jsonl"); open(self.log, "a").close()
    def entries(self): return [json.loads(l) for l in open(self.log) if l.strip()]
    def _add(self, kind, data):
        es = self.entries(); e = {"seq": len(es) + 1, "prev": es[-1]["entry_sha256"] if es else "0" * 64, "kind": kind, "mode": MODE, "executed": False, "data": data}; e["entry_sha256"] = sha(e)
        open(self.log, "a").write(canon(e) + "\n"); return e
    def verify(self):
        prev = "0" * 64
        for i, e in enumerate(self.entries(), 1):
            if e["seq"] != i or e["prev"] != prev or sha({k: v for k, v in e.items() if k != "entry_sha256"}) != e["entry_sha256"] or e.get("executed") is not False or e.get("mode") != MODE: return False
            prev = e["entry_sha256"]
        return True
    def register_strategy(self, name, rule, params):
        v = 1 + sum(1 for e in self.entries() if e["kind"] == "strategy" and e["data"]["name"] == name); sid = f"{name}@{v}"
        if any(e["data"]["sha256"] == sha({"name": name, "rule": rule, "params": params}) for e in self.entries() if e["kind"] == "strategy"): raise AdaptiveError("strategy_unchanged_not_versioned")
        self._add("strategy", {"id": sid, "name": name, "version": v, "rule": rule, "params": params, "sha256": sha({"name": name, "rule": rule, "params": params})}); return sid
    def outcomes(self, strategy): return [e["data"] for e in self.entries() if e["kind"] == "outcome" and e["data"]["strategy"] == strategy]
    def record_outcome(self, strategy, before_failed, after_failed, regressed=False, cpu_s=0.0, evidence_ref=""):
        if not evidence_ref: raise AdaptiveError("outcome_needs_evidence_ref")
        self._add("outcome", {"strategy": strategy, "improved": len(after_failed) < len(before_failed) and not regressed, "gates_passed_delta": len(before_failed) - len(after_failed), "regressed": regressed, "cpu_s": cpu_s, "evidence_ref": evidence_ref})
    def evaluate_strategy(self, strategy):
        o = self.outcomes(strategy); n = len(o); k = sum(1 for x in o if x["improved"])
        return {"strategy": strategy, "n": n, "improved": k, "posterior": beta_posterior(k, n - k), "verdict": "INSUFFICIENT_EVIDENCE" if n < 5 else ("USEFUL" if k / n > 0.5 else "NOT_USEFUL")}
    def decide(self, passport, mode=MODE, strategy="rule-default@1", cpu_budget_s=1800.0):
        if mode != MODE: raise AdaptiveError("adaptive_mode_not_enabled (nur SHADOW; keine automatische Gewichtsaenderung)")
        slot = passport["slot"]; hist = self.outcomes(strategy); ab, why = should_abort(hist, strategy, cpu_budget_s=cpu_budget_s, spent_cpu_s=sum(h["cpu_s"] for h in hist))
        w = diagnose(passport); items = plan(slot, w); recs = []
        for it in items:
            rec = dict(it, strategy=strategy)
            if it["action"] == "train": rec["estimate"] = estimate(passport, rec, [dict(h, strategy=strategy) for h in hist])
            recs.append(rec)
        d = {"passport_job_id": passport["job_id"], "slot": slot, "strategy": strategy, "abort": ab, "abort_reason": why, "weaknesses": w, "recommendations": [] if ab else recs, "production_weight_change": False, "note": "SHADOW: Empfehlung, nicht ausgefuehrt"}
        self._add("decision", d); return d
