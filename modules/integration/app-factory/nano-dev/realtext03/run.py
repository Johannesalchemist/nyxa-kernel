#!/usr/bin/env python3
"""Nano.03 Realtext: Stufen `dev` (train -> Modelle, validation -> Auswahl der Regularisierung + Entwicklungsbericht, Freeze-Manifest) und `test` (einmalig, nach Freeze). Siehe PREREG-NANO03-REALTEXT-20261211.md."""
import json, os, pickle, random, resource, sys, time, hashlib
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import rt03
from rt03 import S, n03
HERE = os.path.dirname(os.path.abspath(__file__)); SEEDS = (31, 32, 33); L2S = (1e-3, 1e-2, 1e-1); KINDS = ["base", "base_nopos", "sem", "sem_nopos", "posonly"]
ARMS = {"RealBase": ("base", False), "RealSem": ("sem", False), "PreBase": ("base", True), "PreSem": ("sem", True), "RealBaseNoPos": ("base_nopos", False), "RealSemNoPos": ("sem_nopos", False), "PosOnly": ("posonly", False)}
MAIN = ["RealBase", "RealSem", "PreBase", "PreSem"]
def featurize(ss):
    sem = rt03.semrel_feats(ss); b1 = rt03.base_feats(ss, True); b0 = rt03.base_feats(ss, False)
    return {"base": b1, "base_nopos": b0, "sem": np.hstack([b1, sem]), "sem_nopos": np.hstack([b0, sem]), "posonly": b1[:, [0, 4, 5]]}
def prep_docs(split, ids):
    cp = f"{rt03.CACHE}/docs_{split}_{hashlib.sha1(','.join(ids).encode()).hexdigest()[:10]}.pkl"
    if os.path.exists(cp): return pickle.load(open(cp, "rb"))
    rows = {r["id"]: r for r in rt03.load("train" if split == "train_sample" else split)}; out = []
    for i in ids:
        r = rows[i]; ss = n03.sents(r["text"]); out.append({"id": i, "ss": ss, "ref": r["summary"], "title": r["title"], "topic": rt03.topic(r["title"], r["text"]), "idnum": rt03.doc_id_num(r), "F": featurize(ss), "oracle": rt03.oracle(ss, r["summary"])})
    pickle.dump(out, open(cp, "wb")); return out
def lab(d): y = np.zeros(len(d["ss"])); y[d["oracle"]] = 1; return y
def synth_docs():
    tr = S.gen03(random.Random(71), 800); out = []
    for t, pos in tr:
        ss = n03.sents(t); y = np.zeros(len(ss)); y[[p for p in pos if p < len(ss)]] = 1; out.append({"F": featurize(ss), "y": y})
    return out
def stack(docs, kind, lab_fn=None): return np.vstack([d["F"][kind] for d in docs]), (np.concatenate([lab_fn(d) for d in docs]) if lab_fn else None)
def r1_fast(ss, sel, ref): return rt03.rf1(" ".join(ss[i] for i in sel), ref)
def train_arms(tr, sy, log):
    models = {}; res = {}
    for arm, (kind, pre) in ARMS.items():
        X, y = stack(tr, kind, lab); mu, sd = X.mean(0), X.std(0); sd[sd < 1e-6] = 1.0; mu[0] = 0.0; sd[0] = 1.0
        if pre: Xs, ys = stack(sy, kind, lambda d: d["y"])
        models[arm] = {}
        for l2 in L2S:
            ws, cpu = [], 0.0
            for sd_ in SEEDS:
                t0 = time.process_time(); m = rt03.LR(X.shape[1], sd_)
                if pre: m.fit(Xs, ys, l2, sd_, epochs=12, norm=(mu, sd)); m.fit(X, y, l2, sd_, epochs=6, lr=0.02, init=m.w, norm=(mu, sd))
                else: m.fit(X, y, l2, sd_, epochs=12, norm=(mu, sd))
                cpu = max(cpu, time.process_time() - t0); ws.append(m.w.copy())
            models[arm][l2] = {"mu": mu, "sd": sd, "w_seeds": ws, "w": np.mean(ws, 0), "train_cpu_s_max": round(cpu, 2)}
        log(f"trained {arm}")
    return models
def scores(model, F): return ((F - model["mu"]) / model["sd"]) @ model["w"]
def sel_fn(arm, model, kind):
    return lambda d: rt03.select_top(scores(model, d["F"][kind]))
def baselines(docs, W_old):
    rng = random.Random(5); out = {}
    out["Lead2"] = [S.lead(d["ss"], 2) for d in docs]; out["TextRank"] = [S.textrank(d["ss"], 2) for d in docs]; out["SynthOld"] = [n03.select(d["ss"], W_old, 2, True) for d in docs]
    out["Random2"] = [sorted(rng.sample(range(len(d["ss"])), 2)) for d in docs]; out["Oracle"] = [d["oracle"] if d["oracle"] else [0] for d in docs]; return out
def select_all(docs, models_final, W_old):
    sels = baselines(docs, W_old)
    for arm, m in models_final.items(): sels[arm] = [rt03.select_top(scores(m, d["F"][ARMS[arm][0]])) for d in docs]
    return sels
METRICS = ["r1", "r2", "rl", "content_recall", "r1_recall", "redundancy", "pos_mean", "first_sent", "in_first3", "entity_recall", "relation_kept", "neg_kept", "number_recall"]
def metrics_table(docs, sels): return {a: {k: np.array([rt03.doc_metrics(d["ss"], s[i], d["ref"])[k] for i, d in enumerate(docs)]) for k in METRICS} for a, s in sels.items()}
def boot_ci(x, B=2000, seed=1):
    x = x[~np.isnan(x)]; rng = np.random.default_rng(seed); idx = rng.integers(0, len(x), (B, len(x))); m = x[idx].mean(1); return [round(float(x.mean()), 4), round(float(np.percentile(m, 2.5)), 4), round(float(np.percentile(m, 97.5)), 4)]
def paired(a, b, seed=2): return boot_ci(a - b, seed=seed)
def strata(docs, tr_docs):
    n_tr = sorted(len(d["ss"]) for d in tr_docs); q1, q2 = n_tr[len(n_tr) // 3], n_tr[2 * len(n_tr) // 3]; ids = sorted(d["idnum"] for d in tr_docs); t1, t2 = ids[len(ids) // 3], ids[2 * len(ids) // 3]
    out = {}
    for i, d in enumerate(docs):
        n = len(d["ss"]); out.setdefault("len:" + ("short" if n <= q1 else "mid" if n <= q2 else "long"), []).append(i); out.setdefault("topic:" + d["topic"], []).append(i)
        out.setdefault("time:" + ("early" if d["idnum"] <= t1 else "mid" if d["idnum"] <= t2 else "late"), []).append(i)
    return out, {"len_q": [q1, q2], "id_q": [t1, t2]}
def report(docs, tr_docs, T, best):
    arms = list(T); rep = {"n_docs": len(docs), "best_main_arm": best, "arms": {}, "paired_vs_lead2": {}, "paired_rq": {}}
    for a in arms: rep["arms"][a] = {k: boot_ci(T[a][k]) for k in METRICS}
    for a in arms:
        if a != "Lead2": rep["paired_vs_lead2"][a] = {k: paired(T[a][k], T["Lead2"][k]) for k in ("r1", "r2", "rl")}
    for nm, (a, b) in {"pretrain_effect_base": ("PreBase", "RealBase"), "pretrain_effect_sem": ("PreSem", "RealSem"), "semrel_effect_real": ("RealSem", "RealBase"), "semrel_effect_pre": ("PreSem", "PreBase"), "position_dependence_base": ("RealBase", "RealBaseNoPos"), "position_dependence_sem": ("RealSem", "RealSemNoPos"), "best_vs_posonly": (best, "PosOnly"), "best_vs_textrank": (best, "TextRank"), "best_vs_synthold": (best, "SynthOld")}.items():
        rep["paired_rq"][nm] = {k: paired(T[a][k], T[b][k]) for k in ("r1", "r2", "rl")}
    st, qs = strata(docs, tr_docs); rep["strata_thresholds"] = qs; rep["strata"] = {}
    for k, ix in sorted(st.items()):
        if len(ix) < 50: rep["strata"][k] = {"n": len(ix), "note": "n<50, nicht ausgewertet"}; continue
        ix = np.array(ix); rep["strata"][k] = {"n": len(ix), **{a: boot_ci(T[a]["r1"][ix]) for a in ("Lead2", "TextRank", "SynthOld", best, "Oracle")}, "best_minus_lead2": paired(T[best]["r1"][ix], T["Lead2"]["r1"][ix])}
    return rep
def gates(rep, best, resources, prep_rep):
    r = rep["paired_vs_lead2"][best]; orc = rep["arms"]["Oracle"]["r1"][0]; ld = rep["arms"]["Lead2"]["r1"][0]; mb = rep["arms"][best]["r1"][0]
    g = {"G1_r1_gain": {"delta_ci": r["r1"], "pass": r["r1"][0] >= 0.01 and r["r1"][1] > 0}}
    frac = (mb - ld) / max(1e-9, orc - ld); g["G2_oracle_gap_share"] = {"share": round(frac, 3), "pass": frac >= 0.10}
    g["G3_r2_rl_not_worse"] = {"r2": r["r2"], "rl": r["rl"], "pass": r["r2"][0] >= 0 and r["rl"][0] >= 0}
    bad = {k: v["best_minus_lead2"] for k, v in rep["strata"].items() if "best_minus_lead2" in v and v["best_minus_lead2"][0] < -0.01}; g["G4_strata"] = {"violations": bad, "pass": not bad}
    p = rep["paired_rq"]["best_vs_posonly"]["r1"]; g["G5_beats_position_only"] = {"delta_ci": p, "pass": p[0] >= 0.01 and p[1] > 0}
    g["G6_resources"] = {**resources, "pass": resources["train_cpu_s_max"] <= 120 and resources["peak_rss_mib"] <= 512 and resources["artifact_json_bytes"] <= 65536}
    g["G7_leakage"] = {"ids_disjoint": prep_rep["ids_disjoint"], "removed": prep_rep["removed"], "pass": all(v == 0 for v in prep_rep["ids_disjoint"].values())}
    g["ALL_PASS"] = all(v["pass"] for v in g.values() if isinstance(v, dict) and "pass" in v); return g
def model_json(m, arm): return {"arm": arm, "kind": ARMS[arm][0], "features": (["const", "centrality", "has_digit", "len12", "relpos", "first3"] + (rt03.SEM_NAMES if "sem" in ARMS[arm][0] else []))[:len(m["w"])] if ARMS[arm][0] != "posonly" else ["const", "relpos", "first3"], "mu": [round(float(x), 6) for x in m["mu"]], "sd": [round(float(x), 6) for x in m["sd"]], "w": [round(float(x), 6) for x in m["w"]]}
def main(stage):
    t00 = time.time(); log = lambda s: print(f"[{time.time() - t00:6.1f}s] {s}", flush=True)
    sp = json.load(open(f"{HERE}/splits_20261211.json")); prep_rep = json.load(open(f"{HERE}/prep_report_20261211.json")); assert hashlib.sha256(open(f"{HERE}/splits_20261211.json", "rb").read()).hexdigest() == prep_rep["splits_sha256"]
    tr = prep_docs("train_sample", sp["train_sample"]); log("train docs ready"); trd = S.gen03(random.Random(71), 800); W_old = S.lr_fit(S.gen03(random.Random(1 + 70), 800), True, 1)
    if stage == "dev":
        sy = synth_docs(); models = train_arms(tr, sy, log); va = prep_docs("validation", sp["validation"]); log("validation docs ready")
        final = {}; chosen = {}
        for arm in ARMS:
            best_l2 = max(L2S, key=lambda l2: np.mean([r1_fast(d["ss"], rt03.select_top(scores(models[arm][l2], d["F"][ARMS[arm][0]])), d["ref"]) for d in va])); final[arm] = models[arm][best_l2]; chosen[arm] = best_l2
        sels = select_all(va, final, W_old); T = metrics_table(va, sels); best = max(MAIN, key=lambda a: T[a]["r1"].mean())
        def seed_r1(arm, w): return round(float(np.mean([r1_fast(d["ss"], rt03.select_top(((d["F"][ARMS[arm][0]] - final[arm]["mu"]) / final[arm]["sd"]) @ w), d["ref"]) for d in va])), 4)
        per_seed = {arm: [seed_r1(arm, w) for w in final[arm]["w_seeds"]] for arm in ARMS}
        os.makedirs(f"{HERE}/models", exist_ok=True)
        for arm in ARMS: json.dump(model_json(final[arm], arm), open(f"{HERE}/models/{arm}.json", "w"), sort_keys=True)
        res = {"train_cpu_s_max": max(final[a]["train_cpu_s_max"] for a in ARMS), "peak_rss_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1), "artifact_json_bytes": max(os.path.getsize(f"{HERE}/models/{a}.json") for a in ARMS)}
        rep = report(va, tr, T, best); rep.update({"stage": "dev (validation)", "chosen_l2": {a: chosen[a] for a in ARMS}, "per_seed_r1": per_seed, "resources": res, "gates_dev": gates(rep, best, res, prep_rep), "note": "l2 wurde auf validation gewaehlt -> validation-Zahlen optimistisch; Gate-Entscheidung erst auf test"})
        json.dump(rep, open(f"{HERE}/dev_report_20261211.json", "w"), indent=1, sort_keys=True)
        man = {"stage": "FREEZE", "best_main_arm": best, "chosen_l2": chosen, "models_sha256": {a: hashlib.sha256(open(f"{HERE}/models/{a}.json", "rb").read()).hexdigest() for a in ARMS}, "code_sha256": {f: hashlib.sha256(open(f"{HERE}/{f}", "rb").read()).hexdigest() for f in ("rt03.py", "run.py", "prep.py")}, "splits_sha256": prep_rep["splits_sha256"], "synthetic_old_W": W_old}
        json.dump(man, open(f"{HERE}/freeze_manifest_20261211.json", "w"), indent=1, sort_keys=True); log(f"dev done; best={best}")
    else:
        man = json.load(open(f"{HERE}/freeze_manifest_20261211.json"))
        for a, h in man["models_sha256"].items(): assert hashlib.sha256(open(f"{HERE}/models/{a}.json", "rb").read()).hexdigest() == h, a
        for f, h in man["code_sha256"].items(): assert hashlib.sha256(open(f"{HERE}/{f}", "rb").read()).hexdigest() == h, f
        assert not os.path.exists(f"{HERE}/test_report_20261211.json"), "Test bereits einmal ausgewertet (versiegelt)"
        final = {}
        for a in ARMS:
            j = json.load(open(f"{HERE}/models/{a}.json")); final[a] = {"mu": np.array(j["mu"]), "sd": np.array(j["sd"]), "w": np.array(j["w"])}
        te = prep_docs("test", sp["test"]); log("test docs ready"); sels = select_all(te, final, man["synthetic_old_W"]); T = metrics_table(te, sels); best = man["best_main_arm"]
        dev = json.load(open(f"{HERE}/dev_report_20261211.json")); rep = report(te, tr, T, best); rep.update({"stage": "test (einmalig)", "resources": dev["resources"]}); rep["gates_test"] = gates(rep, best, dev["resources"], prep_rep)
        json.dump(rep, open(f"{HERE}/test_report_20261211.json", "w"), indent=1, sort_keys=True); log(f"test done; ALL_PASS={rep['gates_test']['ALL_PASS']}")
if __name__ == "__main__": main(sys.argv[1])
