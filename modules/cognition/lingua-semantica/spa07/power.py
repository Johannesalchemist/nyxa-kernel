from statistics import NormalDist as N
import math, json
z = N().inv_cdf
def power(n, delta=.1, d=0.0, p=.5): se = math.sqrt(2 * p * (1 - p) / n); return N().cdf((delta - d) / se - z(.95))
out = {"n_per_group_for_power": {pw: round(.5 * ((z(.95) + z(pw)) / .1) ** 2, 1) for pw in (.8, .9)}, "power_at_448": {str(d): round(power(448, d=d), 3) for d in (0, .02, .05, .08)}, "power_at_192(SPA-06)": {str(d): round(power(192, d=d), 3) for d in (0, .05)}}
json.dump(out, open("power_calc.json", "w"), indent=1); print(out)
