import json, glob, os, random
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evidence_spa04"); rng = random.Random(20261211)
rec = [r for p in sorted(glob.glob(f"{D}/unit_seed*.json")) for r in json.load(open(p))["rec"]]; m = lambda x: sum(x) / len(x) if x else float("nan")
def sel(a, cat=None): return [r for r in rec if r["agent"] == a and (cat is None or r["cat"] == cat)]
def boot(a, b, f):
    seeds = sorted({r["seed"] for r in rec}); out = []
    for _ in range(2000):
        s = [rng.choice(seeds) for _ in seeds]; xs = [x for k in s for x in [m([f(r) for r in sel(a) if r["seed"] == k]) - m([f(r) for r in sel(b) if r["seed"] == k])]]; out.append(m(xs))
    out.sort(); return round(out[50], 3), round(out[1949], 3)
S = {}
for a in ("E_active", "E_passive", "E_random", "D_old", "SYM", "E_null"):
    S[a] = {"correct": round(m([r["correct"] for r in sel(a)]), 3), "false_pos": round(m([r["false_pos"] for r in sel(a)]), 3), "claim_rate": round(m([r["claim"] for r in sel(a)]), 3), "disc_ii": round(m([r["disc"] for r in sel(a, "ii")]), 3),
            "iii_correct": round(m([r["correct"] for r in sel(a, "iii")]), 3), "iv_correct": round(m([r["correct"] for r in sel(a, "iv")]), 3), "n": len(sel(a)), "mean_int": round(m([r["nint"] for r in sel(a)]), 2)}
S["E_null"]["NO_RELATION_rate"] = round(m([r["decision"] == "NO_RELATION" for r in sel("E_null")]), 3)
S["diff_correct_E_active_minus_D_old"] = [round(m([r["correct"] for r in sel("E_active")]) - m([r["correct"] for r in sel("D_old")]), 3), boot("E_active", "D_old", lambda r: r["correct"])]
e = S["E_active"]; S["criteria"] = {"F1": e["correct"] >= .8 and S["diff_correct_E_active_minus_D_old"][1][0] > 0 and S["diff_correct_E_active_minus_D_old"][0] >= .1, "F2": e["false_pos"] <= .05, "F3": S["E_null"]["claim_rate"] <= .10, "F4": e["iii_correct"] >= .8, "F5": e["iv_correct"] >= .7, "F6": e["disc_ii"] >= .65}
json.dump(S, open(f"{D}/SUMMARY_SPA04.json", "w"), indent=1); print(json.dumps(S, indent=1))
