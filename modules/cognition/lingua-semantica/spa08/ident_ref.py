"""Referenz fuer ident.py -- NUR aus PREREG-SPA08 (+A1) geschrieben, numpy-vektorisiert, ohne Import aus ident.py/spa08_run.py."""
import numpy as np
C = [(1, 1), (1, 0), (0, 1), (0, 0)]
def tables():
    return [np.array([(m >> i) & 1 for i in range(4)], bool) for m in range(1, 16)]
def pi_ref(S, kind, arg, eta=.1):
    if kind == "J":
        p = 1 - eta if S[C.index(arg)] else eta; return np.array([p, 1 - p])
    ax = 0 if kind == "P" else 1; idx = [k for k, c in enumerate(C) if S[k] and c[ax] == arg]
    pb = (1 - eta) if not idx else eta / 3; out = []
    for y in (0, 1):
        cell = (arg, y) if ax == 0 else (y, arg); k = C.index(cell); out.append(eta / 3 + (((1 - eta) / len(idx)) if S[k] else 0))
    v = np.array(out + [pb]); return v / v.sum()
def kl_ref(p, q): m = p > 0; return float(np.sum(p[m] * np.log(p[m] / q[m])))
def certify_ref(obs, manP, manQ, Sstar_idx, lnLR=np.log(20), supp=3, fmin=.1, alpha=.05, kappa=.05, eta=.1):
    Ts = tables(); S0 = Ts[Sstar_idx]; U = []
    if manP and manQ: U += [("J", c) for c in C]
    if manP: U += [("P", 0), ("P", 1)]
    if manQ: U += [("Q", 0), ("Q", 1)]
    for k, S2 in enumerate(Ts):
        if k == Sstar_idx: continue
        if not U or max(kl_ref(pi_ref(S0, a, b), pi_ref(S2, a, b)) for a, b in U) < kappa: return "UNIDENTIFIABLE", None
    cnt = {u: 0 for u in U}; occ = np.zeros(4, int)
    for o in obs:
        if o[0] == "S": occ[C.index(o[1])] += 1
        elif o[0] == "J":
            if ("J", (o[1], o[2])) in cnt: cnt[("J", (o[1], o[2]))] += 1
            occ[C.index((o[1], o[2]))] += int(bool(o[3]))
        else:
            if (o[0], o[1]) in cnt: cnt[(o[0], o[1])] += 1
            if o[2] != "BLOCK": occ[C.index((o[1], o[2]) if o[0] == "P" else (o[2], o[1]))] += 1
    lam = min(sum(cnt[u] * kl_ref(pi_ref(S0, *u), pi_ref(S2, *u)) for u in U) for k, S2 in enumerate(Ts) if k != Sstar_idx)
    sup = all(occ[k] >= supp for k in range(4) if S0[k])
    need = -np.log(alpha); absn = True
    for k, c in enumerate(C):
        if S0[k]: continue
        b = cnt.get(("J", c), 0) * (-np.log(eta)) + (cnt.get(("P", c[0]), 0) + cnt.get(("Q", c[1]), 0)) * (-np.log(1 - fmin)); absn &= b >= need
    return ("CERTIFIED" if (lam >= lnLR and sup and absn) else "INSUFFICIENT_COVERAGE"), float(lam)
