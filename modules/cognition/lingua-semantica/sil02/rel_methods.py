"""SIL-02A strategies S1..S4 for 5-class relation classification. numpy only."""
import re, numpy as np
from rel_gen import CLASSES
STOP = set("the a an of in as for to and that was were is did it this by at on with from its their total und zwar im jahr hat war ist als von zu den dem des ein eine was betrifft insgesamt der die das es".split())
NEG = {"not", "never", "no", "nicht", "nie", "kein", "keine", "n't"}; CAUS_L = {"because", "since", "weil", "denn"}   # cause on the right
ENT = re.compile(r"([A-Z][a-z]+) (?:Ltd|AG|Corp|GmbH)")
def toks(s): return re.findall(r"[\wäöüß']+", s.lower())
def split_caus(s):
    t = toks(s)
    for i, w in enumerate(t):
        if w in CAUS_L and 0 < i < len(t) - 1: return t[:i], t[i + 1:]
    return None
def cont(t): return {w for w in t if w not in STOP and w not in NEG and w not in CAUS_L and not w.isdigit()}
def jac(x, y): return len(x & y) / len(x | y) if (x | y) else 1.0
def nums(t): return {w for w in t if w.isdigit() and not (1890 <= int(w) <= 2110)}
def years(t): return {w for w in t if w.isdigit() and 1890 <= int(w) <= 2110}
def feats(a, b):
    ta, tb = toks(a), toks(b); ca, cb = cont(ta), cont(tb); ea, eb = set(ENT.findall(a)), set(ENT.findall(b)); na, nb = sum(w in NEG for w in ta), sum(w in NEG for w in tb)
    sa, sb = split_caus(a), split_caus(b); swap = 0.0; both = 0.0
    if sa and sb:
        both = 1.0; L1, R1, L2, R2 = cont(sa[0]), cont(sa[1]), cont(sb[0]), cont(sb[1]); swap = jac(L1, R2) * jac(R1, L2) - jac(L1, L2) * jac(R1, R2)
    ent = 1.0 if (ea and ea == eb) else (0.0 if (ea and eb) else 0.5)
    return np.array([float(a == b), jac(set(ta), set(tb)), jac(ca, cb), min(len(ca - cb), 4) / 4, min(len(cb - ca), 4) / 4, float((na > 0) != (nb > 0)), float(nums(ta) != nums(tb)), float(years(ta) != years(tb)), swap, both, ent, abs(len(ta) - len(tb)) / (1 + len(ta) + len(tb))])
FN = ["eq", "jac_all", "jac_cont", "onlyA", "onlyB", "neg_diff", "num_diff", "year_diff", "causal_swap", "causal_both", "entity", "len_diff"]
def softmax(Z): Z = Z - Z.max(1, keepdims=True); E = np.exp(Z); return E / E.sum(1, keepdims=True)
class LR:
    def __init__(self, ep=300, lr=0.3, l2=1e-3): self.ep, self.lr, self.l2 = ep, lr, l2
    def fit(self, X, y, seed=0):
        rng = np.random.default_rng(seed); self.mu, self.sd = X.mean(0), X.std(0) + 1e-6; Z = (X - self.mu) / self.sd; self.W = rng.normal(0, .01, (Z.shape[1], 5)); self.b = np.zeros(5); Y = np.eye(5)[y]
        for e in range(self.ep): P = softmax(Z @ self.W + self.b); G = (P - Y) / len(Z); self.W -= self.lr * (Z.T @ G + self.l2 * self.W); self.b -= self.lr * G.sum(0)
        return self
    def proba(self, X): return softmax(((X - self.mu) / self.sd) @ self.W + self.b)
H = 4096
def hfeat(a, b):
    ta, tb = toks(a), toks(b); v = np.zeros(H + 3); ca, cb = {w for w in ta if not w.isdigit()}, {w for w in tb if not w.isdigit()}
    for w in ca - cb: v[hash("A" + w) % H] += 1
    for w in cb - ca: v[hash("B" + w) % H] += 1
    v[H] = float(a == b); v[H + 1] = jac(set(ta), set(tb)); v[H + 2] = float(set(ta) == set(tb)); return v
class S1:   # jaccard rule on all tokens, never predicts contradiction
    name = "S1"
    def fit(self, pairs, seed=0):
        F = [(feats(p["a"], p["b"])[:2], CLASSES.index(p["cls"])) for p in pairs]; best = (-1, .9, .5)
        for t1 in np.arange(.5, 1.0, .05):
            for t2 in np.arange(.1, t1, .05):
                acc = np.mean([self._p(f, t1, t2) == y for f, y in F])
                if acc > best[0]: best = (acc, t1, t2)
        _, self.t1, self.t2 = best; return self
    def _p(self, f, t1, t2): return 0 if f[0] == 1 else 1 if f[1] >= t1 else 2 if f[1] >= t2 else 4
    def predict(self, pairs): return [self._p(feats(p["a"], p["b"])[:2], self.t1, self.t2) for p in pairs]
class S2:   # lexical LR on hashed differing-token identities
    name = "S2"
    def fit(self, pairs, seed=0): self.m = LR(ep=200).fit(np.array([hfeat(p["a"], p["b"]) for p in pairs]), np.array([CLASSES.index(p["cls"]) for p in pairs]), seed); return self
    def predict(self, pairs): return list(self.m.proba(np.array([hfeat(p["a"], p["b"]) for p in pairs])).argmax(1))
class S3:   # relational LR (wording-independent slot features)
    name = "S3"
    def fit(self, pairs, seed=0): self.m = LR().fit(np.array([feats(p["a"], p["b"]) for p in pairs]), np.array([CLASSES.index(p["cls"]) for p in pairs]), seed); return self
    def predict(self, pairs): return list(self.m.proba(np.array([feats(p["a"], p["b"]) for p in pairs])).argmax(1))
class S4:   # hand-written relational rule (no training)
    name = "S4"
    def fit(self, pairs, seed=0): return self
    def one(self, a, b):
        f = dict(zip(FN, feats(a, b)))
        if f["eq"]: return 0
        if f["entity"] == 0.0 or (f["entity"] == 0.5 and f["jac_cont"] < .5): return 4
        if f["causal_both"] and f["causal_swap"] > 0: return 3
        if f["neg_diff"]: return 3
        if f["num_diff"] and f["onlyA"] + f["onlyB"] == 0: return 3
        if f["year_diff"]: return 2
        if f["onlyA"] + f["onlyB"] == 0: return 1
        return 2
    def predict(self, pairs): return [self.one(p["a"], p["b"]) for p in pairs]
ALL = [S1, S2, S3, S4]
