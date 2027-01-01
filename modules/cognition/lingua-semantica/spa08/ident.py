"""SPA-08 Identifizierbarkeitspruefung. Eingabe NUR: Beobachtungen (eindeutige Herkunft), Manipulierbarkeit aus der Schnittstelle (manP, manQ), Hypothese S*, Konstanten.
Kein Weltobjekt, keine Wahrheitstabelle, keine Marginalien, keine Rauschrate des Simulators. Nur `math` wird importiert (statisch getestet)."""
import math
ETA = 0.10; CELLS = [(1, 1), (1, 0), (0, 1), (0, 0)]
HYP = [frozenset(c for i, c in enumerate(CELLS) if m >> i & 1) for m in range(1, 16)]
PARAMS = {"lnLR": math.log(20), "support_min": 3, "f_min": 0.10, "miss_alpha": 0.05, "kappa": 0.05}
def pi(S, u):
    """Vorhersageverteilung (leerer Zaehlzustand, normiert). u = ('J',(a,b)) | ('P',v) | ('Q',v). Rueckgabe dict Ausgang->Wkt."""
    if u[0] == "J": p = 1 - ETA if u[1] in S else ETA; return {True: p, False: 1 - p}
    ax = 0 if u[0] == "P" else 1; al = [x for x in S if x[ax] == u[1]]; d = {"BLOCK": (1 - ETA) if not al else ETA / 3}
    for y in (0, 1):
        cell = (u[1], y) if ax == 0 else (y, u[1]); d[y] = ETA / 3 + ((1 - ETA) / len(al) if cell in S else 0.0)
    z = sum(d.values()); return {k: v / z for k, v in d.items()}
def kl(p, q): return sum(v * math.log(v / q[k]) for k, v in p.items() if v > 0)
def avail(manP, manQ):
    U = []
    if manP and manQ: U += [("J", c) for c in CELLS]
    if manP: U += [("P", 0), ("P", 1)]
    if manQ: U += [("Q", 0), ("Q", 1)]
    return U
def counts(obs):
    e = {}; occ = {c: 0 for c in CELLS}
    for o in obs:
        if o[0] == "S": occ[o[1]] += 1
        elif o[0] == "J":
            e[("J", (o[1], o[2]))] = e.get(("J", (o[1], o[2])), 0) + 1; occ[(o[1], o[2])] += bool(o[3])
        else:
            e[(o[0], o[1])] = e.get((o[0], o[1]), 0) + 1
            if o[2] != "BLOCK": occ[(o[1], o[2]) if o[0] == "P" else (o[2], o[1])] += 1
    return e, occ
def certify(obs, manP, manQ, Sstar, params=PARAMS):
    """Rueckgabe: state in {CERTIFIED, UNIDENTIFIABLE, INSUFFICIENT_COVERAGE} + Details.
    UNIDENTIFIABLE: strukturell (nur aus Schnittstelle + HYP, datenunabhaengig): es gibt S' != S*, das mit keinem verfuegbaren Interventionstyp getrennt werden kann (KL < kappa je Beobachtung).
    INSUFFICIENT_COVERAGE: strukturell trennbar, aber durchgefuehrte Abfragen reichen nicht (Lambda < ln20, Zellstuetzung oder Absenznachweis fehlt)."""
    U = avail(manP, manQ)
    struct = True
    for S2 in HYP:
        if S2 == Sstar: continue
        if not U or max(kl(pi(Sstar, u), pi(S2, u)) for u in U) < params["kappa"]: struct = False; break
    if not struct: return {"state": "UNIDENTIFIABLE", "structural": False}
    e, occ = counts(obs); lam = min(sum(e.get(u, 0) * kl(pi(Sstar, u), pi(S2, u)) for u in U) for S2 in HYP if S2 != Sstar)
    sup = all(occ[c] >= params["support_min"] for c in Sstar)
    need = -math.log(params["miss_alpha"]); budget = {}
    for c in CELLS:
        if c in Sstar: continue
        b = e.get(("J", c), 0) * (-math.log(ETA)) + (e.get(("P", c[0]), 0) + e.get(("Q", c[1]), 0)) * (-math.log(1 - params["f_min"])); budget[c] = b
    absn = all(b >= need for b in budget.values())
    ok = lam >= params["lnLR"] and sup and absn
    return {"state": "CERTIFIED" if ok else "INSUFFICIENT_COVERAGE", "structural": True, "lambda": lam, "support_ok": sup, "absence_ok": absn, "absence_budget_min": min(budget.values()) if budget else None}
