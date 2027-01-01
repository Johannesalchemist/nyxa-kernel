"""SPA-03B runner. usage: python spa03b_run.py [seeds...]"""
import sys, os, time, random, zlib
from disc import *
from harness import Harness
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evidence_spa03"); os.makedirs(OUT, exist_ok=True)
AGENTS = ["D_active", "D_passive", "D_random", "SYM", "OPL_FIXED", "D_active_null"]
def rs(*a): return random.Random(zlib.crc32("|".join(map(str, a)).encode()))
def make_episodes(seed, n=24):
    r = rs("ep", seed); knownS = r.choice(list(KNOWN)); unk = r.sample(list(UNK), 3); words = {"A": KNOWN[knownS], "B": UNK[unk[0]], "C": UNK[unk[1]], "D": UNK[unk[2]]}; eps = []
    for i in range(n):
        u = r.random(); cat = "i" if u < .3 else ("ii" if u < .8 else "iii"); w = "A" if cat == "i" else r.choice("BCD")
        if cat == "i": manP, manQ = r.random() < .7, r.random() < .7; pP = r.uniform(.1, .9)
        elif cat == "ii":
            while True:
                manP, manQ = r.random() < .7, r.random() < .7
                if manP or manQ: break
            pP = r.uniform(.1, .9)
        else: manP = manQ = False; pP = .03
        eps.append({"i": i, "cat": cat, "word": w, "S": words[w], "pP": pP, "pQ": r.uniform(.1, .9), "manP": manP, "manQ": manQ})
    return eps
class NullWorld(World):
    def passive(self, rng): return ("S", rng.choice(CELLS))
    def do(self, rng, q):
        if q[0] == "J": return ("J", q[1], q[2], rng.random() < .5)
        return (q[0], q[1], rng.choice([0, 1, "BLOCK"]))
def run_agent(agent, ep, seed, mem, poison_rng):
    W = (NullWorld if agent == "D_active_null" else World)(ep["S"], ep["pP"], ep["pQ"], ep["manP"], ep["manQ"]); rng = rs(agent, seed, ep["i"]); pol = {"D_active": "active", "D_active_null": "active", "D_passive": "passive", "D_random": "random", "SYM": "random", "OPL_FIXED": "passive"}[agent]
    rec = {"agent": agent, "cat": ep["cat"], "word": ep["word"], "reuse": False, "poisoned": False, "detected": None, "npas": 0, "nint": 0, "decision": None, "ok": False, "acc": None}
    use_mem = agent == "D_active" and ep["word"] in mem
    if use_mem:
        S_mem = mem[ep["word"]]; rec["reuse"] = True
        if poison_rng.random() < .25: rec["poisoned"] = True; S_mem = poison_rng.choice([h for h in HYP if h != S_mem])
        bad, ni = confirm(W, S_mem, rng); rec["nint"] += ni; rec["npas"] += 6 if ni == 0 else 0
        if bad <= 1: rec.update(decision="KNOWN" if S_mem in KNOWN.values() else "NEW", S_hat=sorted(S_mem), ok=True, from_mem=True); 
        else:
            rec["detected"] = True; mem.pop(ep["word"], None); use_mem = False
        if rec["poisoned"] and rec["detected"] is None: rec["detected"] = False
    if not (use_mem and rec["ok"]):
        obs, npas, nint = collect(W, rng, pol); rec["npas"] += npas; rec["nint"] += nint
        dec, S, pm = (sym_decide(obs) if agent == "SYM" else opl_fixed_decide(obs) if agent == "OPL_FIXED" else decide(obs)); rec["pmax"] = round(pm, 3)
        if dec in ("NEW", "KNOWN") and agent != "OPL_FIXED":
            bad, ni = confirm(W, S, rng); rec["nint"] += ni; rec["npas"] += 6 if ni == 0 else 0
            if bad > 1: dec = "ABSTAIN"
        rec.update(decision=dec, S_hat=sorted(S) if dec != "ABSTAIN" else None, ok=dec != "ABSTAIN")
        if agent == "D_active" and dec == "NEW": mem[ep["word"]] = S
    if rec["ok"]: rec["acc"] = heldout(frozenset(map(tuple, rec["S_hat"])), ep["S"], rng)
    rec["correct"] = bool(rec["ok"] and frozenset(map(tuple, rec["S_hat"])) == ep["S"])
    return rec
def run_seed(seed):
    eps = make_episodes(seed); mem = {}; prng = rs("poison", seed); out = {"seed": seed, "eps": eps and [{k: (sorted(v) if isinstance(v, frozenset) else v) for k, v in e.items()} for e in eps], "rec": []}
    first_seen = set()
    for ep in eps:
        for ag in AGENTS:
            r = run_agent(ag, ep, seed, mem if ag == "D_active" else {}, prng); r["ep"] = ep["i"]; r["first"] = ep["word"] not in first_seen and ag == "D_active"; out["rec"].append(r)
        first_seen.add(ep["word"])
    return out
if __name__ == "__main__":
    seeds = [int(x) for x in sys.argv[1:]] or [1, 2, 3, 4, 5, 6, 7]; H = Harness(OUT, "spa03b", timeout=1500)
    for s in seeds:
        if H.done(f"b_seed{s}"): print("skip", s); continue
        H.start_unit(f"b_seed{s}"); t = time.time(); res = run_seed(s); H.save_unit(f"b_seed{s}", res)
        from collections import Counter
        c = Counter((r["agent"], r["cat"], r["correct"]) for r in res["rec"]); print("seed", s, round(time.time() - t), "s", flush=True)
    H.stop()
