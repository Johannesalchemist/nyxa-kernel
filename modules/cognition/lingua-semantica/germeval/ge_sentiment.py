#!/usr/bin/env python3
"""GermEval2017 document sentiment (neg/neu/pos), REAL data (CC BY, not in git; path via GE_DIR). CPU, stdlib.
Arms (same learner, same data/epochs/seeds): A majority, R lexicon-free negation-agnostic rule? (none), B flat logreg on uni+bigram bag, C = B + LS-derived features:
negator-scope tokens (LS lexicon ls_parser.NEGATORS['de'], scope = following tokens up to 3 / punctuation) and LS-parser coverage flag. LS parser coverage on real text is measured separately.
Metric: macro-F1 over all cases; paired bootstrap CI of C-B. Test sets: synchronic (same period), diachronic (later period = distribution shift). Dev only for epochs/l2."""
import os, sys, re, json, math, random, hashlib, time, resource
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import ls_parser as P
GE = os.environ.get("GE_DIR", "/tmp/claude-0/data/germeval2017"); LAB = ["negative", "neutral", "positive"]; NEG = set(P.NEGATORS["de"])
def load(f): return [(r[1], r[3]) for r in (l.rstrip("\n").split("\t") for l in open(os.path.join(GE, f), encoding="utf8")) if len(r) >= 4 and r[3] in LAB]
tok = lambda s: re.findall(r"\w+|[.!?;,]", s.lower())
def bag(t):
    return ["b"] + ["u:" + w for w in t] + ["g:" + a + "_" + b for a, b in zip(t, t[1:])]
def ls_feats(t):
    f = []; left = 0
    for w in t:
        if w in NEG: left = 3; f.append("ls:neg_present"); continue
        if w in ".!?;,": left = 0; continue
        if left: f.append("ls:nsc:" + w); left -= 1
    return f
def feats(text, ls):
    t = tok(text); fs = bag(t)
    return fs + ls_feats(t) if ls else fs
def train(rows, ls, seed, epochs, l2, lr=0.2):
    rng = random.Random(seed); idx = {}; data = []
    for text, y in rows:
        fs = feats(text, ls)
        for f in fs: idx.setdefault(f, len(idx))
        data.append(([idx[f] for f in fs], LAB.index(y)))
    W = [[0.0] * len(idx) for _ in LAB]
    for ep in range(epochs):
        rng.shuffle(data); eta = lr / (1 + 0.3 * ep)
        for ft, y in data:
            z = [sum(W[k][i] for i in ft) for k in range(3)]; m = max(z); e = [math.exp(v - m) for v in z]; s = sum(e)
            for k in range(3):
                g = e[k] / s - (1.0 if k == y else 0.0)
                for i in ft: W[k][i] -= eta * (g + l2 * W[k][i])
    return idx, W
def predict(M, text, ls):
    idx, W = M; ft = [idx[f] for f in feats(text, ls) if f in idx]; z = [sum(W[k][i] for i in ft) for k in range(3)]; return LAB[max(range(3), key=lambda k: (z[k], -k))]
def mf1(y, p):
    f = []
    for c in LAB:
        tp = sum(a == c and b == c for a, b in zip(y, p)); fp = sum(a != c and b == c for a, b in zip(y, p)); fn = sum(a == c and b != c for a, b in zip(y, p))
        f.append(0 if tp == 0 else 2 * tp / (2 * tp + fp + fn))
    return sum(f) / 3
def boot(y, pb, pc, n=1000, seed=7):
    rng = random.Random(seed); N = len(y); d = []
    for _ in range(n):
        ix = [rng.randrange(N) for _ in range(N)]; yy = [y[i] for i in ix]; d.append(mf1(yy, [pc[i] for i in ix]) - mf1(yy, [pb[i] for i in ix]))
    d.sort(); return [round(d[int(.025 * n)], 4), round(d[int(.975 * n)], 4)]
def main():
    tr, dv = load("train-2017-09-15.tsv"), load("dev-2017-09-15.tsv"); TS = {"test_synchronic": load("test_syn-2017-09-15.tsv"), "test_diachronic": load("test_dia-2017-09-15.tsv")}
    out = {"data": "GermEval2017 TSV (CC BY), document sentiment", "n": {"train": len(tr), "dev": len(dv), **{k: len(v) for k, v in TS.items()}}, "runs": []}
    maj = max(LAB, key=lambda c: sum(y == c for _, y in tr))
    for k, rows in TS.items(): out["runs"].append({"set": k, "arm": "A_majority", "macro_f1": round(mf1([y for _, y in rows], [maj] * len(rows)), 4)})
    # LS parser coverage on real text (separate, not a classifier)
    for k, rows in list(TS.items()):
        cov = sum(P.parse(t)[0] is not None for t, _ in rows[:500]); out["runs"].append({"set": k, "arm": "LS_parser_coverage_first500", "coverage": round(cov / 500, 3)})
    t0 = time.time()
    for seed in (1, 2, 3):
        best = {}
        for ls in (False, True):                                      # hyperparameters chosen on DEV only, per arm
            cand = []
            for ep, l2 in ((3, 1e-5), (6, 1e-5), (6, 1e-4)):
                M = train(tr, ls, seed, ep, l2); cand.append((mf1([y for _, y in dv], [predict(M, t, ls) for t, _ in dv]), ep, l2, M))
            best[ls] = max(cand, key=lambda c: c[0])
        for k, rows in TS.items():
            y = [b for _, b in rows]; pr = {ls: [predict(best[ls][3], t, ls) for t, _ in rows] for ls in (False, True)}
            out["runs"].append({"set": k, "seed": seed, "arm": "B_flat", "macro_f1": round(mf1(y, pr[False]), 4), "dev_f1": round(best[False][0], 4), "ep": best[False][1], "l2": best[False][2]})
            out["runs"].append({"set": k, "seed": seed, "arm": "C_flat_plus_LS_features", "macro_f1": round(mf1(y, pr[True]), 4), "dev_f1": round(best[True][0], 4), "ep": best[True][1], "l2": best[True][2], "delta_vs_B": round(mf1(y, pr[True]) - mf1(y, pr[False]), 4), "delta_ci95_boot": boot(y, pr[False], pr[True])})
    out["wall_s"] = round(time.time() - t0, 1); out["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1); print(json.dumps(out, indent=1))
main()
