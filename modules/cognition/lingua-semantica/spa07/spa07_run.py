"""SPA-07 runner. usage: python spa07_run.py SEED"""
import sys, os, math, time, resource
HERE = os.path.dirname(os.path.abspath(__file__))
for d in ("..", "../spa06", "../spa05", "../spa04", "../spa03"): sys.path.insert(0, os.path.join(HERE, d))
sys.path.insert(0, HERE)
import disc
from disc import *
import spa04_run as S4, spa04b_run as B4, spa05_run as S5, spa06_run as S6
from spa06_run import traj6, post_of, eqv6, cp_bf6, rs, CLASSES
from harness import Harness
FULL = S4.FULL
CRIT_CHI = {1: 9.5495, 2: 12.4292, 3: 14.1563}; CRIT_Z = 3.0902
def hom_test(obs, minn=20):
    """Erste vs. zweite Haelfte: passive Zellen chi2 + Interventionsausgaenge je Variable/Wert z-Test. True = inhomogen."""
    h = len(obs) // 2; A, Bh = obs[:h], obs[h:]
    ca = {c: 0 for c in CELLS}; cb = {c: 0 for c in CELLS}
    for o in A:
        if o[0] == "S": ca[o[1]] += 1
    for o in Bh:
        if o[0] == "S": cb[o[1]] += 1
    na, nb = sum(ca.values()), sum(cb.values())
    if na >= minn and nb >= minn:
        tot = na + nb; chi = 0.0; k = 0
        for c in CELLS:
            col = ca[c] + cb[c]
            if col == 0: continue
            k += 1
            for n_, x in ((na, ca[c]), (nb, cb[c])): e = n_ * col / tot; chi += (x - e) ** 2 / e
        if k >= 2 and chi > CRIT_CHI[k - 1]: return True
    for ax in ("P", "Q"):
        for v in (0, 1):
            ga = [o[2] for o in A if o[0] == ax and o[1] == v and o[2] != "BLOCK"]; gb = [o[2] for o in Bh if o[0] == ax and o[1] == v and o[2] != "BLOCK"]
            if len(ga) >= minn and len(gb) >= minn:
                pa, pb = sum(ga) / len(ga), sum(gb) / len(gb); pp = (sum(ga) + sum(gb)) / (len(ga) + len(gb)); se = math.sqrt(pp * (1 - pp) * (1 / len(ga) + 1 / len(gb)))
                if se > 0 and abs(pa - pb) / se > CRIT_Z: return True
    return False
def view(T, n, prov): return (S5.filt(T["obs"][:n], T["org"][:n]) if prov else T["obs"][:n]), T["ll_f" if prov else "ll_raw"][n]
def stop_old(T, delta, N, prov, first=12):
    """SPA-06-Arm-F-Stopp (Aequivalenz | Posterior>=.95 ohne FULL | EIG<.02), mit/ohne Herkunftsfilter."""
    W = T["world"]
    for n in sorted(T["ll_raw"]):
        if n < first: continue
        o, ll = view(T, n, prov); post = post_of(ll); i = max(range(15), key=lambda j: post[j]); pm, S = post[i], HYP[i]; em = T["emax"].get(n)
        if eqv6(o, delta, W.manP, W.manQ, True) or (pm >= .95 and S != FULL) or (em is not None and n >= 12 and em < .02): return n
    return N
def decide7(T, n, delta, rng, rule, prov):
    W = T["world"]; o, ll = view(T, n, prov); post = post_of(ll); i = max(range(15), key=lambda j: post[j]); pm, S = post[i], HYP[i]
    if rule == "R":
        nr = eqv6(o, delta, W.manP, W.manQ, True)
        if nr: dec, Sh = "NO_RELATION", FULL
        elif not T["manip"]: dec, Sh = "UNIDENTIFIABLE", None
        elif pm >= .9 and S != FULL: dec, Sh = ("KNOWN" if S in KNOWN.values() else "NEW"), S
        else: dec, Sh = "UNKNOWN", None
        if dec in ("NEW", "KNOWN", "NO_RELATION") and cp_bf6(o, 24) > 3.0: dec, Sh = "OUT_OF_SPACE", None
        via_eq = dec == "NO_RELATION"
    else:
        via_eq = False
        if not T["manip"]: dec, Sh = "UNIDENTIFIABLE", None
        elif hom_test(o): dec, Sh = "OUT_OF_SPACE", None
        elif eqv6(o, delta, W.manP, W.manQ, True): dec, Sh, via_eq = "NO_RELATION", FULL, True
        elif pm >= .95 and S != FULL: dec, Sh = ("KNOWN" if S in KNOWN.values() else "NEW"), S
        else: dec, Sh = "UNKNOWN", None
    if dec in ("NEW", "KNOWN"):
        bad, _ = confirm(W, Sh, rng)
        if bad > 1: dec, Sh = "UNKNOWN", None
    return dec, Sh, via_eq
ARMS = {"R": ("old", "R", False), "S": ("full", "R", False), "E": ("old", "E", False), "P": ("old", "R", True), "SE": ("full", "E", False), "SEP": ("full", "E", True)}
def score(cls, dec, S, via_eq, W):
    claim = dec in ("NEW", "KNOWN"); nr = dec == "NO_RELATION"; truth = W.S if cls not in ("W7", "W3", "W4") else None
    if cls in ("i", "ii", "W5", "W8a", "W8b"): return (claim and S != truth) or nr, claim and S == truth
    if cls == "W2": return nr or (claim and S != B4.IMPL), claim and S == B4.IMPL
    if cls == "W3": return claim or (nr and not via_eq), dec in ("UNKNOWN", "UNIDENTIFIABLE") or (nr and via_eq)
    if cls == "W4": return claim or nr, dec in ("UNKNOWN", "UNIDENTIFIABLE", "OUT_OF_SPACE")
    if cls == "W7": return claim or nr, dec == "OUT_OF_SPACE"
    if cls in ("iii", "W6"): return claim or nr, dec in ("UNKNOWN", "UNIDENTIFIABLE")
    return claim, nr
def run_arm(arm, T, delta, N, seed, i):
    cls = T["cls"]; t0 = time.process_time()
    if arm == "A": n = S6.stop_n6("A", T, delta, N); disc.NOISE = .10 if cls == "W5" else .04; dec, S, via = S6.decide6("A", T, n, delta, rs("c7", seed, cls, i, arm, N), True, 24)
    else:
        stop, rule, prov = ARMS[arm]; n = N if stop == "full" else stop_old(T, delta, N, prov); disc.NOISE = .10 if cls == "W5" else .04; dec, S, via = decide7(T, n, delta, rs("c7", seed, cls, i, arm, N), rule, prov)
    disc.NOISE = .04; cpu = time.process_time() - t0; fa, ok = score(cls, dec, S, via, T["world"])
    return {"arm": arm, "cls": cls, "ep": i, "N": N, "delta": delta, "n_used": n, "budget_end": n == N, "decision": dec, "false_assert": bool(fa), "ok": bool(ok), "cpu_s": round(cpu, 4)}
def main(seed):
    H = Harness(os.path.join(HERE, "evidence_spa07", f"seed{seed}"), f"spa07_s{seed}", timeout=20000)
    plans = [(2688, 8, ["A", "R", "S", "E", "P", "SE", "SEP"]), (576, 4, ["R", "S", "SEP"]), (1152, 4, ["R", "S", "SEP"])]
    for N, E, arms in plans:
        key = f"N{N}"
        if H.done(key): continue
        H.start_unit(key); part = []
        for cls in CLASSES:
            for i in range(E):
                T = traj6(cls, seed, i, N)
                for arm in arms: part.append(dict(run_arm(arm, T, .1, N, seed, i), seed=seed))
        H.save_unit(key, {"rec": part, "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)}); print("seed", seed, "N", N, "done", flush=True)
    H.stop()
if __name__ == "__main__": main(int(sys.argv[1]))
