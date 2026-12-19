#!/usr/bin/env python3
"""SIL-01 experiment: arms A,C,D,D_big,D_aug,E,F1,F2,F3,F4 (+F4 ablations) on synthetic holdouts (hold/probe wording, unseen domains) and Wikipedia transfer (weak gold). 3 seeds, CPU.
Holdout hygiene: models train on train+aug wording only; the error memory learns on a separate stream (train/val/aug wording, TRAIN domains). hold/probe wording and HOLD domains never enter any learning step."""
import os, sys, json, time, random, resource, hashlib, re
import numpy as np
import kp_gen as G, sil01 as S, nano04_kp as K, nano04_kp_e as E, sil_arms as A
SM = os.environ.get("SIL_SMOKE"); NB, NBIG, NC, NE, NCYC = (60, 240, 30, 40, 2) if SM else (500, 2000, 120, 300, 6)
WIKI = os.environ.get("WIKI_JSON", "/tmp/claude-0/data/wiki/wiki_sample.json")
FW = sorted(set(G.S["en"]) | set(G.S["de"]) | {"not", "nicht", "although", "obwohl", "no", "kein", "never", "nie", "because", "weil"})
def pool_of(docs, lang): return [s for d in docs if d["lang"] == lang for s in S.sents(d["text"])]
def variants(docs, aug_docs, seed):
    rng = random.Random(seed); out = []
    for d, a in zip(docs, aug_docs):
        pool = rng.sample(pool_of(docs, d["lang"]), 60); cx, ok = S.counterexample(d["text"], d["lang"], rng)
        out.append({"orig": d, "para": {**d, "text": S.paraphrase(a["text"], d["lang"], rng)}, "dist": {**d, "text": S.distractor(d["text"], d["lang"], rng, pool)}, "counter": {**d, "text": cx}, "counter_ok": ok})
    return out
def stack(preps):
    Xs, Ys, off = [], [], []; n = 0
    for p in preps: off.append(n); Xs.append(p["X"]); Ys.append(np.array([1.0 if k in p["gold"] else 0.0 for k in p["keys"]])); n += len(p["keys"])
    return np.vstack(Xs), np.concatenate(Ys), off
def pairs_of(po, pv, oo, ov):
    ix = {k: i for i, k in enumerate(po["keys"])}; return [(oo + ix[k], ov + j) for j, k in enumerate(pv["keys"]) if k in ix]
def pair_feats(a, b, lang):
    ca, cb = [w for w in K.toks(a)], [w for w in K.toks(b)]; fa = np.array([ca.count(w) for w in FW], float); fb = np.array([cb.count(w) for w in FW], float)
    bagA, bagB = {}, {}
    for w in ca: bagA[w] = bagA.get(w, 0) + 1
    for w in cb: bagB[w] = bagB.get(w, 0) + 1
    dot = sum(bagA[w] * bagB.get(w, 0) for w in bagA); cos = dot / (math.sqrt(sum(v * v for v in bagA.values())) * math.sqrt(sum(v * v for v in bagB.values())) + 1e-9)
    return np.concatenate([np.abs(fb - fa) / (1 + fa + fb), [1 - cos, abs(len(cb) - len(ca)) / (1 + len(ca))]])
import math
def auc(pos, neg):
    if not pos or not neg: return None
    w = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg); return round(w / (len(pos) * len(neg)), 3)
def neg_rule(a, b, lang):                                                  # relational rule: change in negation/connective-reversal markers (marker lexicon == generator markers: CONTAMINATED)
    M = {"en": ["not", "although"], "de": ["nicht", "obwohl"]}[lang]; ca, cb = K.toks(a), K.toks(b); return float(sum(abs(cb.count(m) - ca.count(m)) for m in M))
def run_seed(seed, wiki):
    t0 = time.time(); R = {"seed": seed, "sets": {}, "cycles": [], "M": {}}
    base = G.build(seed * 100, NB, "train", G.TRAIN_DOM); aug = G.build(seed * 100, NB, "aug", G.TRAIN_DOM); assert all(b["gold"] == a["gold"] for b, a in zip(base, aug))
    V = variants(base, aug, seed); big = G.build(seed * 100 + 7, NBIG, "train", G.TRAIN_DOM)
    alltxt = [v[k] for v in V for k in ("orig", "para", "dist")]; T = K.dfT(alltxt); vocab = {w for d in base for w in K.toks(d["text"]) if w not in set(G.S[d["lang"]])}
    P = lambda d, dd=False: A.prep(d, T, dd)
    po = [P(v["orig"]) for v in V]; pp = [P(v["para"]) for v in V]; pd_ = [P(v["dist"]) for v in V]; pbig = [P(d) for d in big]
    Xo, Yo, oo = stack(po); Xp, Yp, op = stack(pp); Xd, Yd, od = stack(pd_); Xb, Yb, _ = stack(pbig)
    mu, sd = Xo.mean(0), Xo.std(0) + 1e-6; M = {}
    t1 = time.time(); R["train_s"] = {}
    LR = K.fit_lr((Xo - mu) / sd, Yo, seed); R["train_s"]["C"] = round(time.time() - t1, 1)
    t1 = time.time(); M["D"] = A.fit_mlp_inv(Xo, Yo, [], mu, sd, seed, lam=0); R["train_s"]["D"] = round(time.time() - t1, 1)
    t1 = time.time(); M["Dbig"] = A.fit_mlp_inv(Xb, Yb, [], mu, sd, seed, lam=0); R["train_s"]["D_big"] = round(time.time() - t1, 1)
    XA = np.vstack([Xo, Xp, Xd]); YA = np.concatenate([Yo, Yp, Yd]); no, np_ = len(Xo), len(Xp)
    pr = [(a, b) for i in range(len(po)) for a, b in A.pairs_of(po[i], pp[i], oo[i], op[i] + no) ] if False else []
    for i in range(len(po)):
        pr += pairs_of(po[i], pp[i], oo[i], no + op[i]); pr += pairs_of(po[i], pd_[i], oo[i], no + np_ + od[i])
    t1 = time.time(); M["Daug"] = A.fit_mlp_inv(XA, YA, [], mu, sd, seed, lam=0); R["train_s"]["D_aug"] = round(time.time() - t1, 1)
    t1 = time.time(); M["F2"] = A.fit_mlp_inv(XA, YA, pr, mu, sd, seed, lam=1.0); R["train_s"]["F2"] = round(time.time() - t1, 1)
    R["rows"] = {"D": len(Xo), "D_big": len(Xb), "D_aug_F2": len(XA), "pairs": len(pr)}
    def outs(d, dd):
        p = A.prep(d, T, dd); o = {}
        if not p["keys"]: return {k: [] for k in ("A", "C", "D", "Dbig", "Daug", "F2", "E")}
        o["A"] = A.s_A(p, None); o["E"] = A.s_E(p, None); o["C"] = K.topk(K.sc_lr(LR, (p["X"] - mu) / sd), p["keys"])
        for nm in ("D", "Dbig", "Daug", "F2"): o[nm] = K.topk(A.sc(M[nm], p["X"]), p["keys"])
        return o
    def f1s(o, gold): return {k: K.f1(v, gold) for k, v in o.items()}
    MEM = {"m3": A.Memory(["A", "D", "F2", "E"], seed=seed), "m3b": A.Memory(["A", "F2", "E"], seed=seed + 1), "m4": A.Memory(["A", "F2", "E"], seed=seed + 2), "m4b": A.Memory(["A", "D", "E"], seed=seed + 3)}
    # ---- learning cycles on a separate validation stream (train domains; train/val/aug wording) ----
    for cyc in range(NCYC):
        rng = random.Random(seed * 1000 + cyc); docs = []
        for i in range(NC):
            fam = ["train", "val", "aug"][i % 3]; hard = (i % 8 == 7); d = G.build(seed * 1000 + cyc * 7 + i, 1, fam, G.TRAIN_DOM, hard=hard)[0]
            kind = rng.choice(["orig", "dist", "para"])
            if kind == "dist": d = {**d, "text": S.distractor(d["text"], d["lang"], rng, rng.sample(pool_of(base, d["lang"]), 40))}
            if kind == "para": d = {**d, "text": S.paraphrase(d["text"], d["lang"], rng)}
            docs.append(d)
        cur = {k: [] for k in ("m3", "m3b", "m4", "m4b")}; fixed = {k: [] for k in ("A", "D", "F2", "E", "F1")}
        for d in docs:
            on, od_ = outs(d, False), outs(d, True); fn, fd = f1s(on, d["gold"]), f1s(od_, d["gold"]); c = A.cond(d["text"], d["lang"], vocab)
            for k in fixed: fixed[k].append(fd["E"] if k == "F1" else fn[k])
            for mk, F, ss in (("m3", fn, ["A", "D", "F2", "E"]), ("m3b", fn, ["A", "F2", "E"]), ("m4", fd, ["A", "F2", "E"]), ("m4b", fd, ["A", "D", "E"])):
                ch = MEM[mk].choose(c, explore=True); cur[mk].append(F[ch]); MEM[mk].update(c, {s: F[s] for s in ss})
        R["cycles"].append({"cycle": cyc + 1, "prequential_f1": {k: round(float(np.mean(v)), 3) for k, v in cur.items()}, "fixed_f1": {k: round(float(np.mean(v)), 3) for k, v in fixed.items()}})
    R["memory_table_m3"] = MEM["m3"].table(); fx = {s: np.mean([c["fixed_f1"][s] for c in R["cycles"]]) for s in ("A", "E", "F2")}
    bestfixed4 = max(("A", "F2", "E"), key=lambda s: fx[s] if s != "E" else fx["E"])
    # ---- evaluation sets (hold/probe wording + HOLD domains never seen in learning) ----
    SETS = {"hold_unseen_dom": G.build(20261211 + 4, NE, "hold", G.HOLD_DOM), "probe_unseen_dom": G.build(20261211 + 4, NE, "probe", G.HOLD_DOM), "seen_fam_unseen_dom": G.build(20261211 + 3, NE, "train", G.HOLD_DOM),
            "hard_hold": G.build(20261211 + 5, NE, "hold", G.HOLD_DOM, hard=True), "hard_probe": G.build(20261211 + 5, NE, "probe", G.HOLD_DOM, hard=True)}
    rng = random.Random(seed + 77); SETS["hold_dist"] = [{**d, "text": S.distractor(d["text"], d["lang"], rng, rng.sample(pool_of(SETS["hold_unseen_dom"], d["lang"]), 40))} for d in SETS["hold_unseen_dom"]]
    SETS["hold_para"] = [{**d, "text": S.paraphrase(d["text"], d["lang"], rng)} for d in SETS["hold_unseen_dom"]]
    WIKI_SETS = {}
    if wiki:
        w = [{"text": x["text"], "lang": x["lang"], "gold": [x["title"].lower()]} for x in wiki]; WIKI_SETS = {"wiki_orig": w, "wiki_para": [{**d, "text": S.paraphrase(d["text"], d["lang"], rng)} for d in w],
                                                                                                         "wiki_dist": [{**d, "text": S.distractor(d["text"], d["lang"], rng, rng.sample(pool_of(w, d["lang"]), min(30, len(pool_of(w, d["lang"])))))} for d in w]}
    def score_set(rows, weak=False):
        acc = {}
        for d in rows:
            on, od_ = outs(d, False), outs(d, True); c = A.cond(d["text"], d["lang"], vocab); sel = {"F1": od_["E"], "F3": on[MEM["m3"].choose(c)], "F4": od_[MEM["m4"].choose(c)], "F4_noDedup": on[MEM["m3b"].choose(c)], "F4_noMemory": od_[bestfixed4], "F4_noF2": od_[MEM["m4b"].choose(c)]}
            for k in ("A", "C", "D", "Dbig", "Daug", "F2", "E"): sel[k] = on[k]
            for k, v in sel.items(): acc.setdefault(k, []).append((1.0 if d["gold"][0] in v else 0.0) if weak else K.f1(v, d["gold"]))
        return {k: round(float(np.mean(v)), 3) for k, v in acc.items()}
    for n, rows in SETS.items(): R["sets"][n] = score_set(rows)
    for n, rows in WIKI_SETS.items(): R["sets"][n + "(recall@3,weak)"] = score_set(rows, weak=True)
    # ---- meaning-change detection (M): changed = counterexample; unchanged = paraphrase, distractor ----
    Vt = variants(G.build(seed * 100 + 3, NE, "train", G.TRAIN_DOM), G.build(seed * 100 + 3, NE, "aug", G.TRAIN_DOM), seed + 5)
    Xm, ym = [], []
    for v in Vt:
        for k, y in (("para", 0), ("dist", 0)) + ((("counter", 1),) if v["counter_ok"] else ()): Xm.append(pair_feats(v["orig"]["text"], v[k]["text"], v["orig"]["lang"])); ym.append(y)
    Xm, ym = np.array(Xm), np.array(ym); mm, ss_ = Xm.mean(0), Xm.std(0) + 1e-6; w = np.zeros(Xm.shape[1]); b = 0.0
    for e in range(60):
        z = sig_ = 1 / (1 + np.exp(-np.clip(((Xm - mm) / ss_) @ w + b, -30, 30))); g = z - ym; w -= 0.1 * ((Xm - mm) / ss_).T @ g / len(ym); b -= 0.1 * g.mean()
    def mscores(pairs, lang_of):
        out = {"bag_cosine": [], "relational_rule(contaminated)": [], "learned_pair_lr": []}; lab = []
        for a, bb, y, lg in pairs:
            f = pair_feats(a, bb, lg); out["bag_cosine"].append(float(f[-2])); out["relational_rule(contaminated)"].append(neg_rule(a, bb, lg)); out["learned_pair_lr"].append(float(((f - mm) / ss_) @ w + b)); lab.append(y)
        return {k: auc([s for s, y in zip(v, lab) if y], [s for s, y in zip(v, lab) if not y]) for k, v in out.items()}
    def mk_pairs(docs, seedv):
        r = random.Random(seedv); out = []
        for d in docs:
            pool = r.sample(pool_of(docs, d["lang"]), min(40, len(pool_of(docs, d["lang"])))); pv = S.paraphrase(d["text"], d["lang"], r); dv = S.distractor(d["text"], d["lang"], r, pool); cv, ok = S.counterexample(d["text"], d["lang"], r)
            out += [(d["text"], pv, 0, d["lang"]), (d["text"], dv, 0, d["lang"])] + ([(d["text"], cv, 1, d["lang"])] if ok else [])
        return out
    R["M"]["synthetic_hold"] = mscores(mk_pairs(SETS["hold_unseen_dom"], seed + 9), None)
    if wiki: R["M"]["wikipedia"] = mscores(mk_pairs([{"text": x["text"], "lang": x["lang"]} for x in wiki], seed + 11), None)
    R["wall_s"] = round(time.time() - t0, 1); return R
def main():
    wiki = json.load(open(WIKI)) if os.path.exists(WIKI) else None; out = {"wiki_articles": len(wiki) if wiki else 0, "wiki_sha256": hashlib.sha256(open(WIKI, "rb").read()).hexdigest() if wiki else None, "runs": []}
    for seed in ((1,) if SM else (1, 2, 3)): out["runs"].append(run_seed(seed, wiki)); print("seed", seed, "done", file=sys.stderr)
    out["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1); print(json.dumps(out, indent=1))
if __name__ == "__main__": main()
