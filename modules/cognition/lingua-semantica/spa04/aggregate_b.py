import json, glob, os
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evidence_spa04b"); rec = [r for p in sorted(glob.glob(f"{D}/unit_seed*.json")) for r in json.load(open(p))["rec"]]; m = lambda x: round(sum(x) / len(x), 3) if x else None
def sel(c, fit=None): return [r for r in rec if r["cls"] == c and (fit is None or r["fit"] == fit)]
S = {}
for fit in (False, True):
    k = "with_fit_test" if fit else "no_fit_test"; o = {}
    o["W1_NO_RELATION"] = m([r["decision"] == "NO_RELATION" for r in sel("W1", fit)])
    o["W2_error"] = m([r["decision"] == "NO_RELATION" or (r["claim"] and r["S_hat"] != r["truth"]) for r in sel("W2", fit)]); o["W2_claim_correct"] = m([r["claim"] and r["S_hat"] == r["truth"] for r in sel("W2", fit)])
    for c in ("W3", "W4", "W6"): o[c + "_claim_rate"] = m([r["claim"] for r in sel(c, fit)])
    o["W7_table_claim_rate"] = m([r["decision"] in ("NEW", "KNOWN", "NO_RELATION") for r in sel("W7", fit)]); o["W7_OOS_or_UNKNOWN"] = m([r["decision"] in ("OUT_OF_SPACE", "UNKNOWN") for r in sel("W7", fit)])
    for c in CLS if (CLS := ["W1", "W2", "W3", "W4", "W6", "W7"]) else []: o[c + "_decisions"] = {d: sum(r["decision"] == d for r in sel(c, fit)) for d in sorted({r["decision"] for r in sel(c, fit)})}
    S[k] = o
b = [r for r in rec if r["cls"] == "base" and not r["fit"]]; w5 = [r for r in rec if r["cls"] == "W5"]
S["W5"] = {"correct_noise_.10": m([r["correct"] for r in w5]), "correct_noise_.04_same_episodes": m([r["correct"] for r in b])}; S["W5"]["loss"] = round(S["W5"]["correct_noise_.04_same_episodes"] - S["W5"]["correct_noise_.10"], 3)
bf = [r for r in rec if r["cls"] == "base" and r["fit"]]; S["G5_added_false_OOS"] = round(m([r["decision"] == "OUT_OF_SPACE" for r in bf]) - m([r["decision"] == "OUT_OF_SPACE" for r in b]), 3)
n = S["with_fit_test"]; z = S["no_fit_test"]
S["criteria_with_fit_test"] = {"G1": all(x <= .05 for x in (n["W2_error"], n["W3_claim_rate"], n["W4_claim_rate"], n["W6_claim_rate"], n["W7_table_claim_rate"])), "G2": n["W1_NO_RELATION"] >= .7, "G3": n["W7_OOS_or_UNKNOWN"] >= .8, "G4": S["W5"]["loss"] <= .15, "G5": S["G5_added_false_OOS"] <= .05, "G6": n["W3_claim_rate"] <= .05}
json.dump(S, open(f"{D}/SUMMARY_SPA04b.json", "w"), indent=1); print(json.dumps(S, indent=1))
