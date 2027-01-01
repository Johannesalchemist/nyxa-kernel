"""Stichprobengroessen-/Power-Rechnung fuer den Aequivalenztest (TOST-aequivalent, einseitig alpha=.05, 90%-KI). Reine Statistik, keine Weltsimulation."""
import math, random, json
from statistics import NormalDist
Z = NormalDist(); z95 = Z.inv_cdf(.95)
def power_d(n_group, delta, p=.5, d_true=0.0):
    se = math.sqrt(2 * p * (1 - p) / n_group); return Z.cdf((delta - d_true) / se - z95)           # P(d_hat + 1.645*se <= delta)
def n_for_power(delta, target, p=.5, d_true=0.0):
    n = 2
    while power_d(n, delta, p, d_true) < target: n += 1
    return n
def mc(n_group, delta, p, runs=20000, seed=1, flip=.04):
    r = random.Random(seed); ok = 0
    for _ in range(runs):
        s = []
        for _g in range(2): k = sum((r.random() < p) ^ (r.random() < flip) for _ in range(n_group)); s.append(k / n_group)
        p1, p0 = s; se = math.sqrt(p1 * (1 - p1) / n_group + p0 * (1 - p0) / n_group); ok += abs(p1 - p0) + z95 * se <= delta
    return ok / runs
out = {"assumptions": "binaeres q, Gruppen gleich gross, wahre Differenz d=0, Varianz p(1-p) (Worst Case p=.5), einseitiges alpha=.05 je Seite (90%-Intervall), Beobachtungsrauschen 0.04 nur im MC", "analytic": {}, "mc": {}}
for delta in (.05, .10, .20):
    out["analytic"][str(delta)] = {"n_per_group_power50": n_for_power(delta, .5), "n_per_group_power80": n_for_power(delta, .8), "n_per_group_power90": n_for_power(delta, .9),
        "N_total_power80_if_third_interventions": 3 * 2 * n_for_power(delta, .8)}
for N in (144, 576, 1152):
    g = N // 3 // 2; out["analytic"][f"N{N}"] = {"n_per_group": g, **{f"power_delta{d}": round(power_d(g, d), 3) for d in (.05, .1, .2)}}
    out["mc"][f"N{N}"] = {f"power_delta{d}_p.5": round(mc(g, d, .5, 4000), 3) for d in (.1, .2)}
    out["mc"][f"N{N}"]["power_delta0.1_p.3"] = round(mc(g, .1, .3, 4000), 3)
json.dump(out, open("power_calc.json", "w"), indent=1); print(json.dumps(out, indent=1))
