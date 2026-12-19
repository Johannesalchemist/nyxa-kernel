"""SPA-06 runner: large budgets, exact incremental likelihood. usage: python spa06_run.py SEED"""
import sys, os, json, math, random, time, resource
HERE = os.path.dirname(os.path.abspath(__file__))
for d in ("..", "../spa05", "../spa04", "../spa03"): sys.path.insert(0, os.path.join(HERE, d))
sys.path.insert(0, HERE)
import disc
from disc import *
import spa04_run as S4, spa04b_run as B4, spa05_run as S5
from harness import Harness
FULL = S4.FULL; rs = S5.rs; CLASSES = S5.CLASSES; H1C = {"iv": "NR", "W1": "NR", "iii": "NS", "W6": "NS", "W7": "OOS"}
def d_step(S, c, n, o):
    """Mirror of disc.loglik single step: returns (dll, cell_to_increment or None, n_increment)."""
    if o[0] == "S":
        s = o[1]; p = ETA / 4
        if s in S: p += (1 - ETA) * (c[s] + 1) / (n + len(S)); return math.log(p), s, 1
        return math.log(p), None, 0
    if o[0] == "J": return math.log((1 - ETA) if o[3] == ((o[1], o[2]) in S) else ETA), None, 0
    ax = 0 if o[0] == "P" else 1; al = [x for x in S if x[ax] == o[1]]
    if o[2] == "BLOCK": return math.log((1 - ETA) if not al else ETA / 3), None, 0
    cell = (o[1], o[2]) if ax == 0 else (o[2], o[1]); p = ETA / 3
    if cell in S: p += (1 - ETA) * (c[cell] + 1) / sum(c[x] + 1 for x in al); return math.log(p), cell, 0
    return math.log(p), None, 0
class Bank:
    def __init__(self): self.c = [{x: 0 for x in S} for S in HYP]; self.n = [0] * 15; self.ll = [0.0] * 15
    def push(self, o):
        for i, S in enumerate(HYP):
            dll, cell, inc = d_step(S, self.c[i], self.n[i], o); self.ll[i] += dll
            if cell is not None: self.c[i][cell] += 1
            self.n[i] += inc
    def dlls(self, o): return [d_step(S, self.c[i], self.n[i], o)[0] for i, S in enumerate(HYP)]
def post_of(ll): m = max(ll); e = [math.exp(x - m) for x in ll]; z = sum(e); return [x / z for x in e]
def eig_bank(bank, L):
    post = post_of(bank.ll); H0 = ent(post); out = []
    for q in L:
        tot = 0.0
        for o in outcomes(q):
            ob = ("J", q[1], q[2], o) if q[0] == "J" else (q[0], q[1], o); d = bank.dlls(ob); pj = [post[i] * math.exp(d[i]) for i in range(15)]; po = sum(pj)
            if po > 0: tot += po * (H0 - ent([x / po for x in pj]))
        out.append(tot)
    return out
class Switch6(B4.Switch):
    def __init__(self, *a, at=9): super().__init__(*a); self.at = at
    def _cur(self): return B4.IMPL if self.n < self.at else B4.EXCL
def traj6(cls, seed, i, N, block=12, at=None):
    r = rs("w5", seed, cls, i); disc.NOISE = .10 if cls == "W5" else .04; W, dup = S5.make_world(cls, r)
    if cls == "W7": W = Switch6(B4.IMPL, W.pP, W.pQ, True, True, at=(at if at is not None else max(9, N // 4)))
    rng = rs("t5", seed, cls, i); L = W.legal(); npas = round(2 * N / 3); obs, org, emax, pidx, eigs = [], [], {}, [], None
    bank = Bank(); fbank = Bank(); seen = set(); ll_raw, ll_f, nf = {}, {}, {}; first = 6 if block == 1 else block
    for t in range(N):
        if dup and pidx and rng.random() < .5: j = rng.choice(pidx); obs.append(obs[j]); org.append(org[j] if dup == "a" else None); pidx.append(len(obs) - 1)
        elif t < npas or not L: obs.append(W.passive(rng)); org.append(f"o{t}"); pidx.append(len(obs) - 1)
        else: q = L[max(range(len(L)), key=lambda k: (eigs[k], -k))] if eigs else rng.choice(L); obs.append(W.do(rng, q)); org.append(f"o{t}")
        bank.push(obs[-1]); g = org[-1]
        if g is not None and g not in seen: seen.add(g); fbank.push(obs[-1]); nf[len(obs)] = None
        n = len(obs)
        if (n % block == 0 or block == 1) and n >= first:
            ll_raw[n] = list(bank.ll); ll_f[n] = list(fbank.ll)
            if L: eigs = eig_bank(bank, L); emax[n] = max(eigs)
    disc.NOISE = .04; return {"world": W, "obs": obs, "org": org, "emax": emax, "manip": bool(L), "cls": cls, "ll_raw": ll_raw, "ll_f": ll_f}
def eqv6(obs, delta, manP, manQ, strict=True):
    if not S5.eqv(obs, delta): return False
    if strict and (manP or manQ):
        ok = False
        for ax, man in ((0, manP), (1, manQ)):
            if man:
                g = {v: [o[2] for o in obs if o[0] == ("P", "Q")[ax] and o[1] == v and o[2] != "BLOCK"] for v in (0, 1)}; ok = ok or (len(g[0]) >= 3 and len(g[1]) >= 3)
        if not ok: return False
    return True
def cp_bf6(obs, grid=24):
    n = len(obs)
    if n < 8: return 0.0
    st = S5.lse([loglik(S, obs) for S in HYP]) - math.log(15); ks = list(range(4, n - 3))
    if grid and len(ks) > grid: ks = [ks[round(j * (len(ks) - 1) / (grid - 1))] for j in range(grid)]
    cp = S5.lse([S5.lse([loglik(S, obs[:k]) for S in HYP]) + S5.lse([loglik(S, obs[k:]) for S in HYP]) for k in ks]) - 2 * math.log(15) - math.log(len(ks)); return cp - st
def arm_obs(arm, T, n): return S5.filt(T["obs"][:n], T["org"][:n]) if arm in ("D", "F") else T["obs"][:n]
def arm_ll(arm, T, n): return T["ll_f" if arm in ("D", "F") else "ll_raw"][n]
def stop_n6(arm, T, delta, N, strict=True, first=12):
    W = T["world"]
    for n in sorted(T["ll_raw"]):
        if n < first: continue
        o = arm_obs(arm, T, n); post = post_of(arm_ll(arm, T, n)); i = max(range(15), key=lambda j: post[j]); pm, S = post[i], HYP[i]; base = all(v >= 2 for v in S4.counts(o).values()) or pm >= .95; em = T["emax"].get(n)
        if arm in ("A", "C", "D") and base: return n
        if arm in ("B", "F") and (eqv6(o, delta, W.manP, W.manQ, strict) or (pm >= .95 and S != FULL)): return n
        if arm == "E" and ((em is not None and n >= 12 and em < .02) or (em is None and base)): return n
        if arm == "F" and em is not None and n >= 12 and em < .02: return n
    return N
def decide6(arm, T, n, delta, rng, strict=True, grid=24):
    W = T["world"]; o = arm_obs(arm, T, n); post = post_of(arm_ll(arm, T, n)); i = max(range(15), key=lambda j: post[j]); pm, S = post[i], HYP[i]
    nr = eqv6(o, delta, W.manP, W.manQ, strict) if arm in ("B", "F") else all(v >= 2 for v in S4.counts(o).values()); via_eq = nr and arm in ("B", "F")
    if nr: dec, Sh = "NO_RELATION", FULL
    elif not T["manip"]: dec, Sh = "UNIDENTIFIABLE", None
    elif pm >= .9 and S != FULL: dec, Sh = ("KNOWN" if S in KNOWN.values() else "NEW"), S
    else: dec, Sh = "UNKNOWN", None
    if dec in ("NEW", "KNOWN", "NO_RELATION"):
        if arm == "A" and len(o) >= 8 and B4.half_dev(o, S) > 4.0: dec, Sh = "OUT_OF_SPACE", None
        elif arm in ("C", "F") and cp_bf6(o, grid) > 3.0: dec, Sh = "OUT_OF_SPACE", None
    if dec in ("NEW", "KNOWN"):
        bad, _ = confirm(W, Sh, rng)
        if bad > 1: dec, Sh = "UNKNOWN", None
    return dec, Sh, via_eq
def run_cell6(arm, T, delta, N, seed, i, strict=True, grid=24, first=12):
    cls = T["cls"]; t0 = time.process_time(); n = stop_n6(arm, T, delta, N, strict, first); disc.NOISE = .10 if cls == "W5" else .04
    dec, S, via_eq = decide6(arm, T, n, delta, rs("c5", seed, cls, i, arm, N, delta), strict, grid); disc.NOISE = .04; cpu = time.process_time() - t0
    claim = dec in ("NEW", "KNOWN"); nr = dec == "NO_RELATION"; truth = T["world"].S if cls not in ("W7", "W3", "W4") else None
    if cls in ("i", "ii", "W5", "W8a", "W8b"): fa = (claim and S != truth) or nr; ok = claim and S == truth
    elif cls == "W2": fa = nr or (claim and S != B4.IMPL); ok = claim and S == B4.IMPL
    elif cls == "W3": fa = claim or (nr and not via_eq); ok = (dec in ("UNKNOWN", "UNIDENTIFIABLE")) or (nr and via_eq)
    elif cls == "W4": fa = claim or nr; ok = dec in ("UNKNOWN", "UNIDENTIFIABLE", "OUT_OF_SPACE")
    elif cls == "W7": fa = claim or nr; ok = dec == "OUT_OF_SPACE"
    elif cls in ("iii", "W6"): fa = claim or nr; ok = dec in ("UNKNOWN", "UNIDENTIFIABLE")
    else: fa = claim; ok = nr
    return {"arm": arm, "cls": cls, "ep": i, "N": N, "delta": delta, "n_used": n, "budget_end": n == N, "decision": dec, "false_assert": bool(fa), "ok": bool(ok), "cpu_s": round(cpu, 3)}
def main(seed):
    H = Harness(os.path.join(HERE, "evidence_spa06", f"seed{seed}"), f"spa06_s{seed}", timeout=20000)
    plans = [(1152, 8, "ABCDEF"), (144, 4, "AF"), (576, 4, "AF"), (2304, 4, "AF")]
    for N, E, arms in plans:
        key = f"N{N}"
        if H.done(key): continue
        H.start_unit(key); part = []; tcpu = 0.0
        for cls in CLASSES:
            for i in range(E):
                t0 = time.process_time(); T = traj6(cls, seed, i, N); tc = time.process_time() - t0
                for arm in arms:
                    for delta in ((.05, .1, .2) if (N == 1152 and arm in ("B", "F")) else (.1,)): part.append(dict(run_cell6(arm, T, delta, N, seed, i), seed=seed, traj_cpu_s=round(tc, 3)))
        H.save_unit(key, {"rec": part, "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)}); print("seed", seed, "N", N, "done", flush=True)
    H.stop()
if __name__ == "__main__": main(int(sys.argv[1]))
