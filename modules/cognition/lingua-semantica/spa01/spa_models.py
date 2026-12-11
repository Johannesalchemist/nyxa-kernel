"""SPA-01 arms. B1 bag-of-concepts cosine | B2 order tagger | B3 rule parser | B4 word-feature tagger | B4c = B4 + symbolic assembler | B5 abstraction tagger + assembler."""
import zlib, numpy as np
from spa_gen import lex, NEGW
TAGS = ["O", "AG", "PA", "V", "NEG"]; TI = {t: i for i, t in enumerate(TAGS)}; H = 1 << 15
def hid(s): return zlib.crc32(s.encode()) % (H - 1) + 1
def cls_of(toks): return [(lex(t) or ("W", None))[0] for t in toks]
def ranks(cls):
    r, k = [], 0
    for c in cls:
        if c == "N": r.append(k); k += 1
        else: r.append(-1)
    return r
def f_b2(toks):
    cl = cls_of(toks); rk = ranks(cl); out = []
    for i, t in enumerate(toks): out.append([hid("c=" + cl[i]), hid(f"r={rk[i]}"), hid("w=" + t.lower()) if cl[i] == "W" else 0, hid(f"c={cl[i]}|r={rk[i]}")])
    return out
def f_b4(toks):
    cl = cls_of(toks); rk = ranks(cl); L = [t.lower() for t in toks]; out = []; g = lambda j: L[j] if 0 <= j < len(L) else "<pad>"
    for i, t in enumerate(L): out.append([hid("c=" + cl[i]), hid(f"r={rk[i]}"), hid("w=" + t), hid("p1=" + g(i - 1)), hid("n1=" + g(i + 1)), hid("p2=" + g(i - 2)), hid("n2=" + g(i + 2)), hid("sfx=" + t[-3:]), hid("pos=" + str(min(i, 9))), hid(f"w={t}|p1={g(i-1)}")])
    return out
def f_b5(toks):
    cl = cls_of(toks); rk = ranks(cl); A = ["<N>" if c == "N" else "<V>" if c == "V" else t.lower() for c, t in zip(cl, toks)]; g = lambda j: A[j] if 0 <= j < len(A) else "<pad>"; vi = cl.index("V") if "V" in cl else -1; out = []
    for i, a in enumerate(A):
        rel = "none" if vi < 0 else ("before" if i < vi else "after" if i > vi else "at"); nb = sum(c == "N" for c in cl[:i])
        out.append([hid("a=" + a), hid("p1=" + g(i - 1)), hid("n1=" + g(i + 1)), hid("p2=" + g(i - 2)), hid("n2=" + g(i + 2)), hid(f"r={rk[i]}"), hid("vrel=" + rel), hid(f"a={a}|vrel={rel}|r={rk[i]}"), hid(f"p1={g(i-1)}|a={a}"), hid(f"a={a}|n1={g(i+1)}"), hid(f"nb={nb}|a={a}"), hid(f"p2={g(i-2)}|p1={g(i-1)}|a={a}")])
    return out
class Tagger:
    def __init__(self, feat, epochs=250, lr=1.5, l2=1e-5): self.feat, self.epochs, self.lr, self.l2 = feat, epochs, lr, l2
    def _idx(self, sents):
        rows = [f for s in sents for f in self.feat(s)]; F = max(len(r) for r in rows); return np.array([r + [0] * (F - len(r)) for r in rows])
    def fit(self, sents, tags, seed=0):
        idx = self._idx(sents); y = np.array([TI[t] for ts in tags for t in ts]); Y = np.eye(5)[y]; self.W = np.zeros((H, 5)); n = len(y)
        for e in range(self.epochs):
            Z = self.W[idx].sum(1); Z -= Z.max(1, keepdims=True); P = np.exp(Z); P /= P.sum(1, keepdims=True); G = (P - Y) / n; dW = np.zeros_like(self.W)
            for f in range(idx.shape[1]): np.add.at(dW, idx[:, f], G)
            dW[0] = 0; self.W -= self.lr * (dW + self.l2 * self.W)
        return self
    def probs(self, sent):
        Z = self.W[np.array([f + [0] * (len(self.feat(sent)[0]) - len(f)) for f in self.feat(sent)])].sum(1); Z = Z - Z.max(1, keepdims=True); P = np.exp(Z); return P / P.sum(1, keepdims=True)
def structure(toks, P, constrained):
    cl = cls_of(toks); E = [i for i, c in enumerate(cl) if c == "N"]; Vs = [i for i, c in enumerate(cl) if c == "V"]; v = lex(toks[Vs[0]])[1] if Vs else None
    if Vs and len(Vs) > 1: v = lex(toks[max(Vs, key=lambda i: P[i, 3])])[1]
    neg = int(any(P[i].argmax() == 4 for i in range(len(toks)) if cl[i] == "W"))
    if len(E) != 2: return (v, None, None, neg)
    if constrained:
        a = np.log(P[E[0], 1] + 1e-9) + np.log(P[E[1], 2] + 1e-9); b = np.log(P[E[1], 1] + 1e-9) + np.log(P[E[0], 2] + 1e-9); ag, pa = (E[0], E[1]) if a >= b else (E[1], E[0])
    else:
        ags = [i for i in E if P[i].argmax() == 1]; pas = [i for i in E if P[i].argmax() == 2]; ag = ags[0] if len(ags) == 1 else None; pa = pas[0] if len(pas) == 1 else None
    c = lambda i: None if i is None else lex(toks[i])[1]; return (v, c(ag), c(pa), neg)
def rule_parser(toks):          # B3: author rules for train + hold constructions (NOT the probe constructions)
    L = [t.lower() for t in toks]; cl = cls_of(toks); E = [i for i, c in enumerate(cl) if c == "N"]; Vs = [i for i, c in enumerate(cl) if c == "V"]; v = lex(toks[Vs[0]])[1] if Vs else None
    if len(E) != 2: return (v, None, None, 0)
    neg = int(any(t in NEGW for t in L)); de = "wird" in L or any(t in ("der", "die", "das", "den", "vom") for t in L) and "the" not in L and "is" not in L
    passive = ("by" in L) or ("wird" in L); e1, e2 = E
    if "wird" in L or "by" in L: ag, pa = e2, e1
    elif L[e1 - 1] == "den": ag, pa = e2, e1               # OVS
    else: ag, pa = e1, e2
    c = lambda i: lex(toks[i])[1]; return (v, c(ag), c(pa), neg)
def b1_equal(t1, t2, tau=.99):
    bag = lambda ts: {k: 1 for k in [lex(t)[1] for t in ts if lex(t)]}; a, b = bag(t1), bag(t2); ka, kb = set(a), set(b); return int(len(ka & kb) / np.sqrt(len(ka) * len(kb)) >= tau)
