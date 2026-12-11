"""SPA-03A: extended operation library. Operation effects (interpret) are GIVEN; word->operation mapping is LEARNED (EM).
Content lexicon given: dict word -> ('N'|'V', concept)."""
import itertools, random
import numpy as np
OPS = ["ID", "NEG", "PASS", "POSS", "NEC", "ALL", "SOME", "FWD", "REV", "COND", "BEF", "AFT", "CONC"]
CONN = {"FWD", "REV", "COND", "BEF", "AFT", "CONC"}
def kind(lexd, t):
    e = lexd.get(t.lower()); return e[0] if e else "W"
def clause(toks, lexd, ops, idx):
    ns = [i for i in idx if kind(lexd, toks[i]) == "N"]; vs = [i for i in idx if kind(lexd, toks[i]) == "V"]
    if len(ns) != 2 or len(vs) != 1: return None
    neg = ps = False; mod = None; q = {ns[0]: None, ns[1]: None}
    for i in idx:
        o = ops.get(i)
        if o is None or o == "ID": continue
        if o == "NEG": neg = True
        elif o == "PASS": ps = True
        elif o in ("POSS", "NEC"): mod = o
        elif o in ("ALL", "SOME"):
            tgt = i - 1 if (i - 1) in q else ((i + 1) if (i + 1) in q else None)
            if tgt is None: return None
            q[tgt] = o
        else: return None
    a, b = ns; A, B = (b, a) if ps else (a, b)
    return (lexd[toks[vs[0]].lower()][1], lexd[toks[A].lower()][1], lexd[toks[B].lower()][1], int(neg), mod, q[A], q[B])
def interpret(toks, lexd, ops):
    n = len(toks); cps = [i for i in range(n) if ops.get(i) in CONN]
    if not cps: return clause(toks, lexd, ops, list(range(n)))
    if len(cps) > 1: return None
    p = cps[0]; L = clause(toks, lexd, ops, list(range(0, p))); R = clause(toks, lexd, ops, list(range(p + 1, n)))
    if L is None or R is None: return None
    o = ops[p]
    return {"FWD": ("C", "CAUSE", L, R), "REV": ("C", "CAUSE", R, L), "COND": ("C", "COND", L, R), "BEF": ("C", "BEF", L, R), "AFT": ("C", "BEF", R, L), "CONC": ("C", "CONC", L, R)}[o]
def ctx_of(toks, lexd, i):
    nv = sum(1 for t in toks[:i] if kind(lexd, t) == "V"); nn = sum(1 for t in toks[:i] if kind(lexd, t) == "N"); return (min(nv, 2), min(nn, 2))
class OpL3:
    def __init__(self, lexd, eps=.02): self.lexd, self.eps, self.cnt = lexd, eps, {}
    def fnpos(self, toks): return [i for i, t in enumerate(toks) if t.lower() not in self.lexd]
    def p(self, w, c):
        a = self.cnt.get((w, c))
        if a is None: a = self.cnt.get((w, None))
        if a is None: return np.full(len(OPS), 1.0 / len(OPS))
        a = a + .05; return a / a.sum()
    def fit(self, sents, targets, epochs=5):
        for ep in range(epochs):
            new = {}
            for toks, tg in zip(sents, targets):
                fp = self.fnpos(toks)
                if len(fp) > 3: continue
                cs = [ctx_of(toks, self.lexd, i) for i in fp]; ws = [toks[i].lower() for i in fp]; P = [self.p(w, c) for w, c in zip(ws, cs)]
                cand = [[k for k in range(len(OPS)) if ep == 0 or P[j][k] > .03] or list(range(len(OPS))) for j in range(len(fp))]
                combos = []; wts = []
                for a in itertools.product(*cand):
                    pr = 1.0
                    for j, k in enumerate(a): pr *= P[j][k]
                    ok = interpret(toks, self.lexd, {fp[j]: OPS[k] for j, k in enumerate(a)}) == tg
                    combos.append(a); wts.append(pr * (1.0 if ok else self.eps))
                z = sum(wts)
                if z <= 0: continue
                for a, w_ in zip(combos, wts):
                    w_ /= z
                    if w_ < 1e-6: continue
                    for j, k in enumerate(a):
                        for key in ((ws[j], cs[j]), (ws[j], None)): new.setdefault(key, np.zeros(len(OPS)))[k] += w_
            self.cnt = new if new else self.cnt
        return self
    def predict(self, toks):
        fp = self.fnpos(toks); return interpret(toks, self.lexd, {i: OPS[int(np.argmax(self.p(toks[i].lower(), ctx_of(toks, self.lexd, i))))] for i in fp})
    def word_ops(self):
        return {w: OPS[int(np.argmax(a))] for (w, c), a in self.cnt.items() if c is None}
class TagOp(OpL3):
    """token-wise op classifier with FULL token-level operation labels (stronger supervision than OpL)."""
    def fit_gold(self, sents, gold_ops):
        self.cnt = {}
        for toks, go in zip(sents, gold_ops):
            for i in self.fnpos(toks):
                for key in ((toks[i].lower(), ctx_of(toks, self.lexd, i)), (toks[i].lower(), None)): self.cnt.setdefault(key, np.zeros(len(OPS)))[OPS.index(go[i])] += 1
        return self
CV = ["b", "d", "f", "g", "k", "l", "m", "n", "p", "r", "s", "t", "v", "z"]; VW = ["a", "e", "i", "o", "u"]
def _word(rng, used):
    while True:
        w = "".join(rng.choice(CV) + rng.choice(VW) for _ in range(rng.choice([2, 3])))
        if w not in used: used.add(w); return w
class Lang3:
    FW = ["neg", "pass", "poss", "nec", "all", "some", "fwd", "rev", "cond", "bef", "aft", "conc", "q"]
    def __init__(self, seed):
        r = random.Random(seed); used = set(); self.nouns = [_word(r, used) for _ in range(6)]; self.verbs = [_word(r, used) for _ in range(4)]
        self.w = {k: _word(r, used) for k in self.FW}
        self.pos = {k: r.choice(["pre", "post"]) for k in ("neg", "pass", "mod", "quant")}; self.order = r.sample(["pass", "neg", "mod"], 3)
        self.lexd = {w: ("N", f"n{i}") for i, w in enumerate(self.nouns)}; self.lexd.update({w: ("V", f"v{i}") for i, w in enumerate(self.verbs)})
        self.truth = {self.w["neg"]: "NEG", self.w["pass"]: "PASS", self.w["poss"]: "POSS", self.w["nec"]: "NEC", self.w["all"]: "ALL", self.w["some"]: "SOME", self.w["fwd"]: "FWD", self.w["rev"]: "REV", self.w["cond"]: "COND", self.w["bef"]: "BEF", self.w["aft"]: "AFT", self.w["conc"]: "CONC", self.w["q"]: "ID"}
        self.nw = {c: w for w, (k, c) in self.lexd.items()}
    def clause(self, rng, neg=0, ps=0, mod=None, q1=None, q2=None):
        i, j = rng.sample(range(6), 2); A, B = f"n{i}", f"n{j}"; V = f"v{rng.randrange(4)}"
        s1, s2 = (B, A) if ps else (A, B)           # surface order
        g1 = [self.nw[s1]]; g2 = [self.nw[s2]]
        if q1: qw = self.w[q1.lower()]; g1 = [qw] + g1 if self.pos["quant"] == "pre" else g1 + [qw]
        if q2: qw = self.w[q2.lower()]; g2 = [qw] + g2 if self.pos["quant"] == "pre" else g2 + [qw]
        flags = {"pass": ps, "neg": neg, "mod": bool(mod)}; words = {"pass": self.w["pass"], "neg": self.w["neg"], "mod": self.w[mod.lower()] if mod else None}
        pre = [words[k] for k in self.order if flags[k] and self.pos[k] == "pre"]; post = [words[k] for k in self.order if flags[k] and self.pos[k] == "post"]
        toks = g1 + pre + [self.nw[V]] + g2 + post
        qm = {s1: q1, s2: q2}
        m = (V, A, B, int(bool(neg)), mod, qm[A], qm[B])
        return toks, m
    def sentence(self, rng, typ, id_noise=.15):
        """typ: ('c', kw) clause with kwargs | ('k', kind, kw1, kw2) connective"""
        if typ[0] == "c": toks, m = self.clause(rng, **typ[1])
        else:
            L = self.clause(rng, **typ[2]); R = self.clause(rng, **typ[3]); c = typ[1]; toks = L[0] + [self.w[c.lower()]] + R[0]
            m = {"FWD": ("C", "CAUSE", L[1], R[1]), "REV": ("C", "CAUSE", R[1], L[1]), "COND": ("C", "COND", L[1], R[1]), "BEF": ("C", "BEF", L[1], R[1]), "AFT": ("C", "BEF", R[1], L[1]), "CONC": ("C", "CONC", L[1], R[1])}[c]
        def gold(tk): return {i: self.truth[t] for i, t in enumerate(tk) if t in self.truth}
        if rng.random() < id_noise:
            for _ in range(10):
                k = rng.randrange(len(toks) + 1); t2 = toks[:k] + [self.w["q"]] + toks[k:]
                if interpret(t2, self.lexd, gold(t2)) == m: toks = t2; break
        go = gold(toks); assert interpret(toks, self.lexd, go) == m, (toks, m)
        return toks, [go.get(i) for i in range(len(toks))], m
KW = {"act": {}, "neg": {"neg": 1}, "pass": {"ps": 1}, "poss": {"mod": "POSS"}, "nec": {"mod": "NEC"}, "qall": {"q1": "ALL"}, "qsome": {"q2": "SOME"}}
def typ_spec(name, rng=None):
    if name in KW: return ("c", dict(KW[name]))
    if name == "negpass": return ("c", {"neg": 1, "ps": 1})
    p = name.split("_")
    if p[0] == "c":                       # c_<kind>[_np|_mq]
        kd = p[1].upper(); extra = {}
        if len(p) > 2 and p[2] == "np": extra = rng.choice([{"neg": 1}, {"ps": 1}])
        if len(p) > 2 and p[2] == "mq": extra = rng.choice([{"mod": "POSS"}, {"mod": "NEC"}, {"q1": "ALL"}, {"q2": "SOME"}])
        return ("k", kd, extra, {})
    a = {"poss": {"mod": "POSS"}, "nec": {"mod": "NEC"}, "qall": {"q1": "ALL"}, "qsome": {"q2": "SOME"}}[p[0]]; b = {"neg": {"neg": 1}, "pass": {"ps": 1}}[p[1]]
    return ("c", {**a, **b})
TRAIN_T = ["act", "neg", "pass", "poss", "nec", "qall", "qsome", "c_fwd", "c_rev", "c_cond", "c_bef", "c_aft", "c_conc"]
KINDS = ["fwd", "rev", "cond", "bef", "aft", "conc"]
TEST_T = {"seen": TRAIN_T, "U1": ["negpass"], "U2": ["poss_neg", "poss_pass", "nec_neg", "nec_pass"], "U3": ["qall_neg", "qall_pass", "qsome_neg", "qsome_pass"], "U4": [f"c_{k}_np" for k in KINDS], "U5": [f"c_{k}_mq" for k in KINDS]}
def make(lang, seed, n, types):
    rng = random.Random(seed); out = []
    for i in range(n):
        t = types[i % len(types)]; toks, go, m = lang.sentence(rng, typ_spec(t, rng)); out.append({"toks": toks, "ops": go, "meaning": m, "type": t})
    return out
