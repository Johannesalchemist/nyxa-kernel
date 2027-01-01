"""A3: Auswirkung reduzierter passiver Beobachtungen (Interventionsanteil 1/2 -> 2/3). Reine Erkennbarkeitsstudie fuer den Homogenitaetstest (W7-Erkennung, Fehlalarm) und die rho-Genauigkeit. Keine Entscheidungsqualitaet der Arme."""
import json, math
import spa08_run as M
from spa08_run import *
import spa07_run as S7
out = {}
for frac in (1 / 2, 2 / 3):
    r = {}
    for name, test in (("hom_test_SPA07(Position)", S7.hom_test), ("hom_test8(kanalweise)", M.hom_test8)):
        det = sum(test(S5.filt((T := traj8("W7", s, i, 2688, "bal", frac))["obs"], T["org"])) for s in range(1, 6) for i in range(20))
        fa = tot = 0
        for cls in ("i", "ii", "W1", "iv", "W2", "W4", "W5"):
            for s in range(1, 4):
                for i in range(8):
                    T = traj8(cls, s, i, 2688, "bal", frac); fa += test(S5.filt(T["obs"], T["org"])); tot += 1
        r[name] = {"W7_detect": det / 100, "stationary_false_alarm": round(fa / tot, 3), "n_stationary": tot}
    npas = round(2688 * (1 - frac)); r["passive_n"] = npas; r["rho_se_max_cell"] = round(math.sqrt(.25 / npas), 4); r["W7_passive_post_switch"] = max(0, npas - 672); out[f"frac={frac:.2f}"] = r
json.dump(out, open("study_passive_reduction.json", "w"), indent=1); print(json.dumps(out, indent=1))
