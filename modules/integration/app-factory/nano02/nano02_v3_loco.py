#!/usr/bin/env python3
"""nano.02 v3 Zusatz: Leave-One-Construct-Out (LOCO) + Kontrolle 'alle Konstruktionen gesehen'.
Fragt: Sind die Stress-Konstruktionen fuer das gelernte Modell (F: Wort+Bigramm+Zeichen-n-Gramme) ueberhaupt lernbar,
und uebertraegt sich Lernen einer Konstruktion auf eine nicht gesehene? Nur synthetisch, CPU, 1 Thread."""
import json, random, sys, time, resource, hashlib
import numpy as np
import nano02_v3 as v
def run(seed, n_train=2400, n_test=120):
    out = {}
    def trainset(excl):
        rng = random.Random(seed)
        cons = ["plain", "plain", "neg"] + [c for c in v.STRESS_C if c != excl]
        return v.make(rng, n_train, "train", cons, False, v.BASE_FAM, set())
    def evalset(c):
        rng = random.Random(seed + 1000)
        tr_texts = set()
        return v.make(rng, n_test, "test", [c], False, v.TEST_FAM, tr_texts)
    for excl in [None] + v.STRESS_C:
        tr = trainset(excl); I, y = v.tomat(tr, v.feats_char)
        W = v.train_lr(I, y, epochs=15, lr=0.1, seed=seed)
        trt = {r["text"] for r in tr}
        for c in v.STRESS_C:
            if excl is not None and c != excl: continue
            ev = [r for r in evalset(c) if r["text"] not in trt]
            p = v.pred_lr(W, ev, v.feats_char); acc = float(np.mean([a == b for a, b in zip(p, [r["label"] for r in ev])]))
            out[("ALL_SEEN" if excl is None else "HELD_OUT") + ":" + c] = round(acc, 3)
    return out
if __name__ == "__main__":
    t0 = time.process_time(); res = {f"seed{s}": run(s) for s in (1, 2, 3)}
    keys = list(res["seed1"]); mean = {k: round(sum(res[s][k] for s in res) / 3, 3) for k in keys}
    rep = {"script_sha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest(), "arm": "F_logreg_char", "synthetic_only": True, "per_seed": res, "mean_acc": mean,
           "resources": {"cpu_seconds": round(time.process_time() - t0, 1), "peak_rss_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1), "threads": 1}}
    print(json.dumps(rep, indent=1, sort_keys=True))
