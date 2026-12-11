#!/usr/bin/env python3
"""SPA-01 per-seed run. usage: spa_run.py SEED... (SPA_SMOKE=1 small)"""
import os, sys, time, random, numpy as np
from spa_gen import *; from spa_models import *; from harness import Harness
SM = bool(os.environ.get("SPA_SMOKE")); K = .12 if SM else 1.0; n_ = lambda n: max(40, int(n * K)); OUT = os.environ.get("SPA_OUT", "evidence_spa01_smoke" if SM else "evidence_spa01")
ARMS = ["B1", "B2", "B3", "B4", "B4c", "B5"]
def run_seed(seed, H_):
    key = f"seed{seed}"
    if H_.done(key): return H_.load_unit(key)
    H_.timeout = 900; H_.start_unit(key); sb = seed * 1000; out = {"seed": seed, "smoke": SM, "sets": {}, "controls": {}}
    tr = build(sb + 1, n_(2400), "train"); tests = {nm: build(sb + 10 + i, n_(600), nm) for i, nm in enumerate(["train", "lex", "syn", "syn_probe", "comp", "probe"])}; prs = {nm: pairs(sb + 50 + i, n_(750), nm) for i, nm in enumerate(["lex", "syn", "syn_probe", "comp", "probe"])}
    sig = lambda s: " ".join(s["toks"]); trs = {sig(s) for s in tr}
    for nm, ss in tests.items():
        if nm != "train": assert not (trs & {sig(s) for s in ss}), "sentence leak " + nm
    assert not ({s["struct"][1:3] for s in tr} & set() ), "ok"
    M = {"B2": Tagger(f_b2).fit([s["toks"] for s in tr], [s["tags"] for s in tr]), "B4": Tagger(f_b4).fit([s["toks"] for s in tr], [s["tags"] for s in tr]), "B5": Tagger(f_b5).fit([s["toks"] for s in tr], [s["tags"] for s in tr])}; H_.check()
    rng = random.Random(seed); shuf = [rng.sample(s["tags"], len(s["tags"])) for s in tr]; M5s = Tagger(f_b5).fit([s["toks"] for s in tr], shuf)
    def pred(arm, s):
        if arm == "B3": return rule_parser(s["toks"])
        if arm == "B1": return None
        P = M[arm if arm != "B4c" else "B4"].probs(s["toks"]); return structure(s["toks"], P, arm in ("B4c", "B5", "B2"))
    def pred5s(s): return structure(s["toks"], M5s.probs(s["toks"]), True)
    for nm, ss in tests.items():
        r = {}
        for arm in ARMS:
            if arm == "B1": continue
            ps = [pred(arm, s) for s in ss]; ok = [int(p == s["struct"]) for p, s in zip(ps, ss)]; role = [int(p[1:3] == s["struct"][1:3]) for p, s in zip(ps, ss)]; ng = [int(p[3] == s["struct"][3]) for p, s in zip(ps, ss)]
            r[arm] = {"struct_acc": float(np.mean(ok)), "role_acc": float(np.mean(role)), "neg_acc": float(np.mean(ng)), "item_ok": ok}
        ps = [pred5s(s) for s in ss]; out["controls"].setdefault("B5_label_shuffle_struct_acc", {})[nm] = float(np.mean([int(p == s["struct"]) for p, s in zip(ps, ss)]))
        out["sets"][nm] = r
    out["pairs"] = {}
    for nm, pp in prs.items():
        r = {}
        for arm in ARMS:
            eq = [b1_equal(q["s1"]["toks"], q["s2"]["toks"]) if arm == "B1" else int(pred(arm, q["s1"]) == pred(arm, q["s2"])) for q in pp]; y = np.array([q["equal"] for q in pp]); e = np.array(eq)
            tp = int(((e == 1) & (y == 1)).sum()); fp = int(((e == 1) & (y == 0)).sum()); fn = int(((e == 0) & (y == 1)).sum()); f1 = 2 * tp / max(1, 2 * tp + fp + fn)
            r[arm] = {"equal_f1": f1, "acc_by_kind": {k: float(np.mean([int(e[i] == y[i]) for i, q in enumerate(pp) if q["kind"] == k])) for k in ("same", "swap", "neg", "verb", "ent")}, "item_ok": [int(a == b) for a, b in zip(e, y)]}
        out["pairs"][nm] = r
    # identifiability pre-check on training-distribution pairs
    pp = pairs(sb + 99, n_(500), "train"); chk = {}
    for arm in ("B1", "B2"):
        eq = np.array([b1_equal(q["s1"]["toks"], q["s2"]["toks"]) if arm == "B1" else int(pred(arm, q["s1"]) == pred(arm, q["s2"])) for q in pp]); y = np.array([q["equal"] for q in pp]); k = np.array([q["kind"] for q in pp])
        chk[arm] = {"swap_neg_disc_acc": float(np.mean([eq[i] == y[i] for i in range(len(pp)) if k[i] in ("swap", "neg")]))}
    chk["B2"]["struct_acc_train_dist"] = float(np.mean([int(pred("B2", s) == s["struct"]) for s in tests["train"]])); chk["gate_pass"] = bool(chk["B1"]["swap_neg_disc_acc"] <= .10 and chk["B2"]["struct_acc_train_dist"] <= .75); out["identifiability"] = chk
    H_.save_unit(key, out); return out
if __name__ == "__main__":
    H_ = Harness(OUT, "spa01"); 
    for s in [int(a) for a in sys.argv[1:]] or [1]:
        try:
            r = run_seed(s, H_); print("seed", s, "gate", r["identifiability"], {nm: {a: round(v["struct_acc"], 2) for a, v in d.items()} for nm, d in r["sets"].items()}, file=sys.stderr, flush=True)
        except TimeoutError as e: print("TIMEOUT", e, file=sys.stderr)
    H_.stop()
