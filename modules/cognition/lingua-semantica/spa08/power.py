"""SPA-08: Power unter dem neuen Design (ausgewogene Zuteilung). Effektmass d, wahres d=0, p=.5, einseitig alpha=.05 je Seite, delta=.10."""
from statistics import NormalDist as N
import math, json
z = N().inv_cdf
def power(n, delta=.1, d=0.0, p=.5): se = math.sqrt(2 * p * (1 - p) / n); return N().cdf((delta - d) / se - z(.95))
Nn = 2688; res = {}
for frac, name in ((1 / 3, "alt_2/3_passiv"), (1 / 2, "neu_1/2_passiv"), (2 / 3, "A3_1/3_passiv")):
    n_int = round(Nn * frac); jq = 24 * 4; both = (n_int - jq) // 4; single = n_int // 2
    pw = {"n_int": n_int, "n_je_gruppe_beide_manipulierbar": both, "n_je_gruppe_eine_Achse": single, "power_both": round(power(both), 3), "power_single": round(power(single), 3)}
    # Beide Achsen: beide Effekte (P und Q) muessen aequivalent sein -> Power ~ Produkt (konservativ, unabhaengig angenommen)
    pw["power_both_beide_Achsen_gemeinsam"] = round(power(both) ** 2, 3)
    ceil = .49 * pw["power_both_beide_Achsen_gemeinsam"] + .42 * pw["power_single"]; pw["Obergrenze_NR_W1_iv_(Welttypen .49/.42/.09)"] = round(ceil, 3); res[name] = pw
res["n_je_gruppe_fuer_Power"] = {str(pw): round(.5 * ((z(.95) + z(pw)) / .1) ** 2, 1) for pw in (.8, .9)}
json.dump(res, open("power_calc.json", "w"), indent=1); print(json.dumps(res, indent=1))
