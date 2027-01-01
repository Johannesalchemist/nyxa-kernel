"""A4 (deskriptiv, vor Hauptlauf): Erkennungsrate des kanalweisen Homogenitaetstests je Wechselposition (W7-Generator, Anteil 2/3, N=2688, passiv 896). Kein Tuning."""
import json
import spa08_run as M
from spa08_run import *
res = {}
for at in (20, 100, 224, 448, 672, 800, 880, 896, 2000):
    det = 0; n = 0
    for s in range(1, 4):
        for i in range(10):
            T = traj8("W7", s, i, 2688, "bal", FRAC, at=at); det += hom_test8(S5.filt(T["obs"], T["org"])); n += 1
    res[f"switch_at_{at}"] = {"detect": round(det / n, 3), "n": n, "passive_pre": min(at, 896), "passive_post": max(0, 896 - at)}
json.dump(res, open("study_switch_position.json", "w"), indent=1); print(json.dumps(res, indent=1))
