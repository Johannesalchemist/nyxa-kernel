#!/usr/bin/env python3
"""SPA-02 aggregation per PREREG-SPA02 (criteria B1-B4, C1-C3, A1, D1). Episode-level bootstrap (micro: 21 episodes) / seed-level (natural: 7 seeds)."""
import sys, json, glob, os
import numpy as np
from harness import save_atomic
D = sys.argv[1] if len(sys.argv) > 1 else "evidence_spa02"; U = [json.load(open(f)) for f in sorted(glob.glob(f"{D}/unit_seed*.json"))]; rng = np.random.default_rng(20261213)
def bci(x, B=4000): x = np.asarray(x, float); m = [x[rng.integers(0, len(x), len(x))].mean() for _ in range(B)]; return [round(float(np.percentile(m, 2.5)), 4), round(float(np.percentile(m, 97.5)), 4)]
EP = [e for u in U for e in u["micro"]]; S = {"n_seeds": len(U), "n_episodes": len(EP), "micro": {}, "criteria": {}}
arms = ["OpL", "TAG", "TAG_sp01", "OpL_shuffle", "OpL_world", "OpL_permworld", "OpL_textonly"]
def col(arm, k, cat="unseen_mean"): return np.array([e["by_k"][str(k)][arm][cat] for e in EP])
for k in (8, 16, 32, 64, 256): S["micro"][str(k)] = {a: {c: round(float(col(a, k, c).mean()), 3) for c in ("seen", "C1_negpass", "C2_conn_clause", "C3_conn_negpass", "unseen_mean")} for a in arms}
S["micro"]["frozen_other"] = {a: round(float(np.mean([e["frozen_other"][a]["unseen_mean"] for e in EP])), 3) for a in ("OpL", "TAG")}
S["micro"]["mi_voice_obs_bits_max"] = round(max(e["mi_voice_obs_bits"] for e in EP), 5); S["micro"]["ops_recovered_k256"] = round(float(np.mean([e["learned_ops"]["correct"] / e["learned_ops"]["n"] for e in EP])), 3)
strong = lambda k: max(("TAG", "TAG_sp01"), key=lambda a: col(a, k).mean())
d = col("OpL", 64) - col(strong(64), 64); S["criteria"]["B1_OpL_minus_best_TAG_k64"] = {"diff": round(float(d.mean()), 4), "ci95": bci(d), "baseline": strong(64), "met": bool(d.mean() >= .10 and bci(d)[0] > 0)}
d2 = col("OpL", 64) - np.array([e["frozen_other"]["OpL"]["unseen_mean"] for e in EP]); S["criteria"]["B2_OpL_minus_frozen_other"] = {"diff": round(float(d2.mean()), 4), "ci95": bci(d2), "met": bool(d2.mean() >= .30)}
S["criteria"]["B3_shuffle_le_0.30"] = {"shuffle": round(float(col("OpL_shuffle", 64).mean()), 3), "met": bool(col("OpL_shuffle", 64).mean() <= .30)}
d4 = col("OpL", 64, "seen") - np.maximum(col("TAG", 64, "seen"), col("TAG_sp01", 64, "seen")); S["criteria"]["B4_no_regression_seen"] = {"diff": round(float(d4.mean()), 4), "met": bool(d4.mean() > -.03)}
for k in (64, 256): dc = col("OpL_world", k) - col("OpL_permworld", k); S["criteria"][f"C1_world_minus_permworld_k{k}"] = {"diff": round(float(dc.mean()), 4), "ci95": bci(dc), "met": bool(dc.mean() >= .10 and bci(dc)[0] > 0)}
S["criteria"]["C2_textonly_chance"] = {"textonly": round(float(col("OpL_textonly", 64).mean()), 3), "met": bool(col("OpL_textonly", 64).mean() <= .30)}; S["criteria"]["C3_MI_lt_0.05bit"] = {"max": S["micro"]["mi_voice_obs_bits_max"], "met": bool(S["micro"]["mi_voice_obs_bits_max"] < .05)}
dw = col("OpL_world", 64) - col("OpL", 64); S["micro"]["world_minus_labels_k64"] = {"diff": round(float(dw.mean()), 4), "ci95": bci(dw)}
# natural
nat = {}
for nm in ("train", "lex", "syn", "syn_probe", "comp", "probe"): nat[nm] = {a: round(float(np.mean([u["natural"]["base"][nm][a] for u in U])), 4) for a in ("OpL", "TAG", "TAG_sp01")}
S["natural_base"] = nat; S["natural_learned_ops_seed1"] = U[0]["natural"]["learned"]
S["criteria"]["A1_comp>=0.95_lex=1_train_no_regression"] = {"comp": nat["comp"]["OpL"], "lex": nat["lex"]["OpL"], "train": nat["train"]["OpL"], "met": bool(nat["comp"]["OpL"] >= .95 and nat["lex"]["OpL"] >= .999 and nat["train"]["OpL"] >= max(nat["train"]["TAG"], nat["train"]["TAG_sp01"]) - .03)}
ks = {}
for nm in ("syn", "syn_probe", "probe"):
    ks[nm] = {k: {a: round(float(np.mean([u["natural"]["kshot"][nm][k][a] for u in U])), 4) for a in ("OpL", "TAG", "TAG_sp01")} for k in ("0", "4", "8", "16")}
S["natural_kshot"] = ks; ok = []
for nm in ("syn_probe", "probe"):
    g = np.array([u["natural"]["kshot"][nm]["16"]["OpL"] - u["natural"]["kshot"][nm]["0"]["OpL"] for u in U]); t = np.array([u["natural"]["kshot"][nm]["16"]["OpL"] - max(u["natural"]["kshot"][nm]["16"]["TAG"], u["natural"]["kshot"][nm]["16"]["TAG_sp01"]) for u in U])
    S["criteria"][f"D1_{nm}"] = {"gain_vs_k0": round(float(g.mean()), 4), "gain_ci95": bci(g), "vs_TAG_k16": round(float(t.mean()), 4), "vs_TAG_ci95": bci(t), "met": bool(g.mean() >= .10 and bci(g)[0] > 0 and t.mean() >= .10 and bci(t)[0] > 0)}; ok.append(S["criteria"][f"D1_{nm}"]["met"])
B = all(S["criteria"][k]["met"] for k in S["criteria"] if k[0] == "B"); C = all(S["criteria"][k]["met"] for k in S["criteria"] if k[0] == "C"); A = S["criteria"]["A1_comp>=0.95_lex=1_train_no_regression"]["met"] and all(ok)
S["verdict"] = {"B_all": B, "C_all": C, "natural_A1_D1": A, "label": "QUALIFIED_NATURAL" if (B and C and A) else "QUALIFIED_SYNTHETIC" if (B and C) else ("HOLD" if not (S["criteria"]["B1_OpL_minus_best_TAG_k64"]["met"] or S["criteria"]["C1_world_minus_permworld_k64"]["met"]) else "REVISE")}
save_atomic(os.path.join(D, "SUMMARY.json"), S); print(json.dumps(S, indent=1))
