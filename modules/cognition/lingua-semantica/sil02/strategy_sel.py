"""SIL-02B/D strategy selectors. Observable context only (computed from the item pair text, never from family/label/subtype)."""
import copy, random
import numpy as np
from rel_methods import feats, toks, cont, NEG
def shift_vocab(tr): return {w for p in tr for t in (p["a"], p["b"]) for w in cont(toks(t))}
def item_ctx(p, vocab):
    f = feats(p["a"], p["b"]); tk = toks(p["a"]) + toks(p["b"]); c = [w for w in cont(tk)]; shift = float(np.mean([w not in vocab for w in c])) if c else 0.0
    return np.array([1.0 if p["lang"] == "de" else 0.0, f[1], f[3], f[4], float(any(w in NEG for w in tk)), f[6], f[7], f[0], min(1.0, shift * 3)])
class Bandit:        # tabular contextual eps-greedy
    def __init__(self, nS, seed): self.nS, self.t, self.rng = nS, {}, random.Random(seed)
    def key(self, x): return (int(x[0]), 0 if x[8] < .1 else 1 if x[8] < .5 else 2, int(x[7]), min(3, int(round((x[2] + x[3]) * 4))), int(x[5]), int(x[6]))
    def vals(self, x): a = self.t.get(self.key(x)); return np.array([(a[0][s] + .5) / (a[1][s] + 1) for s in range(self.nS)]) if a else np.full(self.nS, .5)
    def choose(self, x, step, explore, eps):
        v = self.vals(x); s = self.rng.randrange(self.nS) if explore and self.rng.random() < eps else int(np.argmax(v)); return s, float(v[s])
    def update(self, x, s, r, harm): a = self.t.setdefault(self.key(x), [np.zeros(self.nS), np.zeros(self.nS)]); a[0][s] += r; a[1][s] += 1
class RelMem:        # relational strategy memory: kernel-kNN over experiences (features, strategy, utility, error class, provenance, time) with recency decay
    def __init__(self, nS, seed, err=True, decay=True, shuffle=False, randfeat=False, h=.3, hl=1500, k0=1.0, lam=.25, cap=20000):
        self.nS, self.err, self.decay, self.shuffle, self.randfeat, self.h, self.hl, self.k0, self.lam = nS, err, decay, shuffle, randfeat, h, hl, k0, lam
        self.X = np.zeros((cap, 9)); self.S = np.zeros(cap, int); self.U = np.zeros(cap); self.T = np.zeros(cap); self.n = 0; self.rng = random.Random(seed); self.nrng = np.random.default_rng(seed); self.prov = []; self.rsum = 0.0; self.rn = 0
    def vals(self, x, step):
        if self.randfeat: x = self.nrng.random(9)
        if self.n == 0: return np.full(self.nS, .5), np.zeros(self.nS)
        n = self.n; w = np.exp(-((self.X[:n] - x) ** 2).sum(1) / (2 * self.h ** 2))
        if self.decay: w = w * 0.5 ** ((step - self.T[:n]) / self.hl)
        sw = np.bincount(self.S[:n], weights=w * self.U[:n], minlength=self.nS); ws = np.bincount(self.S[:n], weights=w, minlength=self.nS); return (sw + self.k0 * .5) / (ws + self.k0), ws
    def choose(self, x, step, explore, eps):
        v, ws = self.vals(x, step)
        if explore and self.rng.random() < eps: s = self.rng.randrange(self.nS)
        else: s = int(np.argmax(v + (.08 / np.sqrt(ws + 1) if explore else 0)))
        return s, float(v[s])
    def update(self, x, s, r, harm, phase=""):
        u = r - (self.lam * harm if self.err else 0.0)
        if self.shuffle: u = float(self.rng.random() < (self.rsum / self.rn if self.rn else .5))    # uninformative content: reward independent of context/strategy
        self.rsum += r; self.rn += 1; i = self.n; self.X[i] = self.nrng.random(9) if self.randfeat else x; self.S[i] = s; self.U[i] = u; self.T[i] = getattr(self, "_t", 0); self.n += 1; self.prov.append(phase)
    def set_time(self, t): self._t = t
def ece(p, r, bins=10):
    p, r = np.array(p), np.array(r); e = 0.0
    for b in range(bins):
        m = (p >= b / bins) & (p < (b + 1) / bins + (1e-9 if b == bins - 1 else 0))
        if m.any(): e += m.mean() * abs(p[m].mean() - r[m].mean())
    return float(e)
def evaluate(L, T, step):
    n = len(T["R"]); ch = np.zeros(n, int); pv = np.zeros(n)
    for i in range(n): ch[i], pv[i] = L.choose(T["ctx"][i], step, False, 0.0)
    r = T["R"][np.arange(n), ch].astype(float); return r, pv, ch
def run_stream(TB, phases, best_fixed, seed, H, cost, eps=.10):
    nS = TB[phases[0]]["R"].shape[1]; L = {"bandit": Bandit(nS, seed + 1), "relmem": RelMem(nS, seed + 2), "rm_noErr": RelMem(nS, seed + 3, err=False), "rm_noDecay": RelMem(nS, seed + 4, decay=False), "rm_shuffle": RelMem(nS, seed + 5, shuffle=True), "rm_randfeat": RelMem(nS, seed + 6, randfeat=True)}
    cost = np.array(cost); step = 0; S = {"phase_prequential": {}, "chosen": {}, "cum_cost_us": {k: 0.0 for k in L}, "after_phase": {}, "adapt_steps": {}}; frozen = None
    for ph in phases:
        T = TB[ph]; n = len(T["R"]); pre = {k: [] for k in L}; ch = {k: np.zeros(nS) for k in L}
        for i in range(n):
            x = T["ctx"][i]; step += 1
            for k, l in L.items():
                if hasattr(l, "set_time"): l.set_time(step)
                s, _ = l.choose(x, step, True, eps); r = float(T["R"][i, s]); l.update(x, s, r, float(T["Hm"][i, s])) if not hasattr(l, "set_time") else l.update(x, s, r, float(T["Hm"][i, s]), ph)
                pre[k].append(r); ch[k][s] += 1; S["cum_cost_us"][k] += cost[s]
            if i % 100 == 0: H.check()
        S["phase_prequential"][ph] = {k: round(float(np.mean(v)), 4) for k, v in pre.items()}; S["chosen"][ph] = {k: (v / v.sum()).round(3).tolist() for k, v in ch.items()}
        if ph in ("P1", "P2"):
            S["adapt_steps"][ph] = {}
            for k in ("bandit", "relmem"):
                v = np.array(pre[k]); tgt = .9 * v[-200:].mean(); roll = np.convolve(v, np.ones(50) / 50, "valid"); hit = np.where(roll >= tgt)[0]; S["adapt_steps"][ph][k] = int(hit[0]) + 50 if len(hit) else None
        ev = {}
        for k, l in L.items():
            r, _, _ = evaluate(l, TB["old_test"], step); ev[k] = {"old_test_acc": round(float(r.mean()), 4)}
        S["after_phase"][ph] = ev
        if ph == "P0": frozen = copy.deepcopy(L["relmem"]); frozen_bandit = copy.deepcopy(L["bandit"])
    F = TB["final"]; n = len(F["R"]); items = {}; acc = {}; cal = {}
    for k, l in L.items(): r, pv, c = evaluate(l, F, step); items[k] = r.astype(int).tolist(); acc[k] = round(float(r.mean()), 4); cal[k] = {"ece": round(ece(pv, r), 4), "brier": round(float(np.mean((pv - r) ** 2)), 4), "mean_pred": round(float(pv.mean()), 3)}
    r, pv, c = evaluate(frozen, F, step); items["frozen_after_P0"] = r.astype(int).tolist(); acc["frozen_after_P0"] = round(float(r.mean()), 4); cal["frozen_after_P0"] = {"ece": round(ece(pv, r), 4), "brier": round(float(np.mean((pv - r) ** 2)), 4), "mean_pred": round(float(pv.mean()), 3)}
    r0, _, _ = evaluate(frozen, TB["old_test"], step); acc["frozen_old_test"] = round(float(r0.mean()), 4)
    Rm = F["R"]; items["oracle"] = Rm.max(1).astype(int).tolist(); items["random"] = [round(float(x), 4) for x in Rm.mean(1)]; items["fixed_best"] = Rm[:, best_fixed].astype(int).tolist()
    for s in range(nS): items[f"fixed_{s}"] = Rm[:, s].astype(int).tolist()
    acc.update({"oracle": round(float(Rm.max(1).mean()), 4), "random": round(float(Rm.mean()), 4), "fixed_best": round(float(Rm[:, best_fixed].mean()), 4)})
    S["final_acc"] = acc; S["final_calibration"] = cal
    S["forgetting"] = {k: round(S["after_phase"]["P3"][k]["old_test_acc"] - S["after_phase"]["P0"][k]["old_test_acc"], 4) for k in L}
    S["memory_size"] = {k: getattr(l, "n", len(getattr(l, "t", {}))) for k, l in L.items()}
    return {"summary": S, "items": items}
