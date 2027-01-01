"""UNT-01 Adapter Nano.04 (keywords): Slot-Vertrag = deterministisch (nur rule_baseline). Es wird NICHT parametrisch trainiert; "Training" = Korpusstatistik (IDF) aus dem Trainingskorpus.
Neues kleines Evaluationsprogramm (kein vorhandenes gefunden). Daten SYNTHETISCH: Dokumente aus Fuellwoertern plus geplanten Schluesselwoertern; Holdout = andere Domaene (disjunkte Woerter). Baseline: reine Haeufigkeit. Autor-Holdout, nicht unabhaengig."""
import math, random, time
from collections import Counter
from .. import datasets, evaluation
from ..contracts import sha
FILL = "the of and to in is it that for on with as are was at by this from or an be have has more very also can will one all".split()
DOM_TR = {"tech": "kernel router packet compiler cache thread socket bytes latency firmware".split(), "food": "recipe butter garlic simmer dough pepper broth saute whisk marinade".split()}
DOM_HO = {"law": "statute plaintiff verdict tribunal appeal damages clause liability counsel testimony".split(), "bio": "enzyme protein genome membrane receptor mitosis plasmid antibody ribosome lipid".split()}
def gen(seed, dom, n):
    r = random.Random(seed); out = []
    for _ in range(n):
        d = r.choice(list(dom)); kws = r.sample(dom[d], 3); toks = []
        for _ in range(r.randint(40, 70)):
            toks.append(r.choice(FILL) if r.random() < .8 else r.choice(dom[d]))
        for k in kws: toks += [k] * r.randint(3, 6)
        r.shuffle(toks); out.append({"text": " ".join(toks), "gold": sorted(kws)})
    return out
def idf(rows):
    n = len(rows); df = Counter(w for x in rows for w in set(x["text"].split())); return {w: round(math.log((1 + n) / (1 + c)) + 1, 6) for w, c in df.items()}
def top(text, k=3, I=None):
    c = Counter(text.split()); return sorted(sorted(c, key=lambda w: (-(c[w] * (I.get(w, 3.0) if I else 1.0)), w))[:k])
def f1(rows, I=None):
    s = 0
    for x in rows: p = set(top(x["text"], 3, I)); g = set(x["gold"]); s += 2 * len(p & g) / (len(p) + len(g))
    return s / len(rows)
def gates(job):
    return evaluation.freeze([{"id": "holdout_f1_new_domain", "class": "holdout_generalization", "kind": "min", "metric": "f1.holdout_new_domain", "threshold": 0.80}, {"id": "independent_holdout", "class": "holdout_generalization", "kind": "min", "metric": "independent_holdout", "threshold": 1},
        {"id": "beats_frequency_baseline", "class": "baseline", "kind": "beats_baseline", "metric": "f1.holdout_new_domain", "baseline_metric": "f1.freq", "margin": 0.05},
        {"id": "calibration_ece", "class": "calibration", "kind": "max", "metric": "ece", "threshold": 0.10}, {"id": "robust_min_domain", "class": "robustness", "kind": "min", "metric": "f1.min_domain", "threshold": 0.70},
        {"id": "no_regression_val", "class": "regression", "kind": "no_regression", "metric": "f1.val", "tolerance": 0.0, "allow_no_predecessor": True},
        {"id": "train_cpu_s", "class": "resources", "kind": "max", "metric": "train_cpu_s", "threshold": 60}, {"id": "pii_findings", "class": "privacy", "kind": "max", "metric": "pii_findings", "threshold": 0},
        {"id": "repro_same_model_sha", "class": "reproducibility", "kind": "min", "metric": "repro_match", "threshold": 1}])
def _dedup(rows):
    s, o = set(), []
    for x in rows:
        h = datasets.rec_hash(x)
        if h not in s: s.add(h); o.append(x)
    return o
def prepare(job):
    tr = _dedup(gen(3, DOM_TR, 300)); th = {datasets.rec_hash(x) for x in tr}; va = [x for x in _dedup(gen(4, DOM_TR, 100)) if datasets.rec_hash(x) not in th]; splits = {"train": tr, "val": va}
    return splits, datasets.passport("nano04-synthetic-kw", "v0", splits, "SYNTHETIC", {"generator": "unt/adapters/nano04_kw.py", "sha256": sha(open(__file__, "rb").read()), "note": "geplante Schluesselwoerter; keine Realtexte"}, True, languages=("en",))
def baseline(job, splits): return {"f1.freq": round(f1(gen(8, DOM_HO, 200)), 4)}
def train(job, splits, ckpt): I = idf(splits["train"]); ckpt("idf", {"idf_sha256": sha(I)}); return {"idf": I}
def evaluate(job, M, splits):
    t = time.process_time(); again = {"idf": idf(splits["train"])}; tcpu = time.process_time() - t; I = M["idf"]; ho = gen(8, DOM_HO, 200); m = {"repro_match": 1 if sha(again) == sha(M) else 0, "train_cpu_s": round(tcpu, 3), "independent_holdout": 0}
    m["f1.holdout_new_domain"] = round(f1(ho, I), 4); m["f1.freq"] = round(f1(ho), 4); m["f1.val"] = round(f1(splits["val"], I), 4)
    m["f1.min_domain"] = round(min(f1([x for x in gen(8, {d: DOM_HO[d]}, 100)], I) for d in DOM_HO), 4); m["pii_findings"] = sum(1 for v in splits.values() for x in v for t in datasets.rec_strings(x) for _, rx in datasets.PII if rx.search(t)); return m
