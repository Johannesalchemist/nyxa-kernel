import json, os, random, collections
HERE = os.path.dirname(os.path.abspath(__file__)); rng = random.Random(20261211)
rec = []; rss = {}
for s in range(1, 8):
    for N in (576, 1152, 2688):
        d = json.load(open(f"{HERE}/evidence_spa07/seed{s}/unit_N{N}.json")); rec += d["rec"]; rss[(s, N)] = d["peak_rss_mb"]
idx = collections.defaultdict(list)
for r in rec: idx[(r["arm"], r["N"])].append(r)
m = lambda x: sum(x) / len(x) if x else float("nan")
H1C = {"iv": "NR", "W1": "NR", "iii": "NS", "W6": "NS", "W7": "OOS"}
def sub(arm, N=2688, cls=None): return [r for r in idx[(arm, N)] if cls is None or r["cls"] in cls]
def three(r): return {"NR": r["decision"] == "NO_RELATION", "NS": r["decision"] in ("UNKNOWN", "UNIDENTIFIABLE"), "OOS": r["decision"] == "OUT_OF_SPACE"}[H1C[r["cls"]]]
def metric(arm, f, N=2688, cls=None): return m([f(r) for r in sub(arm, N, cls)])
fa = lambda r: r["false_assert"]; nr = lambda r: r["decision"] == "NO_RELATION"; oos = lambda r: r["decision"] == "OUT_OF_SPACE"
def boot(f, a, b, N=2688, cls=None):
    ba = collections.defaultdict(list); bb = collections.defaultdict(list)
    for r in sub(a, N, cls): ba[r["seed"]].append(f(r))
    for r in sub(b, N, cls): bb[r["seed"]].append(f(r))
    out = []
    for _ in range(2000):
        s = [rng.randint(1, 7) for _ in range(7)]; out.append(m([m(ba[k]) for k in s]) - m([m(bb[k]) for k in s]))
    out.sort(); return [round(out[50], 3), round(out[1949], 3)]
def boot1(f, a, N=2688, cls=None):
    ba = collections.defaultdict(list)
    for r in sub(a, N, cls): ba[r["seed"]].append(f(r))
    out = sorted(m([m(ba[k]) for k in [rng.randint(1, 7) for _ in range(7)]]) for _ in range(2000)); return [round(out[50], 3), round(out[1949], 3)]
S = {"arms": {}}
for a in ("A", "R", "S", "E", "P", "SE", "SEP"):
    c = sub(a); CL = sorted({r["cls"] for r in c})
    S["arms"][a] = {"H1_three_way": round(metric(a, three, cls=H1C), 3), "false_assert_all": round(metric(a, fa), 3), "ok_macro": round(m([m([r["ok"] for r in sub(a, cls=[k])]) for k in CL]), 3), "NR_W1_iv": round(metric(a, nr, cls=["W1", "iv"]), 3), "NR_W1_iv_CI90": boot1(nr, a, cls=["W1", "iv"]),
        "NS_iii_W6": round(metric(a, lambda r: r["decision"] in ("UNKNOWN", "UNIDENTIFIABLE"), cls=["iii", "W6"]), 3), "W7_OOS": round(metric(a, oos, cls=["W7"]), 3), "W7_OOS_CI90": boot1(oos, a, cls=["W7"]), "OOS_false_alarm_i_ii_iv": round(metric(a, oos, cls=["i", "ii", "iv"]), 3),
        "NR_W2_W4": round(metric(a, nr, cls=["W2", "W4"]), 3), "W8a_false": round(metric(a, fa, cls=["W8a"]), 3), "W8b_false": round(metric(a, fa, cls=["W8b"]), 3), "mean_obs_used": round(metric(a, lambda r: r["n_used"]), 1), "budget_end_share": round(metric(a, lambda r: r["budget_end"]), 3),
        "UNKNOWN_share": round(metric(a, lambda r: r["decision"] == "UNKNOWN"), 3), "cpu_s_per_decision": round(metric(a, lambda r: r["cpu_s"]), 4), "by_class_ok": {k: round(m([r["ok"] for r in sub(a, cls=[k])]), 2) for k in CL}, "n": len(c)}
rest = lambda a, b: [round(metric(a, f) - metric(b, f), 3) for f in (three, fa)]
S["K1"] = {"dH1": [round(metric("S", three, cls=H1C) - metric("R", three, cls=H1C), 3), boot(three, "S", "R", cls=H1C)], "dFA": [round(metric("S", fa) - metric("R", fa), 3), boot(fa, "S", "R")]}
S["K2"] = {"FA_E": S["arms"]["E"]["false_assert_all"], "FA_R": S["arms"]["R"]["false_assert_all"]}
S["K3"] = {"W8a_P": S["arms"]["P"]["W8a_false"], "W8b_P": S["arms"]["P"]["W8b_false"], "W8a_SEP": S["arms"]["SEP"]["W8a_false"], "W8b_SEP": S["arms"]["SEP"]["W8b_false"], "ok_macro_loss_P_vs_R": round(S["arms"]["R"]["ok_macro"] - S["arms"]["P"]["ok_macro"], 3)}
sens = {}
for N in (576, 1152, 2688):
    for a in ("R", "S", "SEP"): sens[f"N{N}_{a}"] = {"H1": round(metric(a, three, N=N, cls=H1C), 3), "false_assert": round(metric(a, fa, N=N), 3), "NR_W1_iv": round(metric(a, nr, N=N, cls=["W1", "iv"]), 3), "W7_OOS": round(metric(a, oos, N=N, cls=["W7"]), 3), "UNKNOWN_share": round(metric(a, lambda r: r["decision"] == "UNKNOWN", N=N), 3), "mean_obs_used": round(metric(a, lambda r: r["n_used"], N=N), 1), "n": len(sub(a, N))}
S["sensitivity"] = sens; S["peak_rss_mb_max"] = max(rss.values())
Q = S["arms"]["SEP"]; A = S["arms"]
S["K4"] = {"a_NR_W1_iv>=.70": Q["NR_W1_iv"] >= .70, "b_NS_iii_W6>=.70": Q["NS_iii_W6"] >= .70, "c_W7_OOS>=.70_and_falsealarm<=.05": Q["W7_OOS"] >= .70 and Q["OOS_false_alarm_i_ii_iv"] <= .05, "d_false_assert<=.05": Q["false_assert_all"] <= .05, "e_NR_W2_W4<=.10": Q["NR_W2_W4"] <= .10}
S["criteria"] = {"K1": S["K1"]["dH1"][0] >= .10 and S["K1"]["dH1"][1][0] > 0 and S["K1"]["dFA"][0] <= .02, "K2": A["E"]["false_assert_all"] <= .05 and A["E"]["false_assert_all"] <= A["R"]["false_assert_all"],
    "K3": A["P"]["W8a_false"] <= .05 and A["P"]["W8b_false"] <= .05 and S["K3"]["ok_macro_loss_P_vs_R"] <= .02, "K4": all(S["K4"].values())}
S["verdict"] = "QUALIFIED_SYNTHETIC" if S["criteria"]["K4"] else "HOLD"
json.dump(S, open(f"{HERE}/evidence_spa07/SUMMARY_SPA07.json", "w"), indent=1)
print(json.dumps({k: S[k] for k in ("criteria", "verdict", "K1", "K2", "K3", "K4", "sensitivity", "peak_rss_mb_max")}, indent=1))
for a, x in S["arms"].items(): print(a, json.dumps({k: v for k, v in x.items() if k != "by_class_ok"}))
for a, x in S["arms"].items(): print(a, json.dumps(x["by_class_ok"]))
