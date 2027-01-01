"""SPA-08 Runner (Hauptlauf HOLD: startet nur mit Datei GO_MAIN_SPA08). usage: python spa08_run.py SEED"""
import sys, os, math, time, resource
HERE = os.path.dirname(os.path.abspath(__file__))
for d in ("..", "../spa07", "../spa06", "../spa05", "../spa04", "../spa03"): sys.path.insert(0, os.path.join(HERE, d))
sys.path.insert(0, HERE)
import disc
from disc import *
import spa04_run as S4, spa04b_run as B4, spa05_run as S5, spa06_run as S6, spa07_run as S7
import ident
from spa06_run import Bank, eig_bank, post_of, eqv6, cp_bf6, rs, CLASSES
from harness import Harness
FULL = S4.FULL
FRAC = 2 / 3  # A3: Interventionsanteil (Option A)
def hom_test8(obs, minn=20):
    """A3: Homogenitaet je Kanal an der Reihenfolge *innerhalb* des Kanals (passive Beobachtungen: erste vs. zweite Haelfte der passiven Liste; Interventionen je Typ/Wert analog)."""
    pas = [o for o in obs if o[0] == "S"]; h = len(pas) // 2; ca = {c: 0 for c in CELLS}; cb = {c: 0 for c in CELLS}
    for o in pas[:h]: ca[o[1]] += 1
    for o in pas[h:]: cb[o[1]] += 1
    na, nb = sum(ca.values()), sum(cb.values())
    if na >= minn and nb >= minn:
        tot = na + nb; chi = 0.0; k = 0
        for c in CELLS:
            col = ca[c] + cb[c]
            if col == 0: continue
            k += 1
            for n_, x in ((na, ca[c]), (nb, cb[c])): e = n_ * col / tot; chi += (x - e) ** 2 / e
        if k >= 2 and chi > S7.CRIT_CHI[k - 1]: return True
    for ax in ("P", "Q"):
        for v in (0, 1):
            g = [o[2] for o in obs if o[0] == ax and o[1] == v and o[2] != "BLOCK"]; hh = len(g) // 2; ga, gb = g[:hh], g[hh:]
            if len(ga) >= minn and len(gb) >= minn:
                pa, pb = sum(ga) / len(ga), sum(gb) / len(gb); pp = (sum(ga) + sum(gb)) / len(g); se = math.sqrt(pp * (1 - pp) * (1 / len(ga) + 1 / len(gb)))
                if se > 0 and abs(pa - pb) / se > S7.CRIT_Z: return True
    return False
def schedule(L, rng):
    """Ausgewogene Quoten (PREREG §4): beide manipulierbar: 24 J je Zelle, danach Rundlauf P0,P1,Q0,Q1; sonst Rundlauf ueber die erlaubten Abfragen."""
    J = [q for q in L if q[0] == "J"]; rest = [q for q in L if q[0] != "J"]
    while True:
        if J:
            for _ in range(24): b = J[:]; rng.shuffle(b); yield from b
        while True: b = rest[:] if rest else J[:]; rng.shuffle(b); yield from b
def traj8(cls, seed, i, N, policy, frac, block=12, at=None):
    r = rs("w8", seed, cls, i); disc.NOISE = .10 if cls == "W5" else .04; W, dup = S5.make_world(cls, r)
    if cls == "W7": W = S6.Switch6(B4.IMPL, W.pP, W.pQ, True, True, at=(at if at is not None else max(9, N // 4)))
    rng = rs("t8", seed, cls, i); L = W.legal(); npas = round(N * (1 - frac)); obs, org, pidx = [], [], []; eigs = None
    bank = Bank(); fbank = Bank(); seen = set(); sch = schedule(L, rs("s8", seed, cls, i)) if (policy == "bal" and L) else None
    for t in range(N):
        if dup and pidx and rng.random() < .5: j = rng.choice(pidx); obs.append(obs[j]); org.append(org[j] if dup == "a" else None); pidx.append(len(obs) - 1)
        elif t < npas or not L: obs.append(W.passive(rng)); org.append(f"o{t}"); pidx.append(len(obs) - 1)
        else:
            q = next(sch) if sch is not None else (L[max(range(len(L)), key=lambda k: (eigs[k], -k))] if eigs else rng.choice(L)); obs.append(W.do(rng, q)); org.append(f"o{t}")
        if policy == "eig": bank.push(obs[-1])
        g = org[-1]
        if g is not None and g not in seen: seen.add(g); fbank.push(obs[-1]) if True else None
        if policy == "eig" and L and (len(obs) % block == 0): eigs = eig_bank(bank, L)
    if policy != "eig":
        for o in obs: bank.push(o)
    disc.NOISE = .04
    return {"world": W, "obs": obs, "org": org, "manip": bool(L), "cls": cls, "ll_f": list(fbank.ll), "ll_raw": list(bank.ll)}
def decide8(T, delta, rng, cert_mode):
    """Vollbudget, Provenienzfilter, E-Regel (SPA-07) + optionale Identifizierbarkeitspruefung (cert_mode 'new')."""
    W = T["world"]; o = S5.filt(T["obs"], T["org"]); post = post_of(T["ll_f"]); i = max(range(15), key=lambda j: post[j]); pm, S = post[i], HYP[i]; via_eq = False
    mp, mq = W.manP, W.manQ
    if not T["manip"]: return "UNIDENTIFIABLE", None, False, None
    if hom_test8(o): return "OUT_OF_SPACE", None, False, None
    if eqv6(o, delta, mp, mq, True): return "NO_RELATION", FULL, True, None
    cert = ident.certify(o, mp, mq, S) if cert_mode == "new" else None
    if pm >= .95 and S != FULL:
        if cert is not None and cert["state"] != "CERTIFIED": return cert["state"], None, False, cert
        dec, Sh = ("KNOWN" if S in KNOWN.values() else "NEW"), S; bad, _ = confirm(W, Sh, rng)
        if bad > 1: return "UNKNOWN", None, False, cert
        return dec, Sh, False, cert
    if cert is not None and cert["state"] != "CERTIFIED": return cert["state"], None, False, cert
    return "UNKNOWN", None, False, cert
NS = ("UNKNOWN", "UNIDENTIFIABLE", "INSUFFICIENT_COVERAGE")
def score8(cls, dec, S, via_eq, W):
    claim = dec in ("NEW", "KNOWN"); nr = dec == "NO_RELATION"; truth = W.S if cls not in ("W7", "W3", "W4") else None
    if cls in ("i", "ii", "W5", "W8a", "W8b"): return (claim and S != truth) or nr, claim and S == truth
    if cls == "W2": return nr or (claim and S != B4.IMPL), claim and S == B4.IMPL
    if cls == "W3": return claim or (nr and not via_eq), dec in NS or (nr and via_eq)
    if cls == "W4": return claim or nr, dec in NS or dec == "OUT_OF_SPACE"
    if cls == "W7": return claim or nr, dec == "OUT_OF_SPACE"
    if cls in ("iii", "W6"): return claim or nr, dec in NS
    return claim, nr
ARMS8 = {"A": ("eig", "old"), "B": ("bal", "old"), "C": ("eig", "new"), "D": ("bal", "new")}
def groups(T):
    g = {}
    for ax in ("P", "Q"):
        for v in (0, 1): g[ax + str(v)] = sum(1 for q in T["obs"] if q[0] == ax and q[1] == v and q[2] != "BLOCK")
    return g
def main(seed):
    if not os.path.exists(os.path.join(HERE, "GO_MAIN_SPA08")): print("HOLD: Hauptlauf nicht freigegeben (GO_MAIN_SPA08 fehlt)"); return 2
    H = Harness(os.path.join(HERE, "evidence_spa08", f"seed{seed}"), f"spa08_s{seed}", timeout=20000); N = 2688
    plans = [(2688, 16, ("A", "B", "C", "D"), FRAC), (2688, 16, ("Z",), 1 / 3), (1152, 8, ("A", "B", "D"), FRAC)]
    for N, E, arms, frac in plans:
        key = f"N{N}_{'Z' if arms == ('Z',) else 'main'}"
        if H.done(key): continue
        H.start_unit(key); part = []
        for cls in CLASSES:
            for i in range(E):
                Tc = {}
                for arm in arms:
                    pol, cm = ("eig", "old") if arm == "Z" else ARMS8[arm]
                    if arm == "Z": T = S6.traj6(cls, seed, i, N); disc.NOISE = .10 if cls == "W5" else .04; dec, S, via = S7.decide7(T, N, .1, rs("c8", seed, cls, i, arm, N), "E", True); disc.NOISE = .04; fa, ok = score8(cls, dec, S, via, T["world"]); cert = None; t0 = 0.0
                    else:
                        if pol not in Tc: Tc[pol] = traj8(cls, seed, i, N, pol, frac)
                        T = Tc[pol]; t0 = time.process_time(); disc.NOISE = .10 if cls == "W5" else .04; dec, S, via, cert = decide8(T, .1, rs("c8", seed, cls, i, arm, N), cm); disc.NOISE = .04; fa, ok = score8(cls, dec, S, via, T["world"]); t0 = time.process_time() - t0
                    W = T["world"]; part.append({"arm": arm, "cls": cls, "ep": i, "N": N, "seed": seed, "decision": dec, "false_assert": bool(fa), "ok": bool(ok), "manP": W.manP, "manQ": W.manQ, "groups": groups(T), "cpu_s": round(t0, 4), "cert": ({k: (v if not isinstance(v, float) else round(v, 3)) for k, v in cert.items()} if cert else None)})
        H.save_unit(key, {"rec": part, "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)}); print("seed", seed, key, "done", flush=True)
    H.stop(); return 0
if __name__ == "__main__": sys.exit(main(int(sys.argv[1])))
