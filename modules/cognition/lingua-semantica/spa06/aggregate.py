import json, os, random, collections
HERE = os.path.dirname(os.path.abspath(__file__)); rng = random.Random(20261211)
rec = []; res = collections.defaultdict(list); rss = {}
for s in range(1, 8):
    for N in (144, 576, 1152, 2304):
        d = json.load(open(f"{HERE}/evidence_spa06/seed{s}/unit_N{N}.json")); rec += d["rec"]; rss[(s, N)] = d["peak_rss_mb"]
idx = collections.defaultdict(list)
for r in rec: idx[(r["arm"], r["N"], r["delta"])].append(r)
m = lambda x: sum(x) / len(x) if x else float("nan")
H1C = {"iv": "NR", "W1": "NR", "iii": "NS", "W6": "NS", "W7": "OOS"}
def sub(arm, N=1152, delta=.1, cls=None): return [r for r in idx[(arm, N, delta)] if cls is None or r["cls"] in cls]
def three(r): return {"NR": r["decision"] == "NO_RELATION", "NS": r["decision"] in ("UNKNOWN", "UNIDENTIFIABLE"), "OOS": r["decision"] == "OUT_OF_SPACE"}[H1C[r["cls"]]]
def metric(arm, f, N=1152, delta=.1, cls=None): return m([f(r) for r in sub(arm, N, delta, cls)])
def boot(f, a, b, N=1152, delta=.1, cls=None):
    ba = collections.defaultdict(list); bb = collections.defaultdict(list)
    for r in sub(a, N, delta, cls): ba[r["seed"]].append(f(r))
    for r in sub(b, N, delta, cls): bb[r["seed"]].append(f(r))
    out = []
    for _ in range(2000):
        s = [rng.randint(1, 7) for _ in range(7)]; out.append(m([m(ba[k]) for k in s]) - m([m(bb[k]) for k in s]))
    out.sort(); return [round(out[50], 3), round(out[1949], 3)]
fa = lambda r: r["false_assert"]; nr = lambda r: r["decision"] == "NO_RELATION"; oos = lambda r: r["decision"] == "OUT_OF_SPACE"
S = {"arms": {}}
for a in "ABCDEF":
    c = sub(a); CL = sorted({r["cls"] for r in c})
    S["arms"][a] = {"H1_three_way": round(metric(a, three, cls=H1C), 3), "false_assert_all": round(metric(a, fa), 3), "ok_macro": round(m([m([r["ok"] for r in sub(a, cls=[k])]) for k in CL]), 3), "W7_OOS": round(metric(a, oos, cls=["W7"]), 3), "OOS_false_alarm_i_ii_iv": round(metric(a, oos, cls=["i", "ii", "iv"]), 3),
        "W8a_false": round(metric(a, fa, cls=["W8a"]), 3), "W8b_false": round(metric(a, fa, cls=["W8b"]), 3), "NR_W1_iv": round(metric(a, nr, cls=["W1", "iv"]), 3), "NR_W2_W4": round(metric(a, nr, cls=["W2", "W4"]), 3),
        "mean_obs_used": round(metric(a, lambda r: r["n_used"]), 1), "budget_end_share": round(metric(a, lambda r: r["budget_end"]), 3), "cpu_s_per_episode_decision": round(metric(a, lambda r: r["cpu_s"]), 4),
        "by_class_ok": {k: round(m([r["ok"] for r in sub(a, cls=[k])]), 2) for k in CL}, "n": len(c)}
S["diff_vs_A"] = {a: {"H1": [round(metric(a, three, cls=H1C) - metric("A", three, cls=H1C), 3), boot(three, a, "A", cls=H1C)], "false_assert": [round(metric(a, fa) - metric("A", fa), 3), boot(fa, a, "A")]} for a in "BCDEF"}
sens = {}
for N in (144, 576, 1152, 2304):
    for a in ("A", "F"):
        if not sub(a, N): continue
        sens[f"N{N}_{a}"] = {"H1": round(metric(a, three, N=N, cls=H1C), 3), "false_assert": round(metric(a, fa, N=N), 3), "NR_W1_iv": round(metric(a, nr, N=N, cls=["W1", "iv"]), 3), "NR_W2_W4": round(metric(a, nr, N=N, cls=["W2", "W4"]), 3), "W7_OOS": round(metric(a, oos, N=N, cls=["W7"]), 3), "OOS_false_alarm_i_ii_iv": round(metric(a, oos, N=N, cls=["i", "ii", "iv"]), 3),
            "budget_end_share": round(metric(a, lambda r: r["budget_end"], N=N), 3), "mean_obs_used": round(metric(a, lambda r: r["n_used"], N=N), 1), "cpu_s_mean": round(metric(a, lambda r: r["cpu_s"], N=N), 4), "n": len(sub(a, N))}
for d in (.05, .1, .2):
    for a in ("B", "F"): sens[f"delta{d}_{a}"] = {"H1": round(metric(a, three, delta=d, cls=H1C), 3), "false_assert": round(metric(a, fa, delta=d), 3), "NR_W1_iv": round(metric(a, nr, delta=d, cls=["W1", "iv"]), 3), "NR_W2_W4": round(metric(a, nr, delta=d, cls=["W2", "W4"]), 3)}
S["sensitivity"] = sens; S["peak_rss_mb_max_per_N"] = {N: max(v for (s, n), v in rss.items() if n == N) for N in (144, 576, 1152, 2304)}
S["traj_cpu_s_mean_per_episode"] = {N: round(m([r["traj_cpu_s"] for r in rec if r["N"] == N and r["arm"] == "A"]), 3) for N in (144, 576, 1152, 2304)}
F = S["arms"]["F"]; A = S["arms"]["A"]; D = S["arms"]["D"]
S["criteria"] = {"H1": F["H1_three_way"] >= .70 and S["diff_vs_A"]["F"]["H1"][0] >= .15 and S["diff_vs_A"]["F"]["H1"][1][0] > 0, "H2": F["false_assert_all"] <= .05 and F["false_assert_all"] <= A["false_assert_all"], "H3": F["W7_OOS"] >= .7 and F["OOS_false_alarm_i_ii_iv"] <= .05,
    "H4": all(D[k] <= .05 or D[k] <= A[k] - .10 for k in ("W8a_false", "W8b_false")) and any(D[k] <= .05 or D[k] <= A[k] - .10 for k in ("W8a_false", "W8b_false")),
    "H7a": max(S["arms"]["B"]["NR_W1_iv"], F["NR_W1_iv"]) >= .70 and min(S["arms"]["B"]["NR_W1_iv"], F["NR_W1_iv"]) >= .70, "H7b": F["NR_W2_W4"] <= .10}
S["verdict"] = "QUALIFIED_SYNTHETIC" if all(S["criteria"][k] for k in ("H1", "H2", "H3", "H4", "H7a", "H7b")) else "HOLD"
json.dump(S, open(f"{HERE}/evidence_spa06/SUMMARY_SPA06.json", "w"), indent=1)
print(json.dumps({k: S[k] for k in ("criteria", "verdict", "diff_vs_A", "sensitivity", "peak_rss_mb_max_per_N", "traj_cpu_s_mean_per_episode")}, indent=1)); print(json.dumps({a: {k: v for k, v in x.items() if k != "by_class_ok"} for a, x in S["arms"].items()}, indent=1)); print(json.dumps({a: x["by_class_ok"] for a, x in S["arms"].items()}))
