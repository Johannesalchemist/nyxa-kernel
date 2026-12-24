#!/usr/bin/env python3
"""SPA-01 aggregation per PREREG-SPA01 (+A1): four transfer verdicts reported separately; primary = mean(probe, comp) struct acc, B5 vs strongest baseline."""
import sys, json, glob, os
import numpy as np
from harness import save_atomic
D = sys.argv[1] if len(sys.argv) > 1 else "evidence_spa01"; U = [json.load(open(f)) for f in sorted(glob.glob(f"{D}/unit_seed*.json"))]; rng = np.random.default_rng(20261212)
ARMS = ["B2", "B3", "B4", "B4c", "B5"]; BASE = ["B1", "B2", "B3", "B4", "B4c"]
def items(sets, arm): return np.concatenate([np.concatenate([np.array(u["sets"][s][arm]["item_ok"], float) for s in sets]) for u in U])
def pitems(sets, arm): return np.concatenate([np.concatenate([np.array(u["pairs"][s][arm]["item_ok"], float) for s in sets]) for u in U])
def bs(d): m = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(2000)]; return [round(float(np.percentile(m, 2.5)), 4), round(float(np.percentile(m, 97.5)), 4)]
S = {"n_seeds": len(U), "identifiability_all_seeds": all(u["identifiability"]["gate_pass"] for u in U), "struct_acc": {}, "pair_acc": {}, "transfer_verdicts": {}}
for s in ["train", "lex", "syn", "syn_probe", "comp", "probe"]: S["struct_acc"][s] = {a: round(float(items([s], a).mean()), 4) for a in ARMS}
for s in ["lex", "syn", "syn_probe", "comp", "probe"]:
    S["pair_acc"][s] = {a: {"equal_f1": round(float(np.mean([u["pairs"][s][a]["equal_f1"] for u in U])), 4), "swap": round(float(np.mean([u["pairs"][s][a]["acc_by_kind"]["swap"] for u in U])), 3), "neg": round(float(np.mean([u["pairs"][s][a]["acc_by_kind"]["neg"] for u in U])), 3), "same": round(float(np.mean([u["pairs"][s][a]["acc_by_kind"]["same"] for u in U])), 3)} for a in BASE + ["B5"] if a != "B5" or True}
S["controls"] = {"B5_label_shuffle_struct_acc": {k: round(float(np.mean([u["controls"]["B5_label_shuffle_struct_acc"][k] for u in U])), 3) for k in U[0]["controls"]["B5_label_shuffle_struct_acc"]}}
def verdict(sets):   # B5 vs strongest NON-B5 structure arm on these sets (learned arms B2/B4/B4c and rule B3), paired item bootstrap
    cand = {a: items(sets, a) for a in ["B2", "B3", "B4", "B4c"]}; best = max(cand, key=lambda a: cand[a].mean()); d = items(sets, "B5") - cand[best]; return {"strongest_baseline": best, "b5": round(float(items(sets, "B5").mean()), 4), "baseline": round(float(cand[best].mean()), 4), "diff": round(float(d.mean()), 4), "ci95": bs(d), "learned_only_best": max(("B2", "B4", "B4c"), key=lambda a: cand[a].mean()), "diff_vs_best_learned": round(float((items(sets, "B5") - cand[max(("B2", "B4", "B4c"), key=lambda a: cand[a].mean())]).mean()), 4)}
S["transfer_verdicts"] = {"lexical(lex)": verdict(["lex"]), "syntactic(syn)": verdict(["syn"]), "syntactic_unseen(syn_probe)": verdict(["syn_probe"]), "compositional(comp)": verdict(["comp"]), "probe(all unseen)": verdict(["probe"])}
# semantic transfer: pair equivalence accuracy (all kinds) B5 vs best other arm
sem = {}
for s in ["lex", "syn", "syn_probe", "comp", "probe"]:
    cand = {a: pitems([s], a) for a in ["B1", "B2", "B3", "B4", "B4c"]}; best = max(cand, key=lambda a: cand[a].mean()); d = pitems([s], "B5") - cand[best]; sem[s] = {"b5": round(float(pitems([s], "B5").mean()), 4), "best_other": best, "other": round(float(cand[best].mean()), 4), "diff": round(float(d.mean()), 4), "ci95": bs(d)}
S["transfer_verdicts"]["semantic(pair equivalence)"] = sem
P = verdict(["probe", "comp"]); S["primary"] = {"mean(probe,comp) B5 vs strongest baseline": P, "met": bool(P["diff"] >= .10 and P["ci95"][0] > 0)}
base_known = items(["train"], "B5").mean() - max(items(["train"], a).mean() for a in ["B3", "B4", "B4c"]); S["known_form_regression_vs_best"] = round(float(base_known), 4)
S["recommendation"] = "QUALIFIED_S1" if S["primary"]["met"] and S["identifiability_all_seeds"] and base_known > -.03 else ("HOLD" if P["ci95"][1] < .0 or P["b5"] < .5 else "REVISE")
save_atomic(os.path.join(D, "SUMMARY.json"), S); print(json.dumps(S, indent=1))
