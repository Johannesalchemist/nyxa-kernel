"""Vorab-Gleichwertigkeitstest (SPA-06 A1 Punkt 4). Bei Abweichung: Lauf nicht starten (Exit 1)."""
import sys, os, random, math, json
import spa06_run as R
from spa06_run import *
rng = random.Random(606); maxll = maxeig = 0.0; n_seq = 0; bad = []
def seqs():
    k = 0
    while k < 200:
        kind = ["zero_cell", "constant", "interv_only", "spurious", "cond", "switch", "dup", "random"][k % 8]; r = random.Random(1000 + k); n = r.randint(0, 72); S = r.choice(list(UNK.values()) + list(KNOWN.values()) + [FULL]); W = World(S, r.uniform(.05, .95), r.uniform(.05, .95), True, True); o = []
        for t in range(n):
            if kind == "zero_cell": o.append(("S", r.choice([(1, 1), (0, 0)])))
            elif kind == "constant": o.append(("S", (1, 1)))
            elif kind == "interv_only": o.append(W.do(r, r.choice(W.legal())))
            elif kind == "spurious": o.append(B4.Spurious(FULL, .5, .5, True, True).passive(r) if r.random() < .6 else B4.Spurious(FULL, .5, .5, True, True).do(r, r.choice(W.legal())))
            elif kind == "cond": o.append(B4.Cond(B4.IMPL, .5, .5, True, True).passive(r) if r.random() < .6 else B4.Cond(B4.IMPL, .5, .5, True, True).do(r, r.choice(W.legal())))
            elif kind == "switch": ww = B4.Switch(B4.IMPL, .5, .5, True, True); ww.n = 0 if t < n // 2 else 99; o.append(ww.passive(r) if r.random() < .6 else ww.do(r, r.choice(ww.legal())))
            elif kind == "dup": o.append(o[r.randrange(len(o))] if o and r.random() < .5 else W.passive(r))
            else: o.append(W.passive(r) if r.random() < .6 else W.do(r, r.choice(W.legal())))
        yield kind, o; k += 1
L = World(FULL, .5, .5, True, True).legal()
for kind, o in seqs():
    b = Bank(); fine = True
    for t, ob in enumerate(o):
        b.push(ob); ref = [loglik(S, o[:t + 1]) for S in HYP]; d = max(abs(x - y) for x, y in zip(ref, b.ll)); maxll = max(maxll, d)
        if t % 6 == 5 or t == len(o) - 1:
            e1 = [eig(o[:t + 1], q) for q in L]; e2 = eig_bank(b, L); maxeig = max(maxeig, max(abs(x - y) for x, y in zip(e1, e2)))
            p1, p2 = posterior(o[:t + 1]), post_of(b.ll); i1, i2 = max(range(15), key=lambda j: p1[j]), max(range(15), key=lambda j: p2[j])
            if i1 != i2 or (max(p1) >= .9) != (max(p2) >= .9) or (max(p1) >= .95) != (max(p2) >= .95): fine = False
    if not fine: bad.append(kind)
    n_seq += 1
# decision equivalence vs SPA-05 implementation (block=1, SPA-05 rules: lenient d, switch at 9, full changepoint grid, check from n=6)
dec_mismatch = []; ncmp = 0
for N in (36, 72):
    for cls in S5.CLASSES:
        for seed in (1, 2):
            for i in range(2):
                T5 = S5.traj(cls, seed, i, N); T6 = traj6(cls, seed, i, N, block=1, at=9)
                if T5["obs"] != T6["obs"]: dec_mismatch.append((N, cls, seed, i, "traj")); continue
                for arm in "ABCDEF":
                    a = S5.run_cell(arm, T5, .1, N, seed, i); bb = run_cell6(arm, T6, .1, N, seed, i, strict=False, grid=None, first=6); ncmp += 1
                    if (a["decision"], a["n_used"], a["ok"], a["false_assert"]) != (bb["decision"], bb["n_used"], bb["ok"], bb["false_assert"]): dec_mismatch.append((N, cls, seed, i, arm, a["decision"], bb["decision"], a["n_used"], bb["n_used"]))
res = {"sequences": n_seq, "max_abs_ll_diff": maxll, "max_abs_eig_diff": maxeig, "flag_mismatch_kinds": bad, "decision_comparisons": ncmp, "decision_mismatches": dec_mismatch[:10], "n_decision_mismatches": len(dec_mismatch)}
json.dump(res, open("equivalence_result.json", "w"), indent=1); print(json.dumps(res, indent=1)); sys.exit(0 if maxll < 1e-9 and maxeig < 1e-9 and not bad and not dec_mismatch else 1)
