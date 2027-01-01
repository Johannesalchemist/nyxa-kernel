"""Deskriptive Diagnose ueber ALLE SPA-07-Trajektorien (N=2688, 7 Seeds x 13 Klassen x 8 Episoden), deterministisch regeneriert.
Keine neue Entscheidungsregel wird ausgewertet (kein Tuning)."""
import sys, os, json, collections
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "../spa07")); sys.path.insert(0, os.path.join(HERE, "../spa06"))
import spa07_run as R
from spa07_run import *
rows = []
for seed in range(1, 8):
    for cls in CLASSES:
        for i in range(8):
            T = traj6(cls, seed, i, 2688); W = T["world"]; o = T["obs"]; g = {}
            for ax in ("P", "Q"):
                for v in (0, 1): g[ax + str(v)] = sum(1 for q in o if q[0] == ax and q[1] == v and q[2] != "BLOCK")
            J = sum(1 for q in o if q[0] == "J"); filt_o = S5.filt(o, T["org"])
            rows.append({"cls": cls, "manP": W.manP, "manQ": W.manQ, "g": g, "J": J, "eqv": bool(eqv6(filt_o, .1, W.manP, W.manQ, True)), "n_int": sum(1 for q in o if q[0] != "S")})
def stats(sel):
    out = collections.Counter()
    for r in sel:
        mg = []
        if r["manP"]: mg += [r["g"]["P0"], r["g"]["P1"]]
        if r["manQ"]: mg += [r["g"]["Q0"], r["g"]["Q1"]]
        out["n"] += 1; out["eqv_true"] += r["eqv"]
        if mg: out["d_computable(>=3 je Wert)"] += min(mg) >= 3; out["balanced(min>=100)"] += min(mg) >= 100; out["min_group_sum"] += min(mg)
    return dict(out)
S = {"all_manipulable_episodes": stats([r for r in rows if r["manP"] or r["manQ"]]), "W1_iv_manipulable": stats([r for r in rows if r["cls"] in ("W1", "iv") and (r["manP"] or r["manQ"])]), "W1_iv_both_manip": stats([r for r in rows if r["cls"] in ("W1", "iv") and r["manP"] and r["manQ"]]), "W1_iv_single_axis": stats([r for r in rows if r["cls"] in ("W1", "iv") and (r["manP"] != r["manQ"])]), "W1_iv_none": stats([r for r in rows if r["cls"] in ("W1", "iv") and not (r["manP"] or r["manQ"])])}
S["median_min_group_both_manip"] = sorted(min(r["g"].values()) for r in rows if r["manP"] and r["manQ"])[len([r for r in rows if r["manP"] and r["manQ"]]) // 2]
S["share_world_types_W1_iv"] = {str(k): sum(1 for r in rows if r["cls"] in ("W1", "iv") and (r["manP"], r["manQ"]) == k) for k in [(True, True), (True, False), (False, True), (False, False)]}
json.dump(S, open(os.path.join(HERE, "diagnose_allocation_spa07.json"), "w"), indent=1, default=str); print(json.dumps(S, indent=1, default=str))
