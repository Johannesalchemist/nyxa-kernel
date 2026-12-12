"""Referenzadapter Nano.02 (sentiment, relationaler Arm R aus nano02_v6). Wiederverwendet nano02_v6/nano02_v6_gen unveraendert; Baseline = Regelarm D3 (staerkste Regelbaseline).
Adapter-Vertrag: prepare(job)->(splits, dataset_passport); gates(job)->(gates,digest); baseline(job,splits)->metrics; train(job,splits,ckpt)->model(dict); evaluate(job,model,splits)->metrics."""
import os, sys, time, resource
from .. import datasets, evaluation
from ..contracts import sha
A = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "app-factory", "nano02")); sys.path.insert(0, A)
import nano02_v6 as v6, nano02_v6_gen as g
REQ = ["F1_concession_reordered", "F2_stacked_negation_interjection", "F3a_context_unseen_nouns", "F3b_context_unseen_adjectives_synonym", "F3c_context_both_unseen"]
INFO = ["F0_control_new_nouns", "F4_unseen_contrast_cue_floor", "F6_unseen_lexicon_floor"]
def gate_spec():
    G = [{"id": f"holdout_{f[:3]}_wilson_lo", "class": "holdout_generalization", "kind": "min", "metric": f"wlo.{f}", "threshold": 0.70, "required": True} for f in REQ]
    G += [{"id": f"beats_rules_{f[:3]}", "class": "baseline", "kind": "beats_baseline", "metric": f"acc.{f}", "margin": 0.0, "required": True} for f in REQ]
    G += [{"id": "calibration_ece", "class": "calibration", "kind": "max", "metric": "ece", "threshold": 0.10, "required": True},
          {"id": "robust_min_family", "class": "robustness", "kind": "min", "metric": "robust_min_family_acc", "threshold": 0.90, "required": True},
          {"id": "no_regression_val", "class": "regression", "kind": "no_regression", "metric": "val_acc", "tolerance": 0.0, "allow_no_predecessor": True, "required": True},
          {"id": "train_cpu_s", "class": "resources", "kind": "max", "metric": "train_cpu_s", "threshold": 600, "required": True},
          {"id": "pii_findings", "class": "privacy", "kind": "max", "metric": "pii_findings", "threshold": 0, "required": True},
          {"id": "repro_same_model_sha", "class": "reproducibility", "kind": "min", "metric": "repro_match", "threshold": 1, "required": True}]
    G += [{"id": f"info_{f[:3]}", "class": "holdout_generalization", "kind": "min", "metric": f"acc.{f}", "threshold": 0.0, "required": False} for f in INFO]
    return G
def gates(job): return evaluation.freeze(gate_spec())
_cache = {}
def _data(seed):
    if seed not in _cache: _cache[seed] = g.generate(seed)
    return _cache[seed]
def prepare(job):
    d = _data(job.seeds[0]); pp = datasets.passport("nano02-synthetic-generator", f"v6-seed{job.seeds[0]}", d, "SYNTHETIC", {"generator": "app-factory/nano02/nano02_v6_gen.py", "sha256": sha(open(g.__file__, "rb").read())}, True, languages=("en", "de"), sealed=tuple(INFO + REQ))
    return d, pp
def _metrics(arm, d, prefix=""):
    m = {}
    for f in REQ + INFO + ["val"]:
        a = v6.acc(arm, d[f]); key = "val_acc" if f == "val" else f"acc.{f}"; m[key] = a["acc"]; m[f"wlo.{f}"] = a["ci95"][0]
    return m
def baseline(job, splits): return _metrics(v6.d3, splits)
def train(job, splits, ckpt):
    seed = job.seeds[0]; r = v6.R().fit(splits["train"]); ckpt("fit_done", {"params_sha256": sha(r.params())}); p = r.params(); p["seed"] = seed; return p
def _model_obj(params, splits):
    r = v6.R().fit(splits["train"]); return r   # R ist deterministisch aus den Trainingsdaten rekonstruierbar; Parameter-Hash dient der Identitaetspruefung
def evaluate(job, model, splits):
    t = time.process_time(); r = v6.R().fit(splits["train"]); tcpu = time.process_time() - t; p = r.params(); p["seed"] = model["seed"]
    m = _metrics(r.predict, splits); fam = [m[f"acc.{f}"] for f in REQ]; m["robust_min_family_acc"] = min(fam); m["train_cpu_s"] = round(tcpu, 2)
    m["repro_match"] = 1 if sha(p) == sha(model) else 0
    m["pii_findings"] = sum(1 for k, v in splits.items() for x in v for _, rx in datasets.PII if rx.search(x["text"]))
    return m   # 'ece' wird bewusst nicht gemessen (R liefert keine Konfidenzen) → Gate faellt geschlossen
