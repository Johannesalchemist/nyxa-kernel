"""TAG baseline: token tagger on word identity/context (SPA-01 B4c-style, tags extended by FWD/REV), constrained clause assembler."""
import zlib, numpy as np
TAGS = ["O", "AG", "PA", "V", "NEG", "FWD", "REV"]; TI = {t: i for i, t in enumerate(TAGS)}; H = 1 << 14
def hid(s): return zlib.crc32(s.encode()) % (H - 1) + 1
def feats(toks, lexd, variant="a"):
    L = [t.lower() for t in toks]; cl = [(lexd.get(t) or ("W",))[0] for t in L]; rk = []; k = 0
    for c in cl:
        if c == "N": rk.append(k); k += 1
        else: rk.append(-1)
    g = lambda j: L[j] if 0 <= j < len(L) else "<pad>"; out = []
    if variant == "sp01":
        for i, t in enumerate(L): out.append([hid("c=" + cl[i]), hid(f"r={rk[i]}"), hid("w=" + t), hid("p1=" + g(i - 1)), hid("n1=" + g(i + 1)), hid("p2=" + g(i - 2)), hid("n2=" + g(i + 2)), hid("sfx=" + t[-3:]), hid("pos=" + str(min(i, 9))), hid(f"w={t}|p1={g(i-1)}")])
        return out
    for i, t in enumerate(L): out.append([hid("c=" + cl[i]), hid(f"r={rk[i]}"), hid("w=" + t), hid("p1=" + g(i - 1)), hid("n1=" + g(i + 1)), hid("p2=" + g(i - 2)), hid("n2=" + g(i + 2)), hid("pos=" + str(min(i, 11))), hid(f"w={t}|p1={g(i-1)}"), hid(f"w={t}|n1={g(i+1)}")])
    return out
class Tag:
    def __init__(self, lexd, epochs=250, lr=1.5, variant="a"): self.lexd, self.epochs, self.lr, self.variant = lexd, epochs, lr, variant
    def fit(self, sents, tags):
        idx = np.array([f for s in sents for f in feats(s, self.lexd, self.variant)]); y = np.array([TI[t] for ts in tags for t in ts]); Y = np.eye(len(TAGS))[y]; self.W = np.zeros((H, len(TAGS))); n = len(y)
        for e in range(self.epochs):
            Z = self.W[idx].sum(1); Z -= Z.max(1, keepdims=True); P = np.exp(Z); P /= P.sum(1, keepdims=True); G = (P - Y) / n; dW = np.zeros_like(self.W)
            for f in range(idx.shape[1]): np.add.at(dW, idx[:, f], G)
            dW[0] = 0; self.W -= self.lr * dW
        return self
    def probs(self, toks): Z = self.W[np.array(feats(toks, self.lexd, self.variant))].sum(1); Z = Z - Z.max(1, keepdims=True); P = np.exp(Z); return P / P.sum(1, keepdims=True)
    def _clause(self, toks, P, lo, hi):
        ix = range(lo, hi); N = [i for i in ix if (self.lexd.get(toks[i].lower()) or ("W",))[0] == "N"]; V = [i for i in ix if (self.lexd.get(toks[i].lower()) or ("W",))[0] == "V"]
        if len(N) != 2 or len(V) != 1: return None
        a = np.log(P[N[0], 1] + 1e-9) + np.log(P[N[1], 2] + 1e-9); b = np.log(P[N[1], 1] + 1e-9) + np.log(P[N[0], 2] + 1e-9); ag, pa = (N[0], N[1]) if a >= b else (N[1], N[0])
        neg = int(any(P[i].argmax() == 4 for i in ix if (self.lexd.get(toks[i].lower()) or ("W",))[0] == "W")); c = lambda i: self.lexd[toks[i].lower()][1]; return (c(V[0]), c(ag), c(pa), neg)
    def predict(self, toks):
        P = self.probs(toks); W = [i for i, t in enumerate(toks) if t.lower() not in self.lexd]; cand = [i for i in W if P[i, 5] + P[i, 6] > .5]
        if not cand: return self._clause(toks, P, 0, len(toks))
        p = max(cand, key=lambda i: P[i, 5] + P[i, 6]); L = self._clause(toks, P, 0, p); R = self._clause(toks, P, p + 1, len(toks))
        if L is None or R is None: return None
        return ("C", L, R) if P[p, 5] >= P[p, 6] else ("C", R, L)
