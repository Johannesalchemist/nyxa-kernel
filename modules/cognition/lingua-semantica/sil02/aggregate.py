#!/usr/bin/env python3
"""Aggregate per-seed evidence -> evidence_sil02_summary.json (atomic) + printed tables. Criteria as preregistered (PREREG-SIL02.md + A1/A2)."""
import sys, json, glob, os
import numpy as np
from harness import save_atomic
D = sys.argv[1] if len(sys.argv) > 1 else "evidence_sil02"; U = [json.load(open(f)) for f in sorted(glob.glob(f"{D}/unit_seed*.json"))]; rng = np.random.default_rng(20261211)
def ci(x, B=2000):
    x = np.asarray(x, float); bs = [x[rng.integers(0, len(x), len(x))].mean() for _ in range(B)]; return [round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)]
def tci(per_seed):   # seed-level mean +- t95 (n small)
    a = np.array(per_seed, float); n = len(a); t = {2: 12.7, 3: 4.3, 4: 3.18, 5: 2.78, 6: 2.57, 7: 2.45, 8: 2.36}.get(n, 2.0); h = t * a.std(ddof=1) / np.sqrt(n) if n > 1 else float("nan"); return [round(float(a.mean() - h), 4), round(float(a.mean() + h), 4)]
S = {"seeds": [u["seed"] for u in U], "n_seeds": len(U), "A": {}, "B": {}}
# ---------- 02A ----------
for m in ("S1", "S2", "S3", "S4"):
    S["A"][m] = {}
    for sub in ("hold|unseen_dom", "hold|seen_dom", "probe|unseen_dom", "probe|seen_dom", "pooled"):
        for k in ("macro_f1", "harmful_merge", "acc"): v = [u["A"]["methods"][m][sub][k] for u in U]; S["A"][m][f"{sub}:{k}"] = {"mean": round(float(np.mean(v)), 4), "ci95_seed_t": tci(v)}
S["A"]["controls"] = {"shortcut": {k: round(float(np.mean([u["A"]["controls"]["shortcut_surface_only_acc"][k] for u in U])), 3) for k in U[0]["A"]["controls"]["shortcut_surface_only_acc"]}, "label_shuffle_S3": {k: round(float(np.mean([u["A"]["controls"]["label_shuffle_S3_acc"][k] for u in U])), 3) for k in U[0]["A"]["controls"]["label_shuffle_S3_acc"]}}
S["A"]["doc_dedup"] = {m: {k: round(float(np.mean([u["A"]["doc_dedup"][m][c][k] for u in U for c in u["A"]["doc_dedup"][m]])), 4) for k in ("cluster_loss_rate", "dup_removal_rate", "repetition_inflation_raw", "repetition_inflation_after_dedup")} for m in ("S1", "S2", "S3", "S4")}
base = max(("S1", "S2"), key=lambda m: S["A"][m]["pooled:macro_f1"]["mean"]); best = max(("S3", "S4"), key=lambda m: S["A"][m]["pooled:macro_f1"]["mean"])
S["A"]["criterion"] = {"strongest_baseline": base, "best_relational": best, "macro_f1_gain_pooled": round(S["A"][best]["pooled:macro_f1"]["mean"] - S["A"][base]["pooled:macro_f1"]["mean"], 4), "harm_reduction_vs_S1": round(S["A"]["S1"]["pooled:harmful_merge"]["mean"] - S["A"][best]["pooled:harmful_merge"]["mean"], 4)}
S["A"]["criterion"]["probe_only_macro_f1_gain"] = round(np.mean([S["A"][best][f"probe|{d}:macro_f1"]["mean"] for d in ("unseen_dom", "seen_dom")]) - np.mean([S["A"][base][f"probe|{d}:macro_f1"]["mean"] for d in ("unseen_dom", "seen_dom")]), 4)
S["A"]["criterion"]["met_plus010_and_harm010_pooled"] = bool(S["A"]["criterion"]["macro_f1_gain_pooled"] >= .10 and S["A"]["criterion"]["harm_reduction_vs_S1"] >= .10)
# ---------- 02B/D ----------
IT = lambda k: np.concatenate([np.array(u["item_correct_final"][k], float) for u in U])
def diff(a, b): d = IT(a) - IT(b); bs = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(2000)]; return {"mean": round(float(d.mean()), 4), "ci95_item_bootstrap": [round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)], "per_seed": [round(float(np.mean(np.array(u["item_correct_final"][a], float) - np.array(u["item_correct_final"][b], float))), 4) for u in U]}
acc = {k: round(float(IT(k).mean()), 4) for k in U[0]["item_correct_final"]}; S["B"]["final_acc_pooled"] = acc
S["B"]["gate"] = {"per_seed_gap": [u["gate"]["gap"] for u in U], "pass_all_seeds": all(u["gate"]["pass"] for u in U), "mean_gap": round(float(np.mean([u["gate"]["gap"] for u in U])), 4)}
S["B"]["best_fixed_on_learning"] = [u["best_fixed_on_learning"] for u in U]
for L in ("relmem", "bandit"):
    S["B"][f"{L}_minus_fixed_best"] = diff(L, "fixed_best"); S["B"][f"{L}_minus_frozen"] = diff(L, "frozen_after_P0"); S["B"][f"{L}_minus_random"] = diff(L, "random")
S["B"]["relmem_minus_bandit"] = diff("relmem", "bandit")
for ab in ("rm_noErr", "rm_noDecay", "rm_shuffle", "rm_randfeat"): S["B"][f"relmem_minus_{ab}"] = diff("relmem", ab)
orc_gap = acc["oracle"] - acc["fixed_best"]; S["B"]["oracle_gap_final"] = round(orc_gap, 4); S["B"]["share_of_oracle_gap_closed_relmem"] = round((acc["relmem"] - acc["fixed_best"]) / orc_gap, 3) if orc_gap > 0 else None
S["B"]["forgetting_mean"] = {k: round(float(np.mean([u["B"]["forgetting"][k] for u in U])), 4) for k in U[0]["B"]["forgetting"]}
S["B"]["prequential_by_phase"] = {ph: {k: round(float(np.mean([u["B"]["phase_prequential"][ph][k] for u in U])), 4) for k in ("bandit", "relmem")} for ph in ("P0", "P1", "P2", "P3")}
S["B"]["calibration_final"] = {k: {m: round(float(np.mean([u["B"]["final_calibration"][k][m] for u in U])), 4) for m in ("ece", "brier")} for k in ("relmem", "bandit", "frozen_after_P0")}
S["B"]["cum_cost_us_per_item_learning"] = {k: round(float(np.mean([u["B"]["cum_cost_us"][k] / 3600 for u in U])), 1) for k in U[0]["B"]["cum_cost_us"]}
S["B"]["adapt_steps"] = {ph: {k: [u["B"]["adapt_steps"][ph][k] for u in U] for k in ("bandit", "relmem")} for ph in ("P1", "P2")}
S["B"]["chosen_P2_relmem_mean"] = np.mean([u["B"]["chosen"]["P2"]["relmem"] for u in U], 0).round(3).tolist()
# ---------- qualification ----------
c1 = S["B"]["relmem_minus_fixed_best"]; c2 = S["B"]["relmem_minus_frozen"]
crit = {"1_gain_ge_0.10_over_best_fixed_and_CI_gt0": bool(c1["mean"] >= .10 and c1["ci95_item_bootstrap"][0] > 0), "2_learning_gt_frozen_CI_gt0": bool(c2["mean"] > 0 and c2["ci95_item_bootstrap"][0] > 0), "3_forgetting_le_0.03": bool(S["B"]["forgetting_mean"]["relmem"] >= -.03),
        "4_memory_content_matters(shuffle/randfeat give no gain)": bool(S["B"]["relmem_minus_rm_shuffle"]["ci95_item_bootstrap"][0] > 0 and S["B"]["relmem_minus_rm_randfeat"]["ci95_item_bootstrap"][0] > 0), "5_gate_pass_all_seeds": S["B"]["gate"]["pass_all_seeds"]}
S["qualification"] = {"criteria": crit, "all_met": all(crit.values()), "oracle_gap_makes_crit1_unreachable": bool(orc_gap < .10), "recommendation": "QUALIFIED" if all(crit.values()) else ("HOLD" if (not crit["5_gate_pass_all_seeds"] or c1["ci95_item_bootstrap"][1] < 0) else "REVISE")}
save_atomic(os.path.join(D, "SUMMARY.json"), S); print(json.dumps({k: S[k] for k in ("n_seeds", "qualification")}, indent=1)); print(json.dumps(S["A"]["criterion"], indent=1)); print(json.dumps({k: S["B"][k] for k in ("final_acc_pooled", "gate", "oracle_gap_final", "share_of_oracle_gap_closed_relmem", "forgetting_mean", "calibration_final")}, indent=1))
for k in ("relmem_minus_fixed_best", "relmem_minus_frozen", "relmem_minus_bandit", "bandit_minus_fixed_best", "relmem_minus_rm_shuffle", "relmem_minus_rm_randfeat", "relmem_minus_rm_noErr", "relmem_minus_rm_noDecay"): print(k, {a: b for a, b in S["B"][k].items() if a != "per_seed"})
