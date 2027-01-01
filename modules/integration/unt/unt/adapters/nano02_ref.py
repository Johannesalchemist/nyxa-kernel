"""Referenzadapter Nano.02 (sentiment, relationaler Arm R aus nano02_v6), Gate-Set v2 (Phase 2): Kalibrierung (Brier, Log-Loss, ECE), selektive Vorhersage/Abstention,
v6-G4-Marge ueber beste Baseline, FRISCHE Holdouts (Generator-Seeds 41, nicht aus Phase 1/v6 bekannt; vom Autor erzeugt, daher NICHT unabhaengig im Sinne von Codex).
Kalibrierung wird nur auf dem Kalibrier-Split (Seed 31, Familien F0–F2 + val) gelernt; F3*/F4/F6 sind fuer die Kalibrierung ungesehene Verschiebungen.
Wiederverwendet nano02_v6/nano02_v6_gen/nano02_v3 unveraendert. Adapter-Vertrag: prepare/gates/baseline/train/evaluate."""
import math, os, sys, time
import numpy as np
from .. import datasets, evaluation
from ..contracts import sha
A = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "app-factory", "nano02")); sys.path.insert(0, A)
import nano02_v6 as v6, nano02_v6_gen as g, nano02_v3 as v3
REQ = ["F1_concession_reordered", "F2_stacked_negation_interjection", "F3a_context_unseen_nouns", "F3b_context_unseen_adjectives_synonym", "F3c_context_both_unseen"]
CTX = REQ[2:]; INFO = ["F0_control_new_nouns", "F4_unseen_contrast_cue_floor", "F6_unseen_lexicon_floor"]; OOD = ["F4_unseen_contrast_cue_floor", "F6_unseen_lexicon_floor"]
CAL_SEED, HOLD_SEED = 31, 41; CAL_FAMS = ["val", "F0_control_new_nouns", "F1_concession_reordered", "F2_stacked_negation_interjection"]
def gate_spec():
    G = [{"id": f"holdout_{f[:3]}_wilson_lo", "class": "holdout_generalization", "kind": "min", "metric": f"wlo.{f}", "threshold": 0.70} for f in REQ]
    G += [{"id": f"beats_best_baseline_{f[:3]}_margin0.10", "class": "baseline", "kind": "beats_baseline", "metric": f"acc.{f}", "baseline_metric": f"bb.{f}", "margin": 0.10} for f in CTX]   # vorregistriertes v6-G4
    G += [{"id": f"no_worse_than_baseline_{f[:3]}", "class": "baseline", "kind": "beats_baseline", "metric": f"acc.{f}", "baseline_metric": f"bb.{f}", "margin": 0.0} for f in REQ[:2]]
    G += [{"id": "calibration_ece", "class": "calibration", "kind": "max", "metric": "ece", "threshold": 0.10}, {"id": "calibration_brier", "class": "calibration", "kind": "max", "metric": "brier", "threshold": 0.10},
          {"id": "calibration_logloss", "class": "calibration", "kind": "max", "metric": "logloss", "threshold": 0.40}, {"id": "selective_acc_at_target", "class": "calibration", "kind": "min", "metric": "sel_acc_holdout", "threshold": 0.95},
          {"id": "abstain_on_ood", "class": "robustness", "kind": "min", "metric": "ood_abstain_rate", "threshold": 0.50},
          {"id": "robust_min_family", "class": "robustness", "kind": "min", "metric": "robust_min_family_acc", "threshold": 0.90},
          {"id": "no_regression_val", "class": "regression", "kind": "no_regression", "metric": "val_acc", "tolerance": 0.0, "allow_no_predecessor": True},
          {"id": "train_cpu_s", "class": "resources", "kind": "max", "metric": "train_cpu_s", "threshold": 600}, {"id": "pii_findings", "class": "privacy", "kind": "max", "metric": "pii_findings", "threshold": 0},
          {"id": "repro_same_model_sha", "class": "reproducibility", "kind": "min", "metric": "repro_match", "threshold": 1}]
    G += [{"id": f"info_{f[:3]}", "class": "holdout_generalization", "kind": "min", "metric": f"acc.{f}", "threshold": 0.0, "required": False} for f in INFO]
    return G
def gates(job): return evaluation.freeze(gate_spec())
_c = {}
def _gen(seed):
    if seed not in _c: _c[seed] = g.generate(seed)
    return _c[seed]
def _exclude(rows, train_hash):
    return [r for r in rows if datasets.rec_hash(r) not in train_hash]
def prepare(job):
    tr = _gen(job.seeds[0]); cal = _gen(CAL_SEED); ho = _gen(HOLD_SEED); th = {datasets.rec_hash(r) for r in tr["train"]}
    splits = {"train": tr["train"], "val": _exclude(tr["val"], th), "calib": _exclude([r for f in CAL_FAMS for r in cal[f]], th)}
    for f in REQ + INFO: splits["hold." + f] = _exclude(ho[f], th)
    removed = {k: (len(tr["val"]) if k == "val" else None) for k in ()}
    seen = set()
    for k in list(splits):                       # innerhalb/zwischen Nicht-Train-Splits exakte Duplikate entfernen (Reihenfolge: val, calib, hold.*), Zahl wird protokolliert
        if k == "train": continue
        keep = []
        for r in splits[k]:
            h = datasets.rec_hash(r)
            if h in seen: continue
            seen.add(h); keep.append(r)
        splits[k] = keep
    pp = datasets.passport("nano02-synthetic-generator", f"v6-train{job.seeds[0]}-cal{CAL_SEED}-hold{HOLD_SEED}", splits, "SYNTHETIC", {"generator": "app-factory/nano02/nano02_v6_gen.py", "sha256": sha(open(g.__file__, "rb").read()), "seeds": [job.seeds[0], CAL_SEED, HOLD_SEED]},
                           True, languages=("en", "de"), sealed=tuple(k for k in splits if k.startswith("hold.")))
    return splits, pp
def _acc(arm, rows):
    a = v6.acc(arm, rows); return a["acc"], a["ci95"][0]
def _baselines(splits):
    I, y = v3.tomat(splits["train"], v3.feats_char); W1 = v3.train_lr(I, y, 20, 0.3, seed=1); n1 = lambda t: v3.LABELS[int(np.argmax(W1[sorted(v3.feats_char(t))].sum(0)))]
    return {"D1": v3.rule_D, "D2": v6.d2, "D3": v6.d3, "N1": n1}, W1
def baseline(job, splits):
    arms, _ = _baselines(splits); m = {}
    for f in REQ + INFO:
        rows = splits["hold." + f]; accs = {n: v6.acc(a, rows)["acc"] for n, a in arms.items()}; m[f"bb.{f}"] = max(accs.values()); m[f"bb_arm.{f}"] = max(accs, key=accs.get)
        m[f"acc.{f}"] = accs["D3"]; m[f"wlo.{f}"] = v6.acc(arms["D3"], rows)["ci95"][0]
    m["val_acc"] = v6.acc(arms["D3"], splits["val"])["acc"]; return m
# ---- Kalibrierung: logistische Regression ueber [bias, n_polaritaet, R-N1-Einigung, N1-Marge, Operatorhinweis, unbekannter-Wortanteil] -> P(R korrekt) ----
def _conf_feats(r, W1, text):
    ts = v6.tok(text); lab, n = r.eval(ts); sc = W1[sorted(v3.feats_char(text))].sum(0); e = np.exp(sc - sc.max()); p = e / e.sum(); n1 = v3.LABELS[int(np.argmax(sc))]; top2 = np.sort(p)[-2:]
    lex = {k[0] for k in r.lex}; s = v6.last_sentence(ts); words = [w for w in s if w not in v6.PUNCT]; unk = sum(1 for w in words if w not in lex and w not in r.ops and w not in v6.KBN) / max(1, len(words))
    return lab, np.array([1.0, min(n, 3) / 3.0, 1.0 if n1 == lab else 0.0, float(top2[1] - top2[0]), 1.0 if any(w in r.ops for w in s) else 0.0, unk])
def _fit_platt(X, y, l2=1e-2, steps=3000, lr=0.5):
    w = np.zeros(X.shape[1])
    for _ in range(steps): p = 1 / (1 + np.exp(-X @ w)); w -= lr * (X.T @ (p - y) / len(y) + l2 * w)
    return w
def _metrics_cal(p, y, bins=10):
    p = np.clip(p, 1e-6, 1 - 1e-6); brier = float(np.mean((p - y) ** 2)); ll = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))); e = 0.0
    for b in range(bins):
        m = (p >= b / bins) & (p < (b + 1) / bins if b < bins - 1 else p <= 1)
        if m.any(): e += m.mean() * abs(p[m].mean() - y[m].mean())
    return brier, ll, float(e)
def _score(r, W1, w, rows):
    P, Y, L = [], [], []
    for x in rows:
        lab, f = _conf_feats(r, W1, x["text"]); P.append(1 / (1 + math.exp(-float(f @ w)))); Y.append(1.0 if lab == x["label"] else 0.0); L.append(lab)
    return np.array(P), np.array(Y), L
def train(job, splits, ckpt):
    r = v6.R().fit(splits["train"]); ckpt("R_fit_done", {"params_sha256": sha(r.params())}); _, W1 = _baselines(splits)
    X = np.array([_conf_feats(r, W1, x["text"])[1] for x in splits["calib"]]); y = np.array([1.0 if r.predict(x["text"]) == x["label"] else 0.0 for x in splits["calib"]]); w = _fit_platt(X, y)
    p = 1 / (1 + np.exp(-X @ w)); thr = 1.0; best_cov = -1   # Abstention-Schwelle: groesste Abdeckung mit selektiver Genauigkeit >= 0.95 AUF DEN KALIBRIERDATEN
    for t in sorted(set(np.round(p, 3))):
        m = p >= t
        if m.sum() >= 30 and y[m].mean() >= 0.95 and m.mean() > best_cov: thr, best_cov = float(t), float(m.mean())
    ckpt("calibrated", {"w": [round(float(v), 6) for v in w], "thr": thr})
    mp = r.params(); mp["seed"] = job.seeds[0]; mp["calibrator"] = {"w": [round(float(v), 6) for v in w], "abstain_threshold": thr, "calib_n": len(splits["calib"]), "calib_cov": best_cov}; return mp
def evaluate(job, model, splits):
    t = time.process_time(); r = v6.R().fit(splits["train"]); tcpu = time.process_time() - t; p = r.params(); _, W1 = _baselines(splits)
    cal = model["calibrator"]; w = np.array(cal["w"]); thr = cal["abstain_threshold"]; m = {}
    base = {k: v for k, v in model.items() if k != "calibrator"}; pp = dict(p); pp["seed"] = model["seed"]; m["repro_match"] = 1 if sha(pp) == sha(base) else 0
    for f in REQ + INFO: m[f"acc.{f}"], m[f"wlo.{f}"] = _acc(r.predict, splits["hold." + f])
    m["val_acc"] = _acc(r.predict, splits["val"])[0]; m["robust_min_family_acc"] = min(m[f"acc.{f}"] for f in REQ); m["train_cpu_s"] = round(tcpu, 2)
    P, Y = [], []; allhold = [x for f in REQ + INFO for x in splits["hold." + f]]
    Pp, Yy, _ = _score(r, W1, w, allhold); m["brier"], m["logloss"], m["ece"] = [round(v, 4) for v in _metrics_cal(Pp, Yy)]; keep = Pp >= thr
    m["coverage_holdout"] = round(float(keep.mean()), 4); m["sel_acc_holdout"] = round(float(Yy[keep].mean()), 4) if keep.any() else 0.0
    ood = [x for f in OOD for x in splits["hold." + f]]; Po, Yo, _ = _score(r, W1, w, ood); m["ood_abstain_rate"] = round(float((Po < thr).mean()), 4); m["ood_acc_if_answered"] = round(float(Yo[Po >= thr].mean()), 4) if (Po >= thr).any() else None
    m["brier_trivial_baseline"] = round(float(np.mean((Yy.mean() - Yy) ** 2)), 4)
    m["pii_findings"] = sum(1 for k, v in splits.items() for x in v for t in datasets.rec_strings(x) for _, rx in datasets.PII if rx.search(t))
    return m
