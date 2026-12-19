"""Vorab-Tests SPA-08 (T1-T10). Exit 1 bei Abweichung. Keine Weltergebnisse (Entscheidungsqualitaet) werden ausgewertet."""
import sys, os, ast, json, random, math, itertools
import ident as I, ident_ref as R
import spa08_run as M
from spa08_run import *
res = {}; fails = []
def chk(name, ok, info=None):
    res[name] = {"ok": bool(ok), "info": info}
    if not ok: fails.append(name)
# T1 Referenz (200 Zufalls-Zaehlkonfigurationen inkl. Randfaelle)
rng = random.Random(8100); mism = []; nstate = {}
for k in range(200):
    manP, manQ = rng.choice([(True, True), (True, False), (False, True), (False, False)]); idx = rng.randrange(15); kind = ["leer", "nurJ", "nurP", "alles", "zufall", "eineZelle"][k % 6]; o = []
    for _ in range(rng.randint(0, 400) if kind != "leer" else 0):
        if kind == "nurJ" or (kind == "zufall" and rng.random() < .3): c = rng.choice(I.CELLS); o.append(("J", c[0], c[1], rng.random() < .5))
        elif kind == "nurP" or (kind == "zufall" and rng.random() < .5): o.append(("P", rng.choice([0, 1]), rng.choice([0, 1, "BLOCK"])))
        elif kind == "eineZelle": o.append(("S", (1, 1)))
        else:
            t = rng.choice("SJPQ"); c = rng.choice(I.CELLS); o.append(("S", c) if t == "S" else ("J", c[0], c[1], rng.random() < .5) if t == "J" else (t, rng.choice([0, 1]), rng.choice([0, 1, "BLOCK"])))
    o = [x for x in o if x[0] in ("S", "J") and manP and manQ or x[0] == "S" or (x[0] == "P" and manP) or (x[0] == "Q" and manQ)]  # nur konsistente Daten (Abfragetypen muessen verfuegbar sein)
    a = I.certify(o, manP, manQ, I.HYP[idx]); b, lam = R.certify_ref(o, manP, manQ, idx); nstate[a["state"]] = nstate.get(a["state"], 0) + 1
    if a["state"] != b or (lam is not None and abs(a["lambda"] - lam) > 1e-9): mism.append((k, a["state"], b))
chk("T1_referenz_200", not mism, {"mismatches": mism[:5], "state_counts": nstate})
# T2 Allokation per Konstruktion
bad = []
for seed in (1, 2, 3):
    for cls in ("W1", "iv", "i", "ii", "W2", "W4", "W6"):
        for ep in range(4):
            T = traj8(cls, seed, ep, 2688, "bal", M.FRAC); W = T["world"]; g = {a + str(v): sum(1 for q in T["obs"] if q[0] == a and q[1] == v) for a in "PQ" for v in (0, 1)}; nint = round(2688 * M.FRAC)
            Jn = {c: sum(1 for q in T["obs"] if q[0] == "J" and (q[1], q[2]) == c) for c in CELLS}
            if W.manP and W.manQ:
                exp = (nint - 96) // 4 - 1
                if min(Jn.values()) < 24 or min(g.values()) < exp: bad.append((seed, cls, ep, "both", min(Jn.values()), min(g.values()), exp))
            elif W.manP or W.manQ:
                ks = ("P0", "P1") if W.manP else ("Q0", "Q1")
                if min(g[k] for k in ks) < nint // 2 - 1 - 3: bad.append((seed, cls, ep, "single", [g[k] for k in ks]))
chk("T2_allokation_konstruktion", not bad, {"violations": bad[:5]})
# T3 Orakelfreiheit statisch
tree = ast.parse(open("ident.py").read()); imps = [n.names[0].name for n in ast.walk(tree) if isinstance(n, ast.Import)] + [n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
args = [a.arg for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "certify" for a in n.args.args]
chk("T3_orakelfrei_statisch", imps == ["math"] and args == ["obs", "manP", "manQ", "Sstar", "params"], {"imports": imps, "certify_args": args})
# T4 strukturell nicht identifizierbar: keine Manipulation, beliebig viele Daten
W = World(UNK["IMPL"], .5, .5, False, False); r = random.Random(1); big = [W.passive(r) for _ in range(20000)]
st = {I.certify(big, False, False, S)["state"] for S in I.HYP}
chk("T4_strukturell_unidentifizierbar", st == {"UNIDENTIFIABLE"}, sorted(st))
# T5 identifizierbar, schlechte Abfragestrategie
Wb = World(FULL, .5, .5, True, True); o = [Wb.do(r, ("J",) + c) for c in I.CELLS[:3] for _ in range(100)]; S5s = I.certify(o, True, True, frozenset(I.CELLS[:3]))
o2 = [("P", 1, r.choice([0, 1])) for _ in range(400)]; S5b = I.certify(o2, True, False, frozenset([(1, 1), (0, 0)]))
chk("T5_schlechte_strategie", S5s["state"] == "INSUFFICIENT_COVERAGE" and S5s["structural"] and S5b["state"] == "INSUFFICIENT_COVERAGE" and S5b["structural"], {"nur3Zellen": S5s["state"], "nurP1": S5b["state"]})
# T6 seltene Zellen / Grenzfall 28 vs 29 und f_min
def exp_obs(k): return [("P", 1, 1)] * k + [("P", 0, 0)] * 40 + [("P", 0, 0)] * 0
def st_for(k, fmin):
    o = [("P", 1, 1)] * k + [("P", 0, 0)] * 60 + [("P", 0, 1)] * 0; p = dict(I.PARAMS); p["f_min"] = fmin
    # S* = {(1,1),(0,0)}; abwesend (1,0): P(1) Expositionen = k; abwesend (0,1): P(0) Expositionen = 60
    return I.certify(o + [("P", 0, 0)] * 0, True, False, frozenset([(1, 1), (0, 0)]), p)
r28, r29 = st_for(28, .1), st_for(29, .1); r58, r59 = st_for(58, .05), st_for(59, .05)
chk("T6_absenzgrenze", r28["absence_ok"] is False and r29["absence_ok"] is True and r58["absence_ok"] is False and r59["absence_ok"] is True, {"28": r28["absence_budget_min"], "29": r29["absence_budget_min"], "58@.05": r58["absence_budget_min"], "59@.05": r59["absence_budget_min"]})
# T7 hoher Posterior bei unzureichender Abdeckung (nur passive Daten, beide Variablen manipulierbar)
found = None
for sd in range(1, 60):
    r = random.Random(sd); Wp = World(r.choice(list(UNK.values())), r.uniform(.2, .8), r.uniform(.2, .8), True, True); o = [Wp.passive(r) for _ in range(1344)]; p = posterior(o); i = max(range(15), key=lambda j: p[j])
    if p[i] >= .95 and HYP[i] != FULL: found = (sd, round(p[i], 4), I.certify(o, True, True, HYP[i])["state"]); break
chk("T7_hoher_posterior_unzureichend", found is not None and found[2] == "INSUFFICIENT_COVERAGE", found)
# T8 Sensitivitaet (Monotonie + Aenderungsraten) auf echten Trajektorien (Daten, keine Entscheidungsqualitaet)
cfgs = []
for seed in (1, 2):
    for cls in ("W1", "ii", "W6", "W2"):
        for pol in ("eig", "bal"):
            T = traj8(cls, seed, 0, 1344, pol, M.FRAC); o = S5.filt(T["obs"], T["org"]); p = post_of(T["ll_f"]); i = max(range(15), key=lambda j: p[j]); cfgs.append((o, T["world"].manP, T["world"].manQ, HYP[i]))
def ok_with(**kw): return [I.certify(o, mp, mq, S, dict(I.PARAMS, **kw))["state"] == "CERTIFIED" for o, mp, mq, S in cfgs]
base = ok_with(); var = {"lnLR=ln10": ok_with(lnLR=math.log(10)), "lnLR=ln50": ok_with(lnLR=math.log(50)), "f_min=.05": ok_with(f_min=.05), "f_min=.20": ok_with(f_min=.20), "support=5": ok_with(support_min=5)}
mono = all(not v or b for v, b in zip(var["lnLR=ln50"], base)) and all(not v or b for v, b in zip(var["f_min=.05"], base)) and all(not v or b for v, b in zip(var["support=5"], base)) and all(not b or v for v, b in zip(var["lnLR=ln10"], base)) and all(not b or v for v, b in zip(var["f_min=.20"], base))
chk("T8_sensitivitaet_monoton", mono, {"n_configs": len(cfgs), "zertifiziert_basis": sum(base), **{k: sum(v) for k, v in var.items()}})
# T9 Lambda unabhaengig von Ausgaengen, Posterior nicht
oa = [("P", 1, 1)] * 50 + [("P", 0, 0)] * 50; ob = [("P", 1, 0)] * 50 + [("P", 0, 1)] * 50; Sx = frozenset([(1, 1), (0, 0)])
la, lb = I.certify(oa, True, False, Sx)["lambda"], I.certify(ob, True, False, Sx)["lambda"]; pa, pb = posterior(oa), posterior(ob)
chk("T9_lambda_design_nicht_evidenz", abs(la - lb) < 1e-12 and max(abs(x - y) for x, y in zip(pa, pb)) > .05, {"lambda_a": la, "lambda_b": lb, "posterior_diff": max(abs(x - y) for x, y in zip(pa, pb))})
# T11 (A3) Interventionsanteil, Homogenitaetstest-Variante, Ceiling-Bezug
chk("T11_A3_parameter", abs(M.FRAC - 2 / 3) < 1e-12 and "hom_test8" in open("spa08_run.py").read().split("def decide8")[1].split("NS = ")[0], {"FRAC": M.FRAC})
mcd = json.load(open("ceiling_mc_design_options.json"))["frac=0.67,N=2688"]
chk("T10b_A3_obergrenze_MC", mcd["ceil_worst"] * 0.80 >= 0.55 - 1e-9 and abs(mcd["ceil_worst"] - 0.727) < .02, {"MC_worst": mcd["ceil_worst"], "MC_unifp": mcd["ceil_unifp"], "0.55/MC_worst": round(0.55 / mcd["ceil_worst"], 3)})
# T10 Obergrenze (urspruengliches Design 1/2, in A2 dokumentiert): analytisch vs. Monte Carlo (ceiling_mc.json)
mc = json.load(open("ceiling_mc.json")); an = json.load(open("power_calc.json"))["neu_1/2_passiv"]["Obergrenze_NR_W1_iv_(Welttypen .49/.42/.09)"]
res["T10_historisch_A2_Design_1/2"] = {"ok": False, "superseded_by": "T10b (A3)", "info": {"analytisch": an, "mc_worstcase_p.5": mc["neu_1/2"]["mc_p.5"]["ceiling_NR_W1_iv"], "mc_p~U(.1,.9)": mc["neu_1/2"]["mc_p~U(.1,.9)"]["ceiling_NR_W1_iv"]}}
json.dump(res, open("prerun_tests_result.json", "w"), indent=1, default=str); print(json.dumps(res, indent=1, default=str)); print("FAILS:", fails); sys.exit(0 if not fails else 1)
