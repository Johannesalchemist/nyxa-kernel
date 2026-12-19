"""SIL-01 arms (all CPU, numpy). F1 relational dedup | F2 contrastive invariance training | F3 adaptive error memory (strategy x condition) | F4 combination.
Data/budget fairness: F2 sees orig+paraphrase+distractor rows; baseline D_big sees the same NUMBER of rows from original-wording docs only; D_aug sees the same rows without the invariance term (ablation)."""
import re, math, random, json
import numpy as np
import kp_gen as G, sil01 as S, nano04_kp as K, nano04_kp_e as E
def sig(z): return 1 / (1 + np.exp(-np.clip(z, -30, 30)))
# ---------- F1: relational (signature) deduplication ----------
def dedup(text, lang, thr=0.8):
    st = set(G.S[lang]); kept = []; sigs = []
    for s in S.sents(text):
        g = frozenset(w for w in K.toks(s) if w not in st)
        if g and any(len(g & h) / max(1, len(g | h)) >= thr for h in sigs): continue
        kept.append(s); sigs.append(g)
    return " ".join(kept)
def redundancy(text, lang):
    ss = S.sents(text); return 1 - len(S.sents(dedup(text, lang))) / max(1, len(ss))
# ---------- prepared docs ----------
def prep(d, T, dd=False):
    t = dedup(d["text"], d["lang"]) if dd else d["text"]; q = {"text": t, "lang": d["lang"]}; C, n, tt = K.cands(q); keys = list(C)
    X = np.array([K.fvec(T, k, C[k], n, tt) for k in keys]) if keys else np.zeros((0, K.H + 5)); return {"d": q, "C": C, "keys": keys, "X": X, "gold": d["gold"]}
# ---------- F2: contrastive invariance MLP ----------
def fit_mlp_inv(Xrows, Y, pairs, mu, sd, seed, ep=40, lr=0.1, hid=32, lam=1.0):
    rng = np.random.default_rng(seed); X = (Xrows - mu) / sd; W1 = rng.normal(0, .3, (X.shape[1], hid)); b1 = np.zeros(hid); W2 = rng.normal(0, .3, hid); b2 = 0.0; pos = max(1.0, (1 - Y.mean()) / max(Y.mean(), 1e-6)); P = np.array(pairs) if len(pairs) else np.zeros((0, 2), int)
    def fwd(Z): h = np.tanh(Z @ W1 + b1); return h, h @ W2 + b2
    for e in range(ep):
        ix = rng.permutation(len(X)); eta = lr / (1 + .1 * e)
        for s in range(0, len(ix), 256):
            j = ix[s:s + 256]; h = np.tanh(X[j] @ W1 + b1); p = sig(h @ W2 + b2); g = (p - Y[j]) * np.where(Y[j] > 0, pos ** .5, 1.0) / len(j); gh = np.outer(g, W2) * (1 - h ** 2)
            gW2 = h.T @ g; gb2 = g.sum(); gW1 = X[j].T @ gh; gb1 = gh.sum(0)
            if lam > 0 and len(P):
                q = P[rng.integers(0, len(P), 128)]; ho, so = fwd(X[q[:, 0]]); hv, sv = fwd(X[q[:, 1]]); dlt = (so - sv) * 2 * lam / len(q)        # invariance: candidate scores equal across variants
                for hh, Z, sgn in ((ho, X[q[:, 0]], 1.0), (hv, X[q[:, 1]], -1.0)):
                    gs = sgn * dlt; gh2 = np.outer(gs, W2) * (1 - hh ** 2); gW2 = gW2 + hh.T @ gs; gb2 += gs.sum(); gW1 = gW1 + Z.T @ gh2; gb1 = gb1 + gh2.sum(0)
            W2 -= eta * gW2; b2 -= eta * gb2; W1 -= eta * gW1; b1 -= eta * gb1
    return {"W1": W1, "b1": b1, "W2": W2, "b2": b2, "mu": mu, "sd": sd}
def sc(M, X): return np.tanh(((X - M["mu"]) / M["sd"]) @ M["W1"] + M["b1"]) @ M["W2"] + M["b2"]
# ---------- strategies on a prepared doc ----------
def s_A(p, M): return K.topk([p["C"][k]["tf"] * len(k.split()) ** .5 for k in p["keys"]], p["keys"]) if p["keys"] else []
def s_D(p, M): return K.topk(sc(M["D"], p["X"]), p["keys"]) if p["keys"] else []
def s_F2(p, M): return K.topk(sc(M["F2"], p["X"]), p["keys"]) if p["keys"] else []
def s_E(p, M): keys, s = E.scoreE(p["d"]); return K.topk(s, keys) if keys else []
STRATS = {"A": s_A, "D": s_D, "F2": s_F2, "E": s_E}
# ---------- F3: relational error memory over (strategy, condition) ----------
def cond(text, lang, vocab):
    st = set(G.S[lang]); tk = [w for w in K.toks(text) if w not in st]; shift = sum(w not in vocab for w in tk) / max(1, len(tk)); red = redundancy(text, lang)
    cue = any(m in text.lower() for m in E.CENTRAL[lang] + E.PERIPH[lang])
    return (lang, "lo" if shift < .03 else "mid" if shift < .10 else "hi", "dup" if red >= .1 else "uniq", "cue" if cue else "nocue")
class Memory:
    def __init__(self, strategies, prior=0.35, eps=0.15, seed=0): self.st = {}; self.S = list(strategies); self.prior = prior; self.eps = eps; self.rng = random.Random(seed); self.log = []
    def mean(self, s, c): a = self.st.get((s, c)); return (a[0] + self.prior * 2) / (a[1] + 2) if a else self.prior
    def choose(self, c, explore=False):
        if explore and self.rng.random() < self.eps: return self.rng.choice(self.S)
        return max(self.S, key=lambda s: (self.mean(s, c), s))
    def update(self, c, outcomes):
        for s, f in outcomes.items(): a = self.st.setdefault((s, c), [0.0, 0]); a[0] += f; a[1] += 1
    def table(self): return {f"{s}|{'/'.join(c)}": [round(a[0] / a[1], 3), a[1]] for (s, c), a in sorted(self.st.items()) if a[1] >= 3}
