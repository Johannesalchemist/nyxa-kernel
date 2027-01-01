#!/usr/bin/env python3
"""Stufen dev/test. `python3 run.py dev|test`. Siehe PREREG-COURTPRESS04-20261212.md. Nur Statistik in Reports."""
import hashlib, json, os, pickle, random, sys, time
import numpy as np
import cp04 as C
H = os.path.dirname(os.path.abspath(__file__)); stage = sys.argv[1]
KINDS = ["posonly", "base", "sem"]; SEEDS = [41, 42, 43]; L2S = [1e-3, 1e-2, 1e-1]
P = pickle.load(open(f"{C.CACHE}/prep.pkl", "rb"))
def sha_json(o): return hashlib.sha256(json.dumps(o, sort_keys=True).encode()).hexdigest()
def doc_feats(o):
    F = C.feats(o["ss"]); L = C.ls_feats(o["ss"]); return F, L
def cached_feats(split):
    p = f"{C.CACHE}/feats_{split}.pkl"
    if os.path.exists(p): return pickle.load(open(p, "rb"))
    t = time.time(); X = [doc_feats(o) for o in P[split]]; pickle.dump(X, open(p, "wb")); print(split, "feats", round(time.time() - t, 1), "s", flush=True); return X
def labels(o): y = np.zeros(len(o["ss"])); y[o["oracle"]] = 1.0; return y
def stack(split, kind):
    X = cached_feats(split); A = [C.build(F, L, kind) for F, L in X]; return np.vstack(A), np.concatenate([labels(o) for o in P[split]])
def eval_arm(split, name, selector):
    rows = []
    for o in P[split]:
        sel = selector(o); m = C.doc_metrics(o["ss"], sel, o["ref"]); m["court"] = o["court"]; rows.append(m)
    return rows
def make_selectors(split, models):
    X = cached_feats(split); fi = {o["id"]: i for i, o in enumerate(P[split])}; rng = random.Random(1)
    sel = {"lead5": lambda o: list(range(min(C.K, len(o["ss"])))), "random5": lambda o: sorted(rng.sample(range(len(o["ss"])), min(C.K, len(o["ss"])))),
           "textrank5": lambda o: C.textrank(o["ss"]), "oracle": lambda o: o["oracle"]}
    for kind, w in models.items():
        lr = C.rt03.LR(len(w["w"]), 0); lr.w = np.array(w["w"]); lr.mu = np.array(w["mu"]); lr.sd = np.array(w["sd"])
        def f(o, kind=kind, lr=lr):
            F, L = X[fi[o["id"]]]; return C.select_top(lr.score(C.build(F, L, kind)))
        sel[kind] = f
    return sel
def summarize(split, models):
    sel = make_selectors(split, models); R = {}; arms = {}
    for name, f in sel.items(): arms[name] = eval_arm(split, name, f)
    metrics = ["r1", "r2", "rl", "content_recall", "redundancy", "pos_mean", "in_first_quarter", "neg_kept", "number_recall"]
    R["n_docs"] = len(P[split]); R["arms"] = {a: {m: C.boot([r[m] for r in rows]) for m in metrics} for a, rows in arms.items()}
    r1 = {a: [r["r1"] for r in rows] for a, rows in arms.items()}
    R["paired_r1"] = {}
    for a in models:
        for b in ("lead5", "textrank5", "posonly"):
            if a != b: R["paired_r1"][f"{a}-{b}"] = C.paired(r1[a], r1[b])
    R["paired_r1"]["sem-base"] = C.paired(r1["sem"], r1["base"])
    courts = sorted(set(o["court"] for o in P[split])); R["per_court"] = {}
    for c in courts:
        idx = [i for i, o in enumerate(P[split]) if o["court"] == c]
        R["per_court"][c] = {"n": len(idx), **{a: float(np.mean([r1[a][i] for i in idx])) for a in r1}}
    X = cached_feats(split); ls = np.vstack([L for F, L in X]); R["ls_coverage"] = {"parsed_rate": float(ls[:, 0].mean()), "not_rate": float(ls[:, 1].mean()), "n_sentences": int(len(ls))}
    return R, arms
if stage == "dev":
    t0 = time.time(); Xtr = {k: stack("train", k) for k in KINDS}; res = {}; models = {}
    for kind in KINDS:
        X, y = Xtr[kind]; Xv = {}; best = None
        for l2 in L2S:
            for seed in SEEDS:
                lr = C.rt03.LR(X.shape[1], seed).fit(X, y, l2, seed, epochs=12); w = {"w": lr.w.tolist(), "mu": lr.mu.tolist(), "sd": lr.sd.tolist()}
                v = np.mean([r["r1"] for r in eval_arm("validation", kind, make_selectors("validation", {kind: w})[kind])])
                res[f"{kind}|l2={l2}|seed={seed}"] = float(v)
                if best is None or v > best[0]: best = (v, l2, seed, w)
        models[kind] = best[3]; res[f"best_{kind}"] = {"val_r1": float(best[0]), "l2": best[1], "seed": best[2]}; print(kind, res[f"best_{kind}"], flush=True)
    os.makedirs(f"{C.ART}/models", exist_ok=True)
    for k, w in models.items(): json.dump(w, open(f"{C.ART}/models/{k}.json", "w"))
    open(f"{C.ART}/README.md", "w").write("# LICENSE_UNCLEARED_RESEARCH_ONLY\nGewichte/Artefakte aus CourtPressGER-Daten (Datenlizenz ungeklaert). Nicht weitergeben, nicht veroeffentlichen, nicht kommerziell nutzen, nicht in Standard-Artefakte uebernehmen. Siehe COURTPRESSGER-PASSPORT-20261212.md.\n")
    R, _ = summarize("validation", models); R.update({"stage": "dev", "selection": res, "elapsed_s": round(time.time() - t0, 1)})
    json.dump(R, open(f"{H}/dev_report_20261212.json", "w"), indent=1)
    man = {"stage": "freeze", "models_sha256": {k: sha_json(w) for k, w in models.items()}, "prereg_sha256": hashlib.sha256(open(f"{H}/../../PREREG-COURTPRESS04-20261212.md", "rb").read()).hexdigest(),
           "code_sha256": {f: hashlib.sha256(open(f"{H}/{f}", "rb").read()).hexdigest() for f in ("cp04.py", "prep.py", "run.py")},
           "test_ids_sha256": hashlib.sha256("\n".join(o["id"] for o in P["test"]).encode()).hexdigest(), "gates": "G1-G7 laut Prereg, unveraendert", "test_used": False}
    json.dump(man, open(f"{H}/freeze_manifest_20261212.json", "w"), indent=1)
    print(json.dumps({"paired_r1": R["paired_r1"], "ls": R["ls_coverage"], "r1": {a: R["arms"][a]["r1"][0] for a in R["arms"]}}, indent=1))
elif stage == "test":
    out = f"{H}/test_report_20261212.json"
    if os.path.exists(out): sys.exit("test_report existiert: Wiederholung verweigert (Test verbraucht)")
    man = json.load(open(f"{H}/freeze_manifest_20261212.json")); assert not man["test_used"]
    models = {k: json.load(open(f"{C.ART}/models/{k}.json")) for k in KINDS}
    for k, w in models.items(): assert sha_json(w) == man["models_sha256"][k], k
    assert hashlib.sha256("\n".join(o["id"] for o in P["test"]).encode()).hexdigest() == man["test_ids_sha256"]
    t0 = time.time(); R, arms = summarize("test", models); R.update({"stage": "test", "elapsed_s": round(time.time() - t0, 1)})
    dev = json.load(open(f"{H}/dev_report_20261212.json")); bestk = max(("base", "sem"), key=lambda k: dev["arms"][k]["r1"][0]); R["best_learned_by_dev"] = bestk
    pr = R["paired_r1"]; g = {}
    g["G1"] = pr[f"{bestk}-lead5"][1] > 0; g["G2"] = pr[f"{bestk}-textrank5"][1] > 0; g["G3"] = pr[f"{bestk}-posonly"][1] > 0
    g["G4"] = all(v[bestk] - v["lead5"] >= -0.01 for v in R["per_court"].values() if v["n"] >= 40)
    g["G5"] = R["arms"][bestk]["neg_kept"][0] >= R["arms"]["lead5"]["neg_kept"][0]
    g["G6"] = (pr[f"{bestk}-lead5"][0] > 0) == (dev["paired_r1"][f"{bestk}-lead5"][0] > 0)
    t = time.time(); sel = make_selectors("test", {bestk: models[bestk]})[bestk]; [sel(o) for o in P["test"][:200]]; ms = (time.time() - t) / 200 * 1000
    R["ms_per_doc_incl_selection"] = ms; g["G7"] = ms <= 50 and os.path.getsize(f"{C.ART}/models/{bestk}.json") <= 1_000_000
    R["gates"] = g; R["ALL_PASS"] = all(g.values()); R["status"] = "RESEARCH_ONLY_UNCLEARED (keine Qualifikation vergeben)"
    json.dump(R, open(out, "w"), indent=1); man["test_used"] = True; json.dump(man, open(f"{H}/freeze_manifest_20261212.json", "w"), indent=1)
    print("test done; ALL_PASS=", R["ALL_PASS"]); print(json.dumps({"gates": g, "paired_r1": pr, "ls": R["ls_coverage"]}, indent=1))
