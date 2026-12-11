"""SPA-02 Operation Learner (OpL). Learns P(operation | function element, context) by EM; the operation library (ID,NEG,PASS,FWD,REV) and its effect on structures
(interpret) is GIVEN; the word->operation mapping is NOT. Content lexicon is given (dict word -> ('N'|'V', concept))."""
import itertools, zlib
import numpy as np
OPS = ["ID", "NEG", "PASS", "FWD", "REV"]
def ctx_of(toks, lexd, i):
    nv = sum(1 for t in toks[:i] if (lexd.get(t.lower()) or ("W",))[0] == "V"); nn = sum(1 for t in toks[:i] if (lexd.get(t.lower()) or ("W",))[0] == "N"); return (min(nv, 2), min(nn, 2))
def clause(toks, lexd, ops, off):
    ns = [lexd[t.lower()][1] for t in toks if (lexd.get(t.lower()) or ("W",))[0] == "N"]; vs = [lexd[t.lower()][1] for t in toks if (lexd.get(t.lower()) or ("W",))[0] == "V"]
    if len(ns) != 2 or len(vs) != 1: return None
    o = [ops.get(off + j) for j in range(len(toks))]; neg = int("NEG" in o); ps = "PASS" in o
    if "FWD" in o or "REV" in o: return None
    return (vs[0], ns[1] if ps else ns[0], ns[0] if ps else ns[1], neg)
def interpret(toks, lexd, ops):
    cp = [i for i in range(len(toks)) if ops.get(i) in ("FWD", "REV")]
    if not cp: return clause(toks, lexd, ops, 0)
    p = cp[0]; L = clause(toks[:p], lexd, ops, 0); R = clause(toks[p + 1:], lexd, ops, p + 1)
    if L is None or R is None: return None
    return ("C", L, R) if ops[p] == "FWD" else ("C", R, L)
def obs_of(m):         # world observation of a meaning (many-to-one: negation hides roles)
    ev = lambda s: ("E", s[0], frozenset((s[1], s[2])), None if s[3] else (s[1], s[2]), not s[3])
    return ("T", ev(m[1]), ev(m[2])) if m and m[0] == "C" else (ev(m) if m else None)
class OpL:
    def __init__(self, lexd, ops=OPS, eps=.02): self.lexd, self.ops, self.eps, self.cnt = lexd, list(ops), eps, {}
    def fnpos(self, toks): return [i for i, t in enumerate(toks) if t.lower() not in self.lexd]
    def p(self, w, c):
        a = self.cnt.get((w, c))
        if a is None: a = self.cnt.get((w, None))
        if a is None: return np.full(len(self.ops), 1.0 / len(self.ops))
        a = a + .05; return a / a.sum()
    def fit(self, sents, targets, compat, epochs=6, keep=False):
        old = self.cnt
        for ep in range(epochs):
            new = {}
            for toks, tg in zip(sents, targets):
                fp = self.fnpos(toks)
                if len(fp) > 6: continue
                cs = [ctx_of(toks, self.lexd, i) for i in fp]; ws = [toks[i].lower() for i in fp]; P = [self.p(w, c) for w, c in zip(ws, cs)]; combos = []; wts = []
                for a in itertools.product(range(len(self.ops)), repeat=len(fp)):
                    pr = 1.0
                    for j, k in enumerate(a): pr *= P[j][k]
                    ok = compat(interpret(toks, self.lexd, {fp[j]: self.ops[k] for j, k in enumerate(a)}), tg); combos.append(a); wts.append(pr * (1.0 if ok else self.eps))
                z = sum(wts)
                if z <= 0: continue
                for a, w_ in zip(combos, wts):
                    w_ /= z
                    if w_ < 1e-6: continue
                    for j, k in enumerate(a):
                        for key in ((ws[j], cs[j]), (ws[j], None)): new.setdefault(key, np.zeros(len(self.ops)))[k] += w_
            self.cnt = new if new else self.cnt
        if keep:
            for k, v in old.items(): self.cnt[k] = self.cnt[k] + v if k in self.cnt else v
        return self
    def predict(self, toks):
        fp = self.fnpos(toks); ops = {i: self.ops[int(np.argmax(self.p(toks[i].lower(), ctx_of(toks, self.lexd, i))))] for i in fp}; return interpret(toks, self.lexd, ops)
    def table(self):
        return {f"{w}|{c}": (self.ops[int(np.argmax(a))], round(float(a.max() / a.sum()), 2), round(float(a.sum()), 1)) for (w, c), a in self.cnt.items() if c is not None}
    def copy(self):
        o = OpL(self.lexd, self.ops, self.eps); o.cnt = {k: v.copy() for k, v in self.cnt.items()}; return o
