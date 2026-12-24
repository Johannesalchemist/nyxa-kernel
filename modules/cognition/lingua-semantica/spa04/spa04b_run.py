"""SPA-04b: additional world classes W1-W7 for the (unchanged) SPA-04 decider; B variant adds the preregistered fit test. usage: python spa04b_run.py [seeds]"""
import sys, os, json, random, zlib, math
import disc
from disc import *
import spa04_run as S4
from harness import Harness
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evidence_spa04b"); os.makedirs(OUT, exist_ok=True)
rs = S4.rs; FULL = S4.FULL; IMPL = UNK["IMPL"]; EXCL = UNK["EXCL"]
class Weak(World):                      # W2: forbidden cell appears with prob .10
    def _pick(self, rng, cs):
        if rng.random() < .10: cs = CELLS
        return super()._pick(rng, cs)
    def do(self, rng, q):
        if q[0] == "J" and rng.random() < .10: return ("J", q[1], q[2], True ^ (rng.random() < NOISE))
        return super().do(rng, q)
class Spurious(World):                  # W3: hidden Z drives P and Q; interventions break the link
    def passive(self, rng):
        z = int(rng.random() < .5); p = z ^ (rng.random() < .15); q = z ^ (rng.random() < .15); return ("S", (int(p) ^ int(rng.random() < NOISE), int(q) ^ int(rng.random() < NOISE)))
    def do(self, rng, q):
        if q[0] == "J": return ("J", q[1], q[2], True ^ (rng.random() < NOISE))
        out = int(rng.random() < .5)
        if rng.random() < NOISE: out = rng.choice([0, 1, "BLOCK"])
        return (q[0], q[1], out)
class Cond(World):                      # W4: rule holds only when hidden C=1
    def _pick(self, rng, cs):
        return super()._pick(rng, sorted(self.S) if rng.random() < .5 else CELLS)
    def do(self, rng, q):
        if q[0] == "J" and rng.random() < .5: return ("J", q[1], q[2], True ^ (rng.random() < NOISE))
        return super().do(rng, q)
class Switch(World):                    # W7: table changes after 9 queries (outside the 15-table space)
    n = 0
    def _cur(self): return IMPL if self.n < 9 else EXCL
    def passive(self, rng): self.S = self._cur(); self.n += 1; return super().passive(rng)
    def do(self, rng, q): self.S = self._cur(); self.n += 1; return super().do(rng, q)
def half_dev(obs, S):
    h = len(obs) // 2; return abs(loglik(S, obs[:h]) - loglik(S, obs[h:2 * h]))
def decide_fit(obs, manip, fit):
    dec, S = S4.decide2(obs, manip)
    if fit and len(obs) >= 8 and dec in ("NEW", "KNOWN", "NO_RELATION"):
        post = posterior(obs); best = HYP[max(range(15), key=lambda j: post[j])]
        if half_dev(obs, best) > 4.0: return "OUT_OF_SPACE", None
    return dec, S
def run(world, ag_fit, rng):
    obs, npas, nint = S4.collect2(world, rng, "active"); dec, S = decide_fit(obs, bool(world.legal()), ag_fit)
    if dec in ("NEW", "KNOWN"):
        bad, ni = confirm(world, S, rng)
        if bad > 1: dec, S = "UNKNOWN", None
    return dec, S
def mk(cls, r):
    manP, manQ = r.random() < .7, r.random() < .7; pP, pQ = r.uniform(.1, .9), r.uniform(.1, .9)
    if cls == "W1": return World(FULL, pP, pQ, manP, manQ), FULL
    if cls == "W2": return Weak(IMPL, pP, pQ, manP, manQ), IMPL
    if cls == "W3": return Spurious(FULL, .5, .5, True, True), None
    if cls == "W4": return Cond(IMPL, pP, pQ, manP, manQ), None
    if cls == "W6": return World(r.choice(list(UNK.values())), .5, .03, True, False), None
    if cls == "W7": return Switch(IMPL, pP, pQ, True, True), None
CLS = ["W1", "W2", "W3", "W4", "W6", "W7"]
def run_seed(seed):
    rec = []
    for cls in CLS:
        for i in range(24):
            for fit in (False, True):
                r = rs("b", seed, cls, i); W, truth = mk(cls, r); rng = rs("b2", seed, cls, i, fit); dec, S = run(W, fit, rng)
                rec.append({"seed": seed, "cls": cls, "ep": i, "fit": fit, "decision": dec, "S_hat": sorted(S) if S else None, "claim": dec in ("NEW", "KNOWN"), "truth": sorted(truth) if truth else None})
    # W5: higher noise on SPA-04 categories i/ii, plus SPA-04 baseline (noise .04) and fit-test false alarms on the SPA-04 episode set
    for noise, tag in ((.04, "base"), (.10, "W5")):
        disc.NOISE = noise
        for e in S4.episodes(seed):
            if e["cat"] not in ("i", "ii", "iv"): continue
            for fit in (False, True):
                if tag == "W5" and fit: continue
                W = World(e["S"], e["pP"], e["pQ"], e["manP"], e["manQ"]); rng = rs("b5", seed, tag, e["i"], fit); dec, S = run(W, fit, rng); ok = (e["cat"] in ("i", "ii") and dec in ("NEW", "KNOWN") and S == e["S"]) or (e["cat"] == "iv" and dec == "NO_RELATION")
                rec.append({"seed": seed, "cls": tag, "cat": e["cat"], "ep": e["i"], "fit": fit, "decision": dec, "correct": bool(ok)})
    disc.NOISE = .04; return {"seed": seed, "rec": rec}
if __name__ == "__main__":
    seeds = [int(x) for x in sys.argv[1:]] or list(range(1, 8)); H = Harness(OUT, "spa04b", timeout=1500)
    for s in seeds:
        if H.done(f"seed{s}"): continue
        H.start_unit(f"seed{s}"); H.save_unit(f"seed{s}", run_seed(s)); print("seed", s, flush=True)
    H.stop()
