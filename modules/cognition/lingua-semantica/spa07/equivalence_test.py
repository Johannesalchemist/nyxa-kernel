"""Vorab-Test SPA-07: hom_test und E-Entscheidungskette gegen unabhaengige Referenz (numpy). Exit 1 bei Abweichung."""
import sys, random, json, numpy as np
import spa07_run as R
from spa07_run import *
def ref_hom(obs, minn=20):
    h = len(obs) // 2; A, B = obs[:h], obs[h:]; idx = {c: k for k, c in enumerate(CELLS)}
    M = np.zeros((2, 4))
    for r, part in enumerate((A, B)):
        for o in part:
            if o[0] == "S": M[r, idx[o[1]]] += 1
    if M[0].sum() >= minn and M[1].sum() >= minn:
        M = M[:, M.sum(0) > 0]
        if M.shape[1] >= 2:
            E = np.outer(M.sum(1), M.sum(0)) / M.sum(); chi = float(((M - E) ** 2 / E).sum()); crit = {1: 9.5495, 2: 12.4292, 3: 14.1563}[M.shape[1] - 1]
            if chi > crit: return True
    for ax in ("P", "Q"):
        for v in (0, 1):
            a = np.array([o[2] for o in A if o[0] == ax and o[1] == v and o[2] != "BLOCK"], float); b = np.array([o[2] for o in B if o[0] == ax and o[1] == v and o[2] != "BLOCK"], float)
            if len(a) >= minn and len(b) >= minn:
                p = np.concatenate([a, b]).mean(); se = np.sqrt(p * (1 - p) * (1 / len(a) + 1 / len(b)))
                if se > 0 and abs(a.mean() - b.mean()) / se > 3.0902: return True
    return False
mis = []; nseq = 0; rej = 0
for k in range(200):
    r = random.Random(7000 + k); kind = ["stationary", "switch", "zero_cell", "constant", "interv_only", "dup", "short", "random"][k % 8]; n = r.randint(0, 400) if kind != "short" else r.randint(0, 30)
    Wa = World(r.choice(list(UNK.values()) + [FULL]), r.uniform(.1, .9), r.uniform(.1, .9), True, True); Wb = World(r.choice(list(KNOWN.values())), r.uniform(.1, .9), r.uniform(.1, .9), True, True); o = []
    for t in range(n):
        W = Wb if kind == "switch" and t > n // 3 else Wa
        if kind == "zero_cell": o.append(("S", r.choice([(1, 1), (0, 0)])))
        elif kind == "constant": o.append(("S", (1, 1)))
        elif kind == "interv_only": o.append(W.do(r, r.choice(W.legal())))
        elif kind == "dup": o.append(o[r.randrange(len(o))] if o and r.random() < .5 else W.passive(r))
        else: o.append(W.passive(r) if r.random() < .7 else W.do(r, r.choice(W.legal())))
    a, b = hom_test(o), ref_hom(o); nseq += 1; rej += a
    if a != b: mis.append((k, kind, a, b))
# Fehlalarmrate stationaer (Information)
fa = 0; ns = 300
for k in range(ns):
    r = random.Random(9000 + k); W = World(r.choice(list(UNK.values()) + list(KNOWN.values()) + [FULL]), r.uniform(.1, .9), r.uniform(.1, .9), True, True); o = [W.passive(r) if r.random() < .7 else W.do(r, r.choice(W.legal())) for _ in range(600)]; fa += hom_test(o)
res = {"sequences": nseq, "hom_test_rejections": rej, "mismatches": mis[:10], "n_mismatches": len(mis), "stationary_false_alarm_rate_hom_test": fa / ns}
json.dump(res, open("equivalence_result.json", "w"), indent=1); print(json.dumps(res, indent=1)); sys.exit(0 if not mis and fa / ns <= .03 else 1)
