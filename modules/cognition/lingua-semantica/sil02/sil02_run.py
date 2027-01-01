#!/usr/bin/env python3
"""SIL-02 per-seed experiment (02A relation/dedup, 02B strategy memory, 02D continual). usage: sil02_run.py SEED [SEED...]  (SIL_SMOKE=1 for a tiny run)"""
import os, sys, time, random, re
import numpy as np
from rel_gen import *
from rel_methods import ALL, LR
from strategy_sel import run_stream, shift_vocab, item_ctx
from harness import Harness
SM = bool(os.environ.get("SIL_SMOKE")); K = 0.06 if SM else 1.0
N = lambda n: max(30, int(n * K)); OUT = os.environ.get("SIL_OUT", "evidence_sil02_smoke" if SM else "evidence_sil02")
y_of = lambda ps: np.array([CLASSES.index(p["cls"]) for p in ps])
def macro_f1(y, p):
    f = []
    for c in range(5):
        tp = ((p == c) & (y == c)).sum(); fp = ((p == c) & (y != c)).sum(); fn = ((p != c) & (y == c)).sum(); f.append(2 * tp / max(1, 2 * tp + fp + fn))
    return float(np.mean(f))
def harm(y, p): return (p <= 1) & ((y == 2) | (y == 3))      # predicted identical/paraphrase although supplement/contradiction
def metrics(ps, pred):
    y = y_of(ps); p = np.array(pred); crit = (y == 2) | (y == 3); m = {"acc": float((y == p).mean()), "macro_f1": macro_f1(y, p), "harmful_merge": float(harm(y, p).mean()), "harmful_merge_given_critical": float(harm(y, p)[crit].mean())}
    m["subtype_acc"] = {s: round(float((y[ix] == p[ix]).mean()), 3) for s in sorted({q["sub"] for q in ps}) for ix in [np.array([q["sub"] == s for q in ps])]}; return m
def shortcut_ctrl(tr, tests):          # surface statistics only (lengths, digit/upper counts) -> must stay near chance
    f = lambda p: [len(p["a"]), len(p["b"]), abs(len(p["a"]) - len(p["b"])), sum(c.isdigit() for c in p["a"]), sum(c.isdigit() for c in p["b"]), sum(c.isupper() for c in p["a"])]
    m = LR(ep=200).fit(np.array([f(p) for p in tr], float), y_of(tr)); return {k: round(float((m.proba(np.array([f(p) for p in ps], float)).argmax(1) == y_of(ps)).mean()), 3) for k, ps in tests.items()}
def doc_dedup(M, seed, fam, doms, nd):
    rng = random.Random(seed); R = {"clusters": 0, "lost": 0, "dups": 0, "removed": 0, "ir": 0, "id": 0}; sh = SHAPES[fam]
    for _ in range(nd):
        lang = rng.choice(["en", "de"]); f1, f2, f3 = (fact(rng, lang, doms, fam, "final") for _ in range(3)); sents = []
        a1 = render(f1, sh[0]); sents += [(a1, "f1")] * rng.choice([1, 2, 3]); sents.append((render(f1, sh[1] if len(sh) > 1 else "fronted"), "f1"))
        g = dict(f1); g["N"] = rnum(rng); sents.append((render(g, sh[0]), "f1n"))
        sents += [(render(f2, sh[0]), "f2")] * rng.choice([1, 2]); h = dict(f2); h["Y"] = f2["Y"] + rng.choice([-2, -1, 1, 2, 3]); sents.append((render(h, sh[0]), "f2t"))
        sents.append((render(f3, sh[0]), "f3")); d = distr(rng, lang, fam, doms, "final"); sents += [(d, "d")] * 4; rng.shuffle(sents); kept = []
        for s, c in sents:
            if kept and any(q <= 1 for q in M.predict([{"a": s, "b": k} for k, _ in kept])): continue
            kept.append((s, c))
        cl = {c for _, c in sents}; kc = {c for _, c in kept}; cnt = {c: sum(x == c for _, x in sents) for c in cl}; kcnt = {c: sum(x == c for _, x in kept) for c in cl}
        R["clusters"] += len(cl); R["lost"] += len(cl - kc); R["dups"] += sum(v - 1 for v in cnt.values()); R["removed"] += sum(cnt[c] - kcnt[c] for c in kc)
        R["ir"] += int(cnt["d"] > max(cnt["f1"], cnt["f1n"])); R["id"] += int(kcnt["d"] > max(kcnt["f1"], kcnt["f1n"]))
    return {"cluster_loss_rate": round(R["lost"] / R["clusters"], 4), "dup_removal_rate": round(R["removed"] / max(1, R["dups"]), 4), "repetition_inflation_raw": round(R["ir"] / nd, 3), "repetition_inflation_after_dedup": round(R["id"] / nd, 3)}
def run_seed(seed, H):
    key = f"seed{seed}"
    if H.done(key): return H.load_unit(key)
    H.timeout = 900 if SM else 2400; H.start_unit(key); out = {"seed": seed, "smoke": SM}; sb = seed * 1000
    tr = build(sb + 1, N(1600), "train", LEARN_DOMS, "learn", syn=.5) + build(sb + 2, N(800), "val", LEARN_DOMS, "learn", syn=.5)
    Ms = [C().fit(tr, seed) for C in ALL]; names = [m.name for m in Ms]; vocab = shift_vocab(tr)
    tests = {}
    for fam in ("hold", "probe"):
        tests[f"{fam}|unseen_dom"] = build(sb + 10 + FI[fam], N(600), fam, FINAL_DOMS, "final"); tests[f"{fam}|seen_dom"] = build(sb + 20 + FI[fam], N(600), fam, LEARN_DOMS, "final", syn=.5)
    ent = lambda ps: set(re.findall(r"[A-Z][a-z]+ (?:Ltd|AG|Corp|GmbH)", " ".join(p["a"] + " " + p["b"] for p in ps)))
    trp = {(p["a"], p["b"]) for p in tr}; allt = [q for ps in tests.values() for q in ps]
    assert not (trp & {(p["a"], p["b"]) for p in allt}), "pair leak"; assert not (ent(tr) & ent(allt)), "entity leak"
    out["A"] = {"methods": {}, "controls": {}}; PRED = {}
    for M in Ms:
        PRED[M.name] = {nm: M.predict(ps) for nm, ps in tests.items()}; mm = {nm: metrics(ps, PRED[M.name][nm]) for nm, ps in tests.items()}
        mm["pooled"] = metrics(allt, sum([PRED[M.name][nm] for nm in tests], [])); out["A"]["methods"][M.name] = mm; H.check()
    out["A"]["controls"]["shortcut_surface_only_acc"] = shortcut_ctrl(tr, tests)
    shuf = [dict(p, cls=random.Random(seed * 7 + i).choice(CLASSES)) for i, p in enumerate(tr)]; s3 = ALL[2]().fit(shuf, seed)
    out["A"]["controls"]["label_shuffle_S3_acc"] = {nm: round(float((np.array(s3.predict(ps)) == y_of(ps)).mean()), 3) for nm, ps in tests.items()}
    out["A"]["doc_dedup"] = {M.name: {f"{fam}|{dn}": doc_dedup(M, sb + 30, fam, doms, N(100)) for fam in ("hold", "probe") for dn, doms in (("unseen_dom", FINAL_DOMS), ("seen_dom", LEARN_DOMS))} for M in Ms}; H.check()
    H.stage = key + ":stream"
    def mk(spec, n, sd):
        items = []
        for fam, doms, syn in spec: items += build(sd + len(items), n // len(spec), fam, doms, "learn", syn=syn)
        random.Random(sd).shuffle(items); return items
    LD, FD = LEARN_DOMS, FINAL_DOMS; nP = N(900)
    phases = {"P0": mk([("train", LD, .5), ("val", LD, .5)], nP, sb + 100), "P1": mk([("dev", LD, .5)], nP, sb + 200), "P2": mk([("dev", LD, .5), ("dev", FD, 0.0)], nP, sb + 300), "P3": mk([("train", LD, .5), ("val", LD, .5)], nP, sb + 400)}
    old_test = mk([("train", LD, .5), ("val", LD, .5)], N(600), sb + 500)
    final = list(allt); random.Random(seed).shuffle(final)
    def table(ps):
        P = {M.name: np.array(M.predict(ps)) for M in Ms}; y = y_of(ps)
        return {"R": np.array([(P[n] == y) for n in names]).T, "Hm": np.array([harm(y, P[n]) for n in names]).T, "ctx": np.array([item_ctx(p, vocab) for p in ps]), "y": y}
    TB = {k: table(v) for k, v in phases.items()}; TB["old_test"] = table(old_test); TB["final"] = table(final); H.check()
    cost = {}
    for M in Ms: t0 = time.perf_counter(); M.predict(final[:200]); cost[M.name] = (time.perf_counter() - t0) / min(200, len(final)) * 1e6
    out["cost_us_per_item"] = {k: round(v, 1) for k, v in cost.items()}
    LS = np.vstack([TB["P1"]["R"], TB["P2"]["R"]]); gap = float(LS.max(1).mean() - LS.mean(0).max())
    out["gate"] = {"fixed": dict(zip(names, LS.mean(0).round(3).tolist())), "oracle": round(float(LS.max(1).mean()), 3), "gap": round(gap, 3), "pass": bool(gap >= .05)}
    out["fixed_final"] = dict(zip(names, TB["final"]["R"].mean(0).round(4).tolist())); out["oracle_final"] = round(float(TB["final"]["R"].max(1).mean()), 4)
    best_fixed = int(np.argmax(np.vstack([TB[p]["R"] for p in ("P0", "P1", "P2")]).mean(0))); out["best_fixed_on_learning"] = names[best_fixed]
    res = run_stream(TB, ["P0", "P1", "P2", "P3"], best_fixed, seed, H, cost=[cost[n] for n in names], eps=.10)
    out["B"] = res["summary"]; out["item_correct_final"] = res["items"]; out["final_domain_tag"] = [("unseen" if any(d in q["a"] or d in q["b"] for d in ()) else "") for q in final][:0]
    out["final_meta"] = [{"fam": q["fam"], "sub": q["sub"], "cls": q["cls"], "lang": q["lang"]} for q in final]
    H.save_unit(key, out); return out
if __name__ == "__main__":
    H = Harness(OUT, "sil02"); seeds = [int(a) for a in sys.argv[1:]] or [1]
    for s in seeds:
        try: r = run_seed(s, H); print("seed", s, "gate", r["gate"], file=sys.stderr, flush=True)
        except TimeoutError as e: print("TIMEOUT", e, file=sys.stderr)
    H.stop()
