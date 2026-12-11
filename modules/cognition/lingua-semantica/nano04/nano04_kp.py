#!/usr/bin/env python3
"""Nano04 keyphrase CPU comparison on kp_gen v2 data (synthetic, gold BY CONSTRUCTION; independently annotated holdout pending).
Arms: A tf-rule, B TF-IDF, C logistic regression (numeric + hashed context), D small MLP (numpy, same inputs). Controls: pool-membership (generator knowledge, must be ~chance),
tf-only, title-only. Candidates = all 1-3-grams with non-stopword edges (generic extraction, no phrase list). Metric F1@3 exact match. Seeds 1-3."""
import re, json, math, time, os, resource, hashlib, random
import numpy as np
import kp_gen as G
H = 128
def toks(t): return re.findall(r"\w+", t.lower())
def cands(d):
    t = toks(d["text"]); st = set(G.S[d["lang"]]); title = set(); first = d["text"].split("\n")[0].lower() if "\n" in d["text"] else ""
    tt = set(toks(first)) if first else set(); C = {}
    for n in (1, 2, 3):
        for i in range(len(t) - n + 1):
            g = t[i:i + n]
            if g[0] in st or g[-1] in st or any(len(w) < 3 for w in g): continue
            k = " ".join(g); e = C.setdefault(k, {"tf": 0, "first": i, "ctx": [], "n": n}); e["tf"] += 1
            if len(e["ctx"]) < 6: e["ctx"] += ["L:" + (t[i - 1] if i else "^"), "R:" + (t[i + n] if i + n < len(t) else "$")]
    return C, len(t), (set(toks(first)) if first else set())
def dfT(docs):
    df = {}
    for d in docs:
        for k in cands(d)[0]: df[k] = df.get(k, 0) + 1
    return {"n": len(docs), "df": df}
def idf(T, k): return math.log((T["n"] + 1) / (T["df"].get(k, 0) + 1)) + 1
def fvec(T, k, e, n, tt):
    num = [math.log(1 + e["tf"]), idf(T, k), e["first"] / max(1, n), 1.0 if all(w in tt for w in k.split()) else 0.0, e["n"] / 3]; v = np.zeros(H + 5)
    for c in e["ctx"]: v[5 + (hash(c) % H if False else (int(hashlib.md5(c.encode()).hexdigest(), 16) % H))] += 1
    v[:5] = num; return v
def build(T, docs):
    X, Y, G_ = [], [], []
    for d in docs:
        C, n, tt = cands(d)
        for k, e in C.items(): X.append(fvec(T, k, e, n, tt)); Y.append(1.0 if k in d["gold"] else 0.0)
    return np.array(X), np.array(Y)
def sig(z): return 1 / (1 + np.exp(-np.clip(z, -30, 30)))
def fit_lr(X, Y, seed, ep=30, lr=0.3):
    rng = np.random.default_rng(seed); w = np.zeros(X.shape[1]); b = 0.0; pos = max(1.0, (1 - Y.mean()) / max(Y.mean(), 1e-6))
    for e in range(ep):
        ix = rng.permutation(len(X))
        for s in range(0, len(ix), 256):
            j = ix[s:s + 256]; p = sig(X[j] @ w + b); g = (p - Y[j]) * np.where(Y[j] > 0, pos ** .5, 1.0); w -= lr / (1 + .1 * e) * (X[j].T @ g / len(j) + 1e-4 * w); b -= lr / (1 + .1 * e) * g.mean()
    return {"w": w, "b": b}
def fit_mlp(X, Y, seed, ep=40, lr=0.1, hid=32):
    rng = np.random.default_rng(seed); W1 = rng.normal(0, .3, (X.shape[1], hid)); b1 = np.zeros(hid); W2 = rng.normal(0, .3, hid); b2 = 0.0; pos = max(1.0, (1 - Y.mean()) / max(Y.mean(), 1e-6))
    for e in range(ep):
        ix = rng.permutation(len(X))
        for s in range(0, len(ix), 256):
            j = ix[s:s + 256]; h = np.tanh(X[j] @ W1 + b1); p = sig(h @ W2 + b2); g = (p - Y[j]) * np.where(Y[j] > 0, pos ** .5, 1.0) / len(j); gh = np.outer(g, W2) * (1 - h ** 2)
            W2 -= lr / (1 + .1 * e) * (h.T @ g); b2 -= lr / (1 + .1 * e) * g.sum(); W1 -= lr / (1 + .1 * e) * (X[j].T @ gh); b1 -= lr / (1 + .1 * e) * gh.sum(0)
    return {"W1": W1, "b1": b1, "W2": W2, "b2": b2}
def sc_lr(M, X): return X @ M["w"] + M["b"]
def sc_mlp(M, X): return np.tanh(X @ M["W1"] + M["b1"]) @ M["W2"] + M["b2"]
def topk(scores, keys, k=3):
    out = []
    for i in np.argsort(-np.asarray(scores), kind="stable"):
        w = set(keys[i].split())
        if any(w & set(o.split()) for o in out): continue
        out.append(keys[i])
        if len(out) == k: break
    return out
def f1(pred, gold):
    h = len(set(pred) & set(gold)); 
    if h == 0: return 0.0
    p, r = h / len(pred), h / len(gold); return 2 * p * r / (p + r)
def evaluate(rows, scorer, T):
    t = []
    for d in rows:
        C, n, tt = cands(d); keys = list(C); X = np.array([fvec(T, k, C[k], n, tt) for k in keys]); t.append(f1(topk(scorer(keys, C, X, tt), keys), d["gold"]))
    return round(sum(t) / len(t), 3)
def sets(seed0=20261211):
    R = {}; R["seen_fam_seen_dom"] = G.build(seed0 + 1, 300, "train", G.TRAIN_DOM); R["unseen_fam_seen_dom"] = G.build(seed0 + 2, 300, "hold", G.TRAIN_DOM)
    R["seen_fam_unseen_dom"] = G.build(seed0 + 3, 300, "train", G.HOLD_DOM); R["unseen_fam_unseen_dom"] = G.build(seed0 + 4, 300, "hold", G.HOLD_DOM)
    R["hard_tf_misleading_unseen_fam"] = G.build(seed0 + 5, 300, "hold", G.HOLD_DOM, hard=True); R["hard_tf_misleading_seen_fam"] = G.build(seed0 + 6, 300, "train", G.TRAIN_DOM, hard=True); return R
def main():
    R = sets(); hs = hashlib.sha256(json.dumps(R, sort_keys=True, ensure_ascii=False).encode()).hexdigest(); here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "kp_holdout_unannotated.jsonl"), "w", encoding="utf8") as f:                                       # for INDEPENDENT annotation (no gold)
        for name, rows in R.items():
            for i, d in enumerate(rows): f.write(json.dumps({"id": f"{name}-{i}", "lang": d["lang"], "text": d["text"]}, ensure_ascii=False) + "\n")
    pool = {l: {p for p, _ in G.phrases(l, list(G.DOM))} for l in ("en", "de")}
    out = {"holdout_sha256": hs, "labels_by": "construction (interim); independent annotation pending", "runs": []}
    ctrl = {"CTRL_pool_membership_generator_knowledge": lambda keys, C, X, tt, l=None: None}
    for seed in (1, 2, 3):
        rng = random.Random(seed); tr = [d for i in range(2) for d in G.build(seed * 10 + i, 600, "train", G.TRAIN_DOM, hard=(i == 1 and False))]; T = dfT(tr); X, Y = build(T, tr)
        mu, sd = X.mean(0), X.std(0) + 1e-6; Xn = (X - mu) / sd; t0 = time.time(); LR = fit_lr(Xn, Y, seed); t_lr = time.time() - t0; t0 = time.time(); ML = fit_mlp(Xn, Y, seed); t_ml = time.time() - t0
        arms = {"A_tf_rule": lambda keys, C, Xv, tt: [C[k]["tf"] * (len(k.split()) ** .5) for k in keys], "B_tfidf": lambda keys, C, Xv, tt: [C[k]["tf"] * idf(T, k) for k in keys],
                "C_logreg": lambda keys, C, Xv, tt: sc_lr(LR, (Xv - mu) / sd), "D_mlp32": lambda keys, C, Xv, tt: sc_mlp(ML, (Xv - mu) / sd),
                "CTRL_tf_only": lambda keys, C, Xv, tt: [C[k]["tf"] for k in keys], "CTRL_title_only": lambda keys, C, Xv, tt: [1.0 if all(w in tt for w in k.split()) else 0.0 for k in keys]}
        for name, rows in R.items():
            for an, fn in arms.items():
                row = {"seed": seed, "set": name, "arm": an, "f1_at3": evaluate(rows, fn, T)}
                if an == "C_logreg": row["train_s"] = round(t_lr, 2)
                if an == "D_mlp32": row["train_s"] = round(t_ml, 2)
                out["runs"].append(row)
            pm = lambda keys, C, Xv, tt, rows=rows: None
            sc = 0
            for d in rows:
                C, n, tt = cands(d); keys = list(C); P = pool[d["lang"]]; s = [1.0 if k in P else 0.0 for k in keys]; sc += f1(topk(s, keys), d["gold"])
            out["runs"].append({"seed": seed, "set": name, "arm": "CTRL_pool_membership", "f1_at3": round(sc / len(rows), 3)})
    out["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1); print(json.dumps(out, indent=1))
if __name__ == "__main__": main()
