"""T10: unabhaengige Monte-Carlo-Reproduktion der Power-/Obergrenzenrechnung (nicht aus Hauptcode abgeleitet; nur numpy).
Test: d-Aequivalenz, d_hat +/- 1.645*SE_unpooled <= 0.10, >=3 je Wert, wahres d = 0; je Welttyp."""
import numpy as np, json
rng = np.random.default_rng(8008)
def mc(n, p, reps=20000):
    a = rng.binomial(n, p, reps) / n; b = rng.binomial(n, p, reps) / n
    se = np.sqrt(a * (1 - a) / n + b * (1 - b) / n); return float(np.mean(np.abs(a - b) + 1.645 * se <= .10))
def mc_rand_p(n, reps=20000):
    p = rng.uniform(.1, .9, reps); a = rng.binomial(n, p) / n; b = rng.binomial(n, p) / n; se = np.sqrt(a * (1 - a) / n + b * (1 - b) / n); return float(np.mean(np.abs(a - b) + 1.645 * se <= .10))
out = {}
for name, (both, single) in {"alt_1/3": (200, 448), "neu_1/2": (312, 672)}.items():
    pb, ps = mc(both, .5), mc(single, .5); pbr, psr = mc_rand_p(both), mc_rand_p(single)
    out[name] = {"mc_p.5": {"both_axis_each": round(pb, 3), "both_joint": round(pb * pb, 3), "single": round(ps, 3), "ceiling_NR_W1_iv": round(.49 * pb * pb + .42 * ps, 3)},
                 "mc_p~U(.1,.9)": {"both_axis_each": round(pbr, 3), "both_joint": round(pbr * pbr, 3), "single": round(psr, 3), "ceiling_NR_W1_iv": round(.49 * pbr * pbr + .42 * psr, 3)}}
json.dump(out, open("ceiling_mc.json", "w"), indent=1); print(json.dumps(out, indent=1))
