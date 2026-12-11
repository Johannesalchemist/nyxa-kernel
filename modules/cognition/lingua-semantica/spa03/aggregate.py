import json, glob, os, random, statistics as st
from collections import defaultdict
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evidence_spa03"); rng = random.Random(20261211)
def boot(vals_by_seed, f, n=2000):
    ks = list(vals_by_seed); out = []
    for _ in range(n):
        s = [rng.choice(ks) for _ in ks]; out.append(f([x for k in s for x in vals_by_seed[k]]))
    out.sort(); return out[int(.025 * n)], out[int(.975 * n)]
m = lambda x: sum(x) / len(x) if x else float("nan")
A = [json.load(open(p)) for p in sorted(glob.glob(f"{D}/unit_a_seed*.json"))]; S = {}
S["A"] = {"seeds": len(A)}
for k in ("64", "128", "256"):
    S["A"][k] = {a: {g: round(m([r["k"][k]["acc"][a][g] for r in A]), 4) for g in ("seen", "U1", "U2", "U3", "U4", "U5")} for a in ("OpL", "TAG_op", "OpL_shuffle", "frozen_other")}
U = ("U1", "U2", "U3", "U4", "U5")
per = {r["seed"]: [m([r["k"]["128"]["acc"]["OpL"][g] for g in U]) - m([r["k"]["128"]["acc"]["TAG_op"][g] for g in U])] for r in A}
S["A"]["A1_OpL_minus_TAGop_U_mean"] = round(m([x[0] for x in per.values()]), 4); S["A"]["A1_CI"] = [round(x, 4) for x in boot(per, m)]
bt = defaultdict(list)
for r in A:
    for t, v in r["k"]["128"]["seen_by_type"].items(): bt[t].append(v["OpL"])
S["A"]["A2_seen_type_OpL"] = {t: round(m(v), 3) for t, v in bt.items()}; S["A"]["A2_min_new_op"] = round(min(m(bt[t]) for t in ("poss", "nec", "qall", "qsome", "c_cond", "c_bef", "c_aft", "c_conc")), 3)
S["A"]["A3_shuffle_max_U"] = round(max(m([r["k"]["128"]["acc"]["OpL_shuffle"][g] for r in A]) for g in U), 3)
S["A"]["word_table_correct_mean"] = round(m([r["k"]["128"]["word_table_correct"] for r in A]), 3)
B = [json.load(open(p)) for p in sorted(glob.glob(f"{D}/unit_b_seed*.json"))]; rec = [dict(x, seed=b["seed"]) for b in B for x in b["rec"]]; Bs = {"seeds": len(B)}
def sel(a, cat=None): return [r for r in rec if r["agent"] == a and (cat is None or r["cat"] == cat)]
for a in ("D_active", "D_passive", "D_random", "SYM", "OPL_FIXED", "D_active_null"):
    r2 = sel(a, "ii"); r1 = sel(a, "i"); r3 = sel(a, "iii"); news = [r for r in sel(a) if r["decision"] == "NEW"]
    Bs[a] = {"disc_rate_ii": round(m([r["correct"] and r["decision"] == "NEW" for r in r2]), 3), "n_ii": len(r2), "false_alarm_i(NEW in i)": round(m([r["decision"] == "NEW" for r in r1]), 3),
             "wrong_share_of_NEW": round(m([not r["correct"] for r in news]), 3) if news else None, "n_NEW": len(news), "abstain_iii": round(m([r["decision"] == "ABSTAIN" for r in r3]), 3), "n_iii": len(r3),
             "NEW_rate_all": round(m([r["decision"] == "NEW" for r in sel(a)]), 3), "mean_int": round(m([r["nint"] for r in sel(a)]), 2), "mean_obs": round(m([r["nint"] + r["npas"] for r in sel(a)]), 2)}
def diff(a, b):
    d = defaultdict(list)
    for x, y in zip(sel(a, "ii"), sel(b, "ii")): d[x["seed"]].append(int(x["correct"] and x["decision"] == "NEW") - int(y["correct"] and y["decision"] == "NEW"))
    return round(m([v for l in d.values() for v in l]), 3), [round(x, 3) for x in boot(d, m)]
Bs["D1_diffs"] = {b: diff("D_active", b) for b in ("SYM", "D_passive", "D_random")}
fa = [r for r in rec if r["agent"] == "D_active"]
firsts = [r for r in fa if r["first"] and (r["cat"] != "iii")]; reuse = [r for r in fa if r["reuse"] and r["cat"] != "iii"]
Bs["D5"] = {"int_first": round(m([r["nint"] for r in firsts]), 2), "int_reuse": round(m([r["nint"] for r in reuse]), 2), "n_reuse": len(reuse), "n_first": len(firsts)}
poi = [r for r in fa if r["poisoned"] and r["cat"] != "iii"]; Bs["D5"]["poison_detected"] = round(m([bool(r["detected"]) for r in poi]), 3) if poi else None; Bs["D5"]["n_poison"] = len(poi)
poi3 = [r for r in fa if r["poisoned"] and r["cat"] == "iii"]; Bs["D5"]["poison_detected_iii"] = round(m([bool(r["detected"]) for r in poi3]), 3) if poi3 else None; Bs["D5"]["n_poison_iii"] = len(poi3)
acc_a = [r for r in sel("D_active", "ii") if r["ok"]]; idx = {(r["seed"], r["ep"]) for r in acc_a}; of = [r for r in sel("OPL_FIXED", "ii") if (r["seed"], r["ep"]) in idx]
Bs["D6"] = {"acc_active": round(m([r["acc"] for r in acc_a]), 3), "acc_opl_fixed_same_eps": round(m([r["acc"] for r in of]), 3), "n": len(acc_a), "coverage_ii": round(len(acc_a) / max(1, len(sel("D_active", "ii"))), 3)}
S["B"] = Bs; json.dump(S, open(f"{D}/SUMMARY_SPA03.json", "w"), indent=1); print(json.dumps(S, indent=1))
