"""SPA-02 micro-language generator (per-episode random words/positions) + world observations."""
import random
from opl import obs_of
CV = ["b", "d", "f", "g", "k", "l", "m", "n", "p", "r", "s", "t", "v", "z"]; VW = ["a", "e", "i", "o", "u"]
def word(rng, used): 
    while True:
        w = "".join(rng.choice(CV) + rng.choice(VW) for _ in range(rng.choice([2, 3])))
        if w not in used: used.add(w); return w
class Lang:
    def __init__(self, seed):
        r = random.Random(seed); used = set(); self.nouns = [word(r, used) for _ in range(6)]; self.verbs = [word(r, used) for _ in range(4)]
        self.w = {k: word(r, used) for k in ("neg", "pass", "fwd", "rev", "q")}; self.neg_pos = r.choice(["pre", "post"]); self.pass_pos = r.choice(["pre", "post"]); self.rng = r
        self.lexd = {w: ("N", f"n{i}") for i, w in enumerate(self.nouns)}; self.lexd.update({w: ("V", f"v{i}") for i, w in enumerate(self.verbs)})
        self.truth = {self.w["neg"]: "NEG", self.w["pass"]: "PASS", self.w["fwd"]: "FWD", self.w["rev"]: "REV", self.w["q"]: "ID"}
    def clause(self, rng, neg, ps, A=None, B=None, V=None):
        i, j = rng.sample(range(6), 2); A = A or f"n{i}"; B = B or f"n{j}"; V = V or f"v{rng.randrange(4)}"; nw = {c: w for w, (k, c) in self.lexd.items()}
        base = [nw[B], nw[V], nw[A]] if ps else [nw[A], nw[V], nw[B]]; pre, post = [], []
        if ps: (pre if self.pass_pos == "pre" else post).append(self.w["pass"])
        if neg: (pre if self.neg_pos == "pre" else post).append(self.w["neg"])
        toks = base[:1] + pre + base[1:] + post if False else [base[0]] + pre + [base[1]] + [base[2]] + post
        # tags per token
        tags = ["PA" if ps else "AG"] + ["NEG" if t == self.w["neg"] else "O" for t in pre] + ["V", "AG" if ps else "PA"] + ["NEG" if t == self.w["neg"] else "O" for t in post]
        return toks, tags, (V, A, B, int(bool(neg)))
    def sentence(self, rng, typ):
        """typ in act|neg|pass|negpass|conn_aa|conn_neg|conn_pass|conn_np"""
        if typ.startswith("conn"):
            kinds = {"conn_aa": [(0, 0), (0, 0)], "conn_neg": [(1, 0), (0, 0)], "conn_pass": [(0, 1), (0, 0)], "conn_np": [(1, 1), (0, 0)]}[typ]; kinds = kinds[:]; rng.shuffle(kinds) if typ != "conn_aa" else None
            L = self.clause(rng, *kinds[0]); R = self.clause(rng, *kinds[1]); fwd = rng.random() < .5; c = self.w["fwd"] if fwd else self.w["rev"]
            toks = L[0] + [c] + R[0]; tags = L[1] + ["FWD" if fwd else "REV"] + R[1]; m = ("C", L[2], R[2]) if fwd else ("C", R[2], L[2])
        else:
            neg, ps = {"act": (0, 0), "neg": (1, 0), "pass": (0, 1), "negpass": (1, 1)}[typ]; toks, tags, m = self.clause(rng, neg, ps)
        if rng.random() < .3: k = rng.randrange(len(toks) + 1); toks = toks[:k] + [self.w["q"]] + toks[k:]; tags = tags[:k] + ["O"] + tags[k:]
        return toks, tags, m
TRAIN_T = ["act", "neg", "pass", "conn_aa"]; TEST_T = {"seen": ["act", "neg", "pass", "conn_aa"], "C1_negpass": ["negpass"], "C2_conn_clause": ["conn_neg", "conn_pass"], "C3_conn_negpass": ["conn_np"]}
def make(lang, seed, n, types):
    rng = random.Random(seed); out = []
    for i in range(n):
        t = types[i % len(types)]; toks, tags, m = lang.sentence(rng, t); out.append({"toks": toks, "tags": tags, "meaning": m, "type": t})
    return out
def mi_voice_obs(lang, seed, n=4000):
    import math, collections; rng = random.Random(seed); c = collections.Counter()
    for _ in range(n):
        ps = rng.random() < .5; toks, tags, m = lang.clause(rng, 0, ps); o = obs_of(m); c[(int(ps), int(o[3][0] < o[3][1]))] += 1
    N = sum(c.values()); pv = collections.Counter(); po = collections.Counter()
    for (a, b), v in c.items(): pv[a] += v; po[b] += v
    return sum(v / N * math.log2((v / N) / ((pv[a] / N) * (po[b] / N))) for (a, b), v in c.items())
