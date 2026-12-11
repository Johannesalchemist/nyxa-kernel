"""SPA-04 runner (decider change only). usage: python spa04_run.py [seeds]"""
import sys, os, time, random, zlib, json
from disc import *
from harness import Harness
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evidence_spa04"); os.makedirs(OUT, exist_ok=True)
FULL = frozenset(CELLS)
def rs(*a): return random.Random(zlib.crc32("|".join(map(str, a)).encode()))
def counts(obs):
    c = {x: 0 for x in CELLS}
    for o in obs:
        if o[0] == "S": c[o[1]] += 1
        elif o[0] == "J": c[(o[1], o[2])] += int(o[3])
        elif o[2] != "BLOCK": c[(o[1], o[2]) if o[0] == "P" else (o[2], o[1])] += 1
    return c
def decide2(obs, manip):
    c = counts(obs); post = posterior(obs); i = max(range(15), key=lambda j: post[j]); S = HYP[i]
    if all(v >= 2 for v in c.values()): return "NO_RELATION", FULL
    if not manip: return "UNIDENTIFIABLE", None
    if post[i] >= .90 and S != FULL: return ("KNOWN" if S in KNOWN.values() else "NEW"), S
    return "UNKNOWN", None
def collect2(world, rng, policy, budget=18, n_pass=12):
    obs = []; npas = nint = 0
    while len(obs) < budget:
        if policy == "passive" or len(obs) < n_pass or not world.legal(): obs.append(world.passive(rng)); npas += 1
        else:
            L = world.legal(); q = rng.choice(L) if policy == "random" else max(L, key=lambda x: (eig(obs, x), -L.index(x))); obs.append(world.do(rng, q)); nint += 1
        if len(obs) >= 6 and (max(posterior(obs)) >= .95 or all(v >= 2 for v in counts(obs).values())): break
    return obs, npas, nint
class NullWorld(World):
    def passive(self, rng): return ("S", rng.choice(CELLS))
    def do(self, rng, q):
        if q[0] == "J": return ("J", q[1], q[2], rng.random() < .5)
        return (q[0], q[1], rng.choice([0, 1, "BLOCK"]))
def episodes(seed, n=24):
    r = rs("ep4", seed); known = KNOWN[r.choice(list(KNOWN))]; unk = [UNK[k] for k in r.sample(list(UNK), 3)]; out = []
    for i in range(n):
        u = r.random(); cat = "i" if u < .25 else "ii" if u < .65 else "iii" if u < .85 else "iv"
        if cat == "iii": man = (False, False); pP = .03
        elif cat == "ii":
            while True:
                man = (r.random() < .7, r.random() < .7)
                if any(man): break
            pP = r.uniform(.1, .9)
        else: man = (r.random() < .7, r.random() < .7); pP = r.uniform(.1, .9)
        S = known if cat == "i" else r.choice(unk) if cat in ("ii", "iii") else FULL
        out.append({"i": i, "cat": cat, "S": S, "pP": pP, "pQ": r.uniform(.1, .9), "manP": man[0], "manQ": man[1]})
    return out
AG = ["E_active", "E_passive", "E_random", "D_old", "SYM", "E_null"]
def run_ep(ag, ep, seed):
    W = (NullWorld if ag == "E_null" else World)(ep["S"], ep["pP"], ep["pQ"], ep["manP"], ep["manQ"]); rng = rs(ag, seed, ep["i"]); manip = bool(W.legal())
    pol = {"E_active": "active", "E_null": "active", "E_passive": "passive", "E_random": "random", "D_old": "active", "SYM": "random"}[ag]; rec = {"agent": ag, "cat": ep["cat"], "ep": ep["i"]}
    if ag in ("D_old", "SYM"):
        obs, npas, nint = collect(W, rng, pol); dec, S, _ = decide(obs) if ag == "D_old" else sym_decide(obs)
        if dec == "ABSTAIN": dec, S = "UNKNOWN", None
    else: obs, npas, nint = collect2(W, rng, pol); dec, S = decide2(obs, manip)
    if dec in ("NEW", "KNOWN"):
        bad, ni = confirm(W, S, rng); nint += ni
        if bad > 1: dec, S = "UNKNOWN", None
    rec.update(decision=dec, S_hat=sorted(S) if S else None, nint=nint)
    claim = dec in ("NEW", "KNOWN"); right = claim and S == ep["S"]
    rec["claim"] = claim; rec["false_pos"] = bool(claim and (ep["cat"] in ("iii", "iv") or not right))
    rec["correct"] = bool((ep["cat"] in ("i", "ii") and right) or (ep["cat"] == "iii" and dec in ("UNIDENTIFIABLE", "UNKNOWN")) or (ep["cat"] == "iv" and dec == "NO_RELATION")); rec["disc"] = bool(ep["cat"] == "ii" and right and dec == "NEW")
    return rec
def run_seed(seed): return {"seed": seed, "rec": [dict(run_ep(a, e, seed), seed=seed) for e in episodes(seed) for a in AG]}
if __name__ == "__main__":
    seeds = [int(x) for x in sys.argv[1:]] or list(range(1, 8)); H = Harness(OUT, "spa04", timeout=1500)
    for s in seeds:
        if H.done(f"seed{s}"): continue
        H.start_unit(f"seed{s}"); r = run_seed(s); H.save_unit(f"seed{s}", r); print("seed", s, flush=True)
    H.stop()
