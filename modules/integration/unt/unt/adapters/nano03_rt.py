"""UNT-01 Adapter Nano.03 (Realtext, LR-Sum eng): bindet das BESTEHENDE Programm app-factory/nano-dev/realtext03 (rt03.py: Features, Orakel, LR, Baselines Lead/TextRank) ein; keine Parallelimplementierung.
Der fruehere Entscheid NOT_QUALIFIED bleibt erhalten: der Testsplit ist verbraucht, ein frischer unabhaengiger Holdout existiert nicht (fresh_holdout_available = 0 -> Gate faellt).
Verwendet werden ausschliesslich train_sample und VALIDATION (kein Test). Die Abhaengigkeit von Lingua Semantica (LS) wird explizit gemessen (Parse-Abdeckung, sem-minus-posonly).
Entwicklungsnachweis in verkleinertem Umfang (N_TRAIN/N_VAL), nicht Ersatz fuer den vollstaendigen Lauf (run.py)."""
import hashlib, json, os, sys, time
import numpy as np
from .. import datasets, evaluation
from ..contracts import sha
RT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "app-factory", "nano-dev", "realtext03")); sys.path.insert(0, RT)
import rt03
from rt03 import n03, S
N_TRAIN, N_VAL, L2, SEED = 500, 300, 1e-2, 31
KEEP = ("id", "text", "summary")                                      # Datenminimierung (Owner 13.12.): nur diese Felder erreichen Scan, Passport und Training
def variant(): return os.environ.get("UNT_NANO03_VARIANT", "minimized")      # "minimized" (Standard) | "current" (nur Vergleichslauf: url/title verbleiben im Scan)
ARMS = {"PosOnly": "posonly", "Base": "base", "Sem": "sem"}
def gate_spec():
    G = [{"id": "sem_beats_posonly_ci_lo", "class": "baseline", "kind": "min", "metric": "sem_minus_pos_ci_lo", "threshold": 0.0},      # Forschungsfrage: semantischer Mehrwert ueber Positions-/Laengenmerkmale
         {"id": "base_beats_lead2", "class": "baseline", "kind": "beats_baseline", "metric": "r1.Base", "baseline_metric": "r1.Lead2", "margin": 0.0},
         {"id": "sem_beats_best_baseline", "class": "baseline", "kind": "beats_baseline", "metric": "r1.Sem", "baseline_metric": "r1.best_baseline", "margin": 0.0},
         {"id": "fresh_independent_holdout", "class": "holdout_generalization", "kind": "min", "metric": "fresh_holdout_available", "threshold": 1},   # Testsplit verbraucht -> bleibt 0
         {"id": "calibration_ece", "class": "calibration", "kind": "max", "metric": "ece", "threshold": 0.10},                                       # nicht anwendbar/nicht gemessen -> fail closed
         {"id": "ls_parse_coverage_min", "class": "robustness", "kind": "min", "metric": "ls_parse_coverage", "threshold": 0.05},
         {"id": "no_regression_val_r1", "class": "regression", "kind": "no_regression", "metric": "r1.Sem", "tolerance": 0.0, "allow_no_predecessor": True},
         {"id": "train_cpu_s", "class": "resources", "kind": "max", "metric": "train_cpu_s", "threshold": 600}, {"id": "pii_findings", "class": "privacy", "kind": "max", "metric": "pii_findings", "threshold": 0},
         {"id": "repro_same_model_sha", "class": "reproducibility", "kind": "min", "metric": "repro_match", "threshold": 1}]
    return G
def gates(job): return evaluation.freeze(gate_spec())
def _sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()
def _load(split, ids):
    import pyarrow.parquet as pq
    p = f"{rt03.DATA}/{split}.parquet"
    if _sha_file(p) != rt03.SHA[split]: raise ValueError(f"data_sha_mismatch:{split}")
    want = set(ids); out = {}
    for b in pq.ParquetFile(p).iter_batches(batch_size=64):       # speicherschonend: nie die ganze Datei als Python-Objekte
        for r in b.to_pylist():
            if r["id"] in want: out[r["id"]] = r
    return [out[i] for i in ids if i in out]
def _docs(rows):
    d = []
    for r in rows:
        ss = n03.sents(r["text"])
        if len(ss) < 3: continue
        d.append({"id": r["id"], "ss": ss, "ref": r["summary"], "oracle": rt03.oracle(ss, r["summary"]), "b": rt03.base_feats(ss, True), "sem": rt03.semrel_feats(ss)})
    return d
def prepare(job):
    sp = json.load(open(os.path.join(RT, "splits_20261211.json")))
    tr = _load("train", sp["train_sample"][:N_TRAIN]); va = _load("validation", sp["validation"][:N_VAL]); excl = {}
    minimized = variant() == "minimized"; disc = {}            # statistische Erfassung von Treffern in VERWORFENEN Metadaten (kein Ausschluss, kein Training)
    def clean(rows, k):                                    # PII-aehnliche Treffer (z. B. Telefon-/Kontonummernmuster in Nachrichtentext) werden VOR der Pruefung ausgeschlossen und gezaehlt; der Scan selbst bleibt aktiv
        if minimized:
            for r in rows:
                for f in sorted(set(r) - set(KEEP)):
                    if datasets.pii_hits({f: r[f]}): disc[f] = disc.get(f, 0) + 1
            rows = [{f: r[f] for f in KEEP} for r in rows]      # URL/Titel/weitere Metadaten werden VOR jeder Verarbeitung entfernt
        keep = [r for r in rows if not datasets.pii_hits(r, ("id",), () if minimized else ("url",))]; excl[k] = len(rows) - len(keep); return keep
    tr, va = clean(tr, "train"), clean(va, "val"); prepare.excluded_pii = excl; prepare.discarded_meta_hits = disc
    splits = {"train": [{"id": r["id"], "text": r["text"], "summary": r["summary"]} for r in tr], "val": [{"id": r["id"], "text": r["text"], "summary": r["summary"]} for r in va]}      # Volltext + Referenz im Passport gebunden (Re-Review H4)
    pp = datasets.passport("lrsum-eng-subset", f"train{N_TRAIN}-val{N_VAL}-test-consumed", splits, "CLEARED",
                           {"source": "bltlab/lr-sum eng", "licence": "CC BY 4.0 laut Datensatzkarte (Attribution: Palen-Michel & Lignos 2023)", "file_sha256": {k: rt03.SHA[k] for k in ("train", "validation")}, "test_split": "VERBRAUCHT, hier nicht verwendet", "pii_pattern_excluded_records": excl, "variant": variant(), "kept_fields": list(KEEP) if minimized else "alle", "dropped_metadata_pii_hit_records": disc if minimized else "n/a", "record_provenance": "Quelldatei-SHA256 (file_sha256) + Datensatzkennung (id)"},
                           False, languages=("en",), sealed=(), id_fields=("id",), locator_fields=() if minimized else ("url",))
    job_rows = {"train": tr, "val": va}; prepare.rows = job_rows; return splits, pp
def _XY(docs, kind):
    F = lambda d: d["b"][:, [0, 4, 5]] if kind == "posonly" else (d["b"] if kind == "base" else np.hstack([d["b"], d["sem"]]))
    X = np.vstack([F(d) for d in docs]); y = np.concatenate([np.isin(np.arange(len(d["ss"])), d["oracle"]).astype(float) for d in docs]); return X, y, F
def _fit(tr, kind):
    X, y, _ = _XY(tr, kind); m = rt03.LR(X.shape[1], SEED); m.fit(X, y, L2, SEED, epochs=12); return {"mu": m.mu.tolist(), "sd": m.sd.tolist(), "w": m.w.tolist()}
def _select(model, d, kind):
    _, _, F = _XY([d], kind); mu, sd, w = map(np.array, (model["mu"], model["sd"], model["w"])); return rt03.select_top(((F(d) - mu) / sd) @ w)
_cache = {}
def _prepared():
    rows = prepare.rows
    if "docs" not in _cache: _cache["docs"] = {k: _docs(v) for k, v in rows.items()}
    return _cache["docs"]
def baseline(job, splits):
    D = _prepared(); va = D["val"]; m = {}
    m["r1.Lead2"] = float(np.mean([rt03.rf1(" ".join(d["ss"][i] for i in S.lead(d["ss"], 2)), d["ref"]) for d in va]))
    m["r1.TextRank"] = float(np.mean([rt03.rf1(" ".join(d["ss"][i] for i in S.textrank(d["ss"], 2)), d["ref"]) for d in va]))
    pos = _fit(D["train"], "posonly"); m["r1.PosOnly"] = float(np.mean([rt03.rf1(" ".join(d["ss"][i] for i in _select(pos, d, "posonly")), d["ref"]) for d in va]))
    m["r1.best_baseline"] = max(m["r1.Lead2"], m["r1.TextRank"], m["r1.PosOnly"]); return m
def train(job, splits, ckpt):
    D = _prepared(); model = {}
    for arm, kind in ARMS.items(): model[arm] = _fit(D["train"], kind); ckpt(f"fit_{arm}", {"w_sha256": sha(model[arm]["w"])})
    model["seed"] = SEED; return model
def _r1(model, docs, arm):
    kind = ARMS[arm]; return np.array([rt03.rf1(" ".join(d["ss"][i] for i in _select(model[arm], d, kind)), d["ref"]) for d in docs])
def _ci(x, B=1000, seed=2):
    rng = np.random.default_rng(seed); m = x[rng.integers(0, len(x), (B, len(x)))].mean(1); return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))
def evaluate(job, model, splits):
    D = _prepared(); va = D["val"]; t = time.process_time(); again = {a: _fit(D["train"], k) for a, k in ARMS.items()}; tcpu = time.process_time() - t; again["seed"] = SEED
    m = {"repro_match": 1 if sha(again) == sha(model) else 0, "train_cpu_s": round(tcpu, 2)}
    r = {a: _r1(model, va, a) for a in ARMS}
    for a in ARMS: m[f"r1.{a}"] = float(r[a].mean())
    lo, hi = _ci(r["Sem"] - r["PosOnly"]); m["sem_minus_pos"] = float((r["Sem"] - r["PosOnly"]).mean()); m["sem_minus_pos_ci_lo"] = lo; m["sem_minus_pos_ci_hi"] = hi
    ls = np.concatenate([d["sem"][:, 0] for d in va]); m["ls_parse_coverage"] = float(ls.mean()); m["pii_excluded_records"] = sum(prepare.excluded_pii.values()); m["dropped_meta_pii_hit_records"] = sum(prepare.discarded_meta_hits.values()); m["n_val_docs"] = len(va); m["n_train_docs"] = len(D["train"])
    m["fresh_holdout_available"] = 0; m["pii_findings"] = sum(1 for k, v in splits.items() for x in v if datasets.pii_hits(x, ("id",), () if variant() == "minimized" else ("url",)))
    return m
