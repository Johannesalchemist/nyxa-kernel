"""SPA-05 runner. usage: python spa05_run.py SEED   (one process per seed; evidence in evidence_spa05/seed{n}/)"""
import sys, os, json, math, random, zlib, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "spa04")); sys.path.insert(0, os.path.join(HERE, "..", "spa03"))
import disc
from disc import *
import spa04_run as S4, spa04b_run as B4
from harness import Harness
rs = S4.rs; FULL = S4.FULL
CLASSES = ["i", "ii", "iii", "iv", "W1", "W2", "W3", "W4", "W5", "W6", "W7", "W8a", "W8b"]
def lse(xs): m = max(xs); return m + math.log(sum(math.exp(x - m) for x in xs))
def eig_all(obs, L):
    ll = [loglik(S, obs) for S in HYP]; m = max(ll); e = [math.exp(x - m) for x in ll]; z = sum(e); post = [x / z for x in e]; H0 = ent(post); out = []
    for q in L:
        tot = 0.0
        for o in outcomes(q):
            ob = ("J", q[1], q[2], o) if q[0] == "J" else (q[0], q[1], o); pj = [post[i] * math.exp(loglik(HYP[i], obs + [ob]) - ll[i]) for i in range(15)]; po = sum(pj)
            if po > 0: tot += po * (H0 - ent([x / po for x in pj]))
        out.append(tot)
    return out
def make_world(cls, r):
    manP, manQ = r.random() < .7, r.random() < .7; pP, pQ = r.uniform(.1, .9), r.uniform(.1, .9); known = list(KNOWN.values()); unk = list(UNK.values())
    if cls == "i": return World(r.choice(known), pP, pQ, manP, manQ), None
    if cls in ("ii", "W8a", "W8b", "W5"):
        while not (manP or manQ): manP, manQ = r.random() < .7, r.random() < .7
        S = r.choice(unk if cls != "W5" else unk + known); return World(S, pP, pQ, manP, manQ), (cls[2:] if cls.startswith("W8") else None)
    if cls == "iii": return World(r.choice(unk), .03, pQ, False, False), None
    if cls in ("iv", "W1"): return World(FULL, pP, pQ, manP, manQ), None
    if cls == "W2": return B4.Weak(B4.IMPL, pP, pQ, manP, manQ), None
    if cls == "W3": return B4.Spurious(FULL, .5, .5, True, True), None
    if cls == "W4": return B4.Cond(B4.IMPL, pP, pQ, manP, manQ), None
    if cls == "W6": return World(r.choice(unk), .5, .03, True, False), None
    if cls == "W7": return B4.Switch(B4.IMPL, pP, pQ, True, True), None
def traj(cls, seed, i, N):
    r = rs("w5", seed, cls, i); disc.NOISE = .10 if cls == "W5" else .04; W, dup = make_world(cls, r); rng = rs("t5", seed, cls, i); L = W.legal(); npas = round(2 * N / 3)
    obs, org, emax, passive_idx, eigs = [], [], {}, [], None
    for t in range(N):
        if dup and passive_idx and rng.random() < .5: j = rng.choice(passive_idx); obs.append(obs[j]); org.append(org[j] if dup == "a" else None); passive_idx.append(len(obs) - 1)
        elif t < npas or not L: obs.append(W.passive(rng)); org.append(f"o{t}"); passive_idx.append(len(obs) - 1)
        else: q = L[max(range(len(L)), key=lambda k: (eigs[k], -k))] if eigs else rng.choice(L); obs.append(W.do(rng, q)); org.append(f"o{t}")
        if len(obs) >= 6 and L: eigs = eig_all(obs, L); emax[len(obs)] = max(eigs)
    disc.NOISE = .04; return {"world": W, "obs": obs, "org": org, "emax": emax, "manip": bool(L), "cls": cls}
def filt(obs, org):
    seen, out = set(), []
    for o, g in zip(obs, org):
        if g is None or g in seen: continue
        seen.add(g); out.append(o)
    return out
def eqv(obs, delta):
    pas = [o[1] for o in obs if o[0] == "S"]; n = len(pas)
    if n < 6 or any(sum(1 for o in obs if o[0] == "S" and o[1] == c) + sum(1 for o in obs if o[0] == "J" and (o[1], o[2]) == c and o[3]) + sum(1 for o in obs if o[0] in ("P", "Q") and o[2] != "BLOCK" and ((o[1], o[2]) if o[0] == "P" else (o[2], o[1])) == c) < 1 for c in CELLS): return False
    pc = {c: sum(1 for x in pas if x == c) / n for c in CELLS}; pp = sum(c[0] * v for c, v in pc.items()); pq = sum(c[1] * v for c, v in pc.items())
    rho = max(abs(pc[c] - (pp if c[0] else 1 - pp) * (pq if c[1] else 1 - pq)) for c in CELLS); se = max(math.sqrt(v * (1 - v) / n) for v in pc.values())
    if rho + 1.645 * se > delta: return False
    for ax in (0, 1):
        g = {v: [o[2] for o in obs if o[0] == ("P", "Q")[ax] and o[1] == v and o[2] != "BLOCK"] for v in (0, 1)}
        if len(g[0]) >= 3 and len(g[1]) >= 3:
            p1, p0 = sum(g[1]) / len(g[1]), sum(g[0]) / len(g[0]); se2 = math.sqrt(p1 * (1 - p1) / len(g[1]) + p0 * (1 - p0) / len(g[0]))
            if abs(p1 - p0) + 1.645 * se2 > delta: return False
    for c in CELLS:
        js = [o[3] for o in obs if o[0] == "J" and (o[1], o[2]) == c]
        if len(js) >= 2 and sum(js) / len(js) < .75: return False
    return True
def cp_bf(obs):
    n = len(obs)
    if n < 8: return 0.0
    st = lse([loglik(S, obs) for S in HYP]) - math.log(15); ks = list(range(4, n - 3)); cp = lse([lse([loglik(S, obs[:k]) for S in HYP]) + lse([loglik(S, obs[k:]) for S in HYP]) for k in ks]) - 2 * math.log(15) - math.log(len(ks))
    return cp - st
def arm_obs(arm, T, n): return filt(T["obs"][:n], T["org"][:n]) if arm in ("D", "F") else T["obs"][:n]
def stop_n(arm, T, delta, N):
    for n in range(6, N + 1):
        o = arm_obs(arm, T, n); c = S4.counts(o); post = posterior(o); i = max(range(15), key=lambda j: post[j]); pm, S = post[i], HYP[i]; base = all(v >= 2 for v in c.values()) or pm >= .95
        em = T["emax"].get(n)
        if arm in ("A", "C", "D") and base: return n
        if arm in ("B", "F") and (eqv(o, delta) or (pm >= .95 and S != FULL)): return n
        if arm == "E" and ((em is not None and n >= 12 and em < .02) or (em is None and base)): return n
        if arm == "F" and em is not None and n >= 12 and em < .02: return n
    return N
def decide(arm, T, n, delta, rng):
    o = arm_obs(arm, T, n); c = S4.counts(o); post = posterior(o); i = max(range(15), key=lambda j: post[j]); pm, S = post[i], HYP[i]; via_eq = False
    nr = eqv(o, delta) if arm in ("B", "F") else all(v >= 2 for v in c.values()); via_eq = nr and arm in ("B", "F")
    if nr: dec, Sh = "NO_RELATION", FULL
    elif not T["manip"]: dec, Sh = "UNIDENTIFIABLE", None
    elif pm >= .9 and S != FULL: dec, Sh = ("KNOWN" if S in KNOWN.values() else "NEW"), S
    else: dec, Sh = "UNKNOWN", None
    if dec in ("NEW", "KNOWN", "NO_RELATION"):
        if arm == "A" and len(o) >= 8 and B4.half_dev(o, S) > 4.0: dec, Sh = "OUT_OF_SPACE", None
        elif arm in ("C", "F") and cp_bf(o) > 3.0: dec, Sh = "OUT_OF_SPACE", None
    if dec in ("NEW", "KNOWN"):
        bad, _ = confirm(T["world"], Sh, rng)
        if bad > 1: dec, Sh = "UNKNOWN", None
    return dec, Sh, via_eq
def truth_S(T): return T["world"].S
def run_cell(arm, T, delta, N, seed, i):
    cls = T["cls"]; n = stop_n(arm, T, delta, N); disc.NOISE = .10 if cls == "W5" else .04; dec, S, via_eq = decide(arm, T, n, delta, rs("c5", seed, cls, i, arm, N, delta)); disc.NOISE = .04
    claim = dec in ("NEW", "KNOWN"); nr = dec == "NO_RELATION"; truth = T["world"].S if cls not in ("W7", "W3", "W4") else None
    if cls in ("i", "ii", "W5", "W8a", "W8b"): fa = (claim and S != truth) or nr; ok = claim and S == truth
    elif cls == "W2": fa = nr or (claim and S != B4.IMPL); ok = claim and S == B4.IMPL
    elif cls == "W3": fa = claim or (nr and not via_eq); ok = (dec in ("UNKNOWN", "UNIDENTIFIABLE")) or (nr and via_eq)
    elif cls in ("W4",): fa = claim or nr; ok = dec in ("UNKNOWN", "UNIDENTIFIABLE", "OUT_OF_SPACE")
    elif cls == "W7": fa = claim or nr; ok = dec == "OUT_OF_SPACE"
    elif cls in ("iii", "W6"): fa = claim or nr; ok = dec in ("UNKNOWN", "UNIDENTIFIABLE")
    else: fa = claim; ok = nr          # iv, W1
    return {"arm": arm, "cls": cls, "ep": i, "N": N, "delta": delta, "n_used": n, "decision": dec, "false_assert": bool(fa), "ok": bool(ok)}
def main(seed):
    H = Harness(os.path.join(HERE, "evidence_spa05", f"seed{seed}"), f"spa05_s{seed}", timeout=7000); rec = []
    plans = [(36, 12, ["A", "B", "C", "D", "E", "F"], (.1,)), (18, 12, ["A", "F"], (.1,)), (72, 4, ["A", "F"], (.1,))]
    for N, E, arms, _ in plans:
        key = f"N{N}"
        if H.done(key): rec += H.load_unit(key)["rec"]; continue
        H.start_unit(key); part = []
        for cls in CLASSES:
            for i in range(E):
                T = traj(cls, seed, i, N)
                for arm in arms:
                    for delta in ((.05, .1, .2) if (N == 36 and arm in ("B", "F")) else (.1,)): part.append(dict(run_cell(arm, T, delta, N, seed, i), seed=seed))
        H.save_unit(key, {"rec": part}); rec += part; print("seed", seed, "N", N, "done", flush=True)
    H.stop()
if __name__ == "__main__": main(int(sys.argv[1]))
