"""SPA-03B: hypothesis-and-experiment discovery of an unknown connective semantics (truth-table over 2 binary world features)."""
import math, random, itertools
CELLS = [(1, 1), (1, 0), (0, 1), (0, 0)]
HYP = [frozenset(c for i, c in enumerate(CELLS) if m >> i & 1) for m in range(1, 16)]
KNOWN = {"CONJ": frozenset([(1, 1)]), "IFF": frozenset([(1, 1), (0, 0)])}
UNK = {"IMPL": frozenset([(1, 1), (0, 1), (0, 0)]), "CONV": frozenset([(1, 1), (1, 0), (0, 0)]), "EXCL": frozenset([(1, 0), (0, 1), (0, 0)]), "OR": frozenset([(1, 1), (1, 0), (0, 1)]), "XOR": frozenset([(1, 0), (0, 1)])}
NOISE = .04; ETA = .10
class World:
    def __init__(self, S, pP, pQ, manP, manQ): self.S, self.pP, self.pQ, self.manP, self.manQ = S, pP, pQ, manP, manQ
    def w(self, c): return (self.pP if c[0] else 1 - self.pP) * (self.pQ if c[1] else 1 - self.pQ)
    def _pick(self, rng, cs):
        cs = sorted(cs); ws = [self.w(c) for c in cs]; return rng.choices(cs, ws)[0]
    def passive(self, rng):
        c = self._pick(rng, self.S); return ("S", tuple(b ^ (rng.random() < NOISE) for b in c))
    def legal(self):
        L = []
        if self.manP and self.manQ: L += [("J", v, u) for v, u in CELLS]
        if self.manP: L += [("P", 0), ("P", 1)]
        if self.manQ: L += [("Q", 0), ("Q", 1)]
        return L
    def do(self, rng, q):
        if q[0] == "J": r = (q[1], q[2]) in self.S; return ("J", q[1], q[2], bool(r ^ (rng.random() < NOISE)))
        ax = 0 if q[0] == "P" else 1; al = [c for c in self.S if c[ax] == q[1]]
        if not al: out = "BLOCK"
        else: c = self._pick(rng, al); out = c[1 - ax]
        if rng.random() < NOISE: out = rng.choice([0, 1, "BLOCK"])
        return (q[0], q[1], out)
def loglik(S, obs):
    c = {x: 0 for x in S}; n = 0; ll = 0.0
    for o in obs:
        if o[0] == "S":
            s = o[1]; p = ETA / 4
            if s in S: p += (1 - ETA) * (c[s] + 1) / (n + len(S)); c[s] += 1; n += 1
            ll += math.log(p)
        elif o[0] == "J":
            feas = (o[1], o[2]) in S; ll += math.log((1 - ETA) if o[3] == feas else ETA)
        else:
            ax = 0 if o[0] == "P" else 1; al = [x for x in S if x[ax] == o[1]]
            if o[2] == "BLOCK": ll += math.log((1 - ETA) if not al else ETA / 3)
            else:
                cell = (o[1], o[2]) if ax == 0 else (o[2], o[1]); p = ETA / 3
                if cell in S: p += (1 - ETA) * (c[cell] + 1) / sum(c[x] + 1 for x in al); c[cell] += 1
                ll += math.log(p)
    return ll
def posterior(obs):
    ll = [loglik(S, obs) for S in HYP]; m = max(ll); e = [math.exp(x - m) for x in ll]; z = sum(e); return [x / z for x in e]
def ent(p): return -sum(x * math.log(x) for x in p if x > 0)
def outcomes(q):
    return [True, False] if q[0] == "J" else [0, 1, "BLOCK"]
def eig(obs, q):
    post = posterior(obs); H0 = ent(post); tot = 0.0; base = [loglik(S, obs) for S in HYP]
    for o in outcomes(q):
        ob = ("J", q[1], q[2], o) if q[0] == "J" else (q[0], q[1], o)
        new = [loglik(S, obs + [ob]) for S in HYP]; pj = [post[i] * math.exp(new[i] - base[i]) for i in range(15)]; po = sum(pj)
        if po > 0: tot += po * (H0 - ent([x / po for x in pj]))
    return tot
def decide(obs, thr=.90):
    post = posterior(obs); i = max(range(15), key=lambda j: post[j]); S = HYP[i]
    if post[i] < thr: return "ABSTAIN", S, post[i]
    return ("KNOWN" if S in KNOWN.values() else "NEW"), S, post[i]
def collect(world, rng, policy, budget=18, n_pass=12, stop=.95):
    """policy: active|passive|random. Returns obs list, #passive, #interventions."""
    obs = []; npas = nint = 0
    while len(obs) < budget:
        if policy == "passive" or len(obs) < n_pass or not world.legal(): obs.append(world.passive(rng)); npas += 1
        else:
            L = world.legal()
            q = rng.choice(L) if policy == "random" else max(L, key=lambda x: (eig(obs, x), -L.index(x)))
            obs.append(world.do(rng, q)); nint += 1
        if len(obs) >= 6 and max(posterior(obs)) >= stop: break
    return obs, npas, nint
def sym_decide(obs):
    must = set(); ban = set()
    for o in obs:
        if o[0] == "S": must.add(o[1])
        elif o[0] == "J": (must if o[3] else ban).add((o[1], o[2]))
        else:
            ax = 0 if o[0] == "P" else 1
            if o[2] == "BLOCK": ban.update(c for c in CELLS if c[ax] == o[1])
            else: must.add((o[1], o[2]) if ax == 0 else (o[2], o[1]))
    cons = [S for S in HYP if must <= S and not (ban & S)]
    S = min(cons, key=lambda s: (len(s), HYP.index(s))) if cons else frozenset(must) or HYP[0]
    return ("KNOWN" if S in KNOWN.values() else "NEW"), S, 1.0
def opl_fixed_decide(obs):
    best = max(KNOWN.values(), key=lambda S: loglik(S, obs)); return "KNOWN", best, 1.0
def confirm(world, S, rng, n=6):
    """6 queries in a fresh instance (same rule/manipulability, new marginals). Returns (#mispredictions, #interventions)."""
    w2 = World(world.S, rng.uniform(.1, .9) if world.pP > .05 else world.pP, rng.uniform(.1, .9), world.manP, world.manQ); bad = 0; ni = 0
    if world.manP and world.manQ: qs = [("J", v, u) for v, u in CELLS] + [("J",) + rng.choice(CELLS) for _ in range(n - 4)]
    elif world.manP: qs = [("P", (i + 1) % 2) for i in range(n)]
    elif world.manQ: qs = [("Q", (i + 1) % 2) for i in range(n)]
    else: qs = None
    if qs is None:
        for _ in range(n): bad += w2.passive(rng)[1] not in S
        return bad, 0
    for q in qs:
        o = w2.do(rng, q); ni += 1
        if q[0] == "J": bad += (o[3] != ((q[1], q[2]) in S))
        else:
            ax = 0 if q[0] == "P" else 1; al = [c for c in S if c[ax] == q[1]]
            if o[2] == "BLOCK": bad += bool(al)
            else: cell = (o[1], o[2]) if ax == 0 else (o[2], o[1]); bad += cell not in S
    return bad, ni
def heldout(S_hat, S_true, rng, n=40): return sum((CELLS[i % 4] in S_hat) == (CELLS[i % 4] in S_true) for i in range(n)) / n
