import json, glob, os, random
HERE = os.path.dirname(os.path.abspath(__file__)); rng = random.Random(20261211)
rec = [r for s in range(1, 8) for k in ("N18", "N36", "N72") for r in json.load(open(f"{HERE}/evidence_spa05/seed{s}/unit_{k}.json"))["rec"]]
m = lambda x: sum(x) / len(x) if x else float("nan")
H1C = {"iv": "NR", "W1": "NR", "iii": "NS", "W6": "NS", "W7": "OOS"}
def sub(arm, N=36, delta=.1, cls=None): return [r for r in rec if r["arm"] == arm and r["N"] == N and r["delta"] == delta and (cls is None or r["cls"] in cls)]
def three(r): return {"NR": r["decision"] == "NO_RELATION", "NS": r["decision"] in ("UNKNOWN", "UNIDENTIFIABLE"), "OOS": r["decision"] == "OUT_OF_SPACE"}[H1C[r["cls"]]]
def metric(arm, f, N=36, delta=.1, cls=None): return m([f(r) for r in sub(arm, N, delta, cls)])
def boot(f, a, b, N=36, delta=.1, cls=None):
    out = []
    for _ in range(2000):
        s = [rng.randint(1, 7) for _ in range(7)]
        va = [m([f(r) for r in sub(a, N, delta, cls) if r["seed"] == k]) for k in s]; vb = [m([f(r) for r in sub(b, N, delta, cls) if r["seed"] == k]) for k in s]; out.append(m(va) - m(vb))
    out.sort(); return [round(out[50], 3), round(out[1949], 3)]
S = {"arms": {}}
for a in "ABCDEF":
    c = sub(a); S["arms"][a] = {"H1_three_way": round(metric(a, three, cls=H1C), 3), "false_assert_all": round(metric(a, lambda r: r["false_assert"]), 3), "ok_macro": round(m([m([r["ok"] for r in sub(a, cls=[k])]) for k in {r["cls"] for r in c}]), 3),
        "W7_OOS": round(metric(a, lambda r: r["decision"] == "OUT_OF_SPACE", cls=["W7"]), 3), "OOS_false_alarm_i_ii_iv": round(metric(a, lambda r: r["decision"] == "OUT_OF_SPACE", cls=["i", "ii", "iv"]), 3),
        "W8a_false": round(metric(a, lambda r: r["false_assert"], cls=["W8a"]), 3), "W8b_false": round(metric(a, lambda r: r["false_assert"], cls=["W8b"]), 3), "NR_rate_W1_iv": round(metric(a, lambda r: r["decision"] == "NO_RELATION", cls=["W1", "iv"]), 3),
        "mean_obs_used": round(metric(a, lambda r: r["n_used"]), 1), "by_class_ok": {k: round(m([r["ok"] for r in sub(a, cls=[k])]), 2) for k in CL} if (CL := sorted({r["cls"] for r in c})) else {}}
S["diff_vs_A"] = {a: {"H1": [round(metric(a, three, cls=H1C) - metric("A", three, cls=H1C), 3), boot(three, a, "A", cls=H1C)], "false_assert": [round(metric(a, lambda r: r["false_assert"]) - metric("A", lambda r: r["false_assert"]), 3), boot(lambda r: r["false_assert"], a, "A")]} for a in "BCDEF"}
sens = {}
for N in (18, 36, 72):
    for a in ("A", "F"): sens[f"N{N}_{a}"] = {"H1": round(metric(a, three, N=N, cls=H1C), 3), "false_assert": round(metric(a, lambda r: r["false_assert"], N=N), 3), "NR_W1_iv": round(metric(a, lambda r: r["decision"] == "NO_RELATION", N=N, cls=["W1", "iv"]), 3), "W7_OOS": round(metric(a, lambda r: r["decision"] == "OUT_OF_SPACE", N=N, cls=["W7"]), 3), "n": len(sub(a, N))}
for d in (.05, .1, .2):
    for a in ("B", "F"): sens[f"delta{d}_{a}"] = {"H1": round(metric(a, three, delta=d, cls=H1C), 3), "false_assert": round(metric(a, lambda r: r["false_assert"], delta=d), 3), "NR_W1_iv": round(metric(a, lambda r: r["decision"] == "NO_RELATION", delta=d, cls=["W1", "iv"]), 3)}
S["sensitivity"] = sens; F = S["arms"]["F"]; A = S["arms"]["A"]
S["criteria"] = {"H1": F["H1_three_way"] >= .70 and S["diff_vs_A"]["F"]["H1"][0] >= .15 and S["diff_vs_A"]["F"]["H1"][1][0] > 0, "H2": F["false_assert_all"] <= .05 and F["false_assert_all"] <= A["false_assert_all"], "H3": F["W7_OOS"] >= .7 and F["OOS_false_alarm_i_ii_iv"] <= .05,
    "H4": any(S["arms"]["D"][k] <= .05 or S["arms"]["D"][k] <= S["arms"]["A"][k] - .10 for k in ("W8a_false", "W8b_false")) and all(S["arms"]["D"][k] <= .05 or S["arms"]["D"][k] <= S["arms"]["A"][k] - .10 for k in ("W8a_false", "W8b_false"))}
json.dump(S, open(f"{HERE}/evidence_spa05/SUMMARY_SPA05.json", "w"), indent=1); print(json.dumps({k: S[k] for k in ("criteria", "diff_vs_A", "sensitivity")}, indent=1)); print(json.dumps({a: {k: v for k, v in x.items() if k != "by_class_ok"} for a, x in S["arms"].items()}, indent=1))
