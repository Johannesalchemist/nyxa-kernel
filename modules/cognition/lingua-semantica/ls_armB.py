"""Arm B: equal-budget flat learner WITHOUT LS structure (bag of uni+bigrams -> 3-class sentiment view of the gold AST),
same training rows/epochs/seeds as arm C. Compares on sentiment_view + contrast-pair accuracy. Gold = ls_neural gold v2."""
import json, random, time, resource, hashlib
import ls_neural as N, ls_parser as P
CL = ["pos", "neg", "neu"]
def view(row):
    d, _ = N.assemble(row["toks"], row["roles"]); return P.sentiment_view(d)
def bf(toks):
    t = [x.lower() for x in toks]; return ["b"] + ["u:" + w for w in t] + ["g:" + a + "_" + b for a, b in zip(t, t[1:])]
def trainB(rows, epochs, seed):
    rng = random.Random(seed); W = {}; T = {}; step = 1; it = [(bf(r["toks"]), view(r)) for r in rows]
    for _ in range(epochs):
        rng.shuffle(it)
        for fs, y in it:
            sc = {c: sum(W.get(f, {}).get(c, 0.0) for f in fs) for c in CL}; p = max(CL, key=lambda c: (sc[c], c))
            if p != y:
                for f in fs:
                    d = W.setdefault(f, {}); t = T.setdefault(f, {})
                    for c, s in ((y, 1.0), (p, -1.0)): d[c] = d.get(c, 0.0) + s; t[c] = t.get(c, 0.0) + step * s
            step += 1
    return {f: {c: W[f].get(c, 0.0) - T[f].get(c, 0.0) / step for c in CL} for f in W}
def predB(M, toks):
    fs = bf(toks); sc = {c: sum(M.get(f, {}).get(c, 0.0) for f in fs) for c in CL}; return max(CL, key=lambda c: (sc[c], c))
def predC(M, toks):
    d, _ = N.assemble(toks, N.tag(M, toks)); return P.sentiment_view(d) if d else None
def contrast(rows, pred):
    ok = n = 0
    for r in rows:
        keep = [i for i, x in enumerate(r["roles"]) if not x.startswith("NEG_")]
        if len(keep) == len(r["roles"]): continue
        r2 = {**r, "toks": [r["toks"][i] for i in keep], "roles": [r["roles"][i] for i in keep]}
        try: g1, g2 = view(r), view(r2)
        except Exception: continue
        if g1 is None or g2 is None or g1 == g2: continue
        n += 1; ok += pred(r["toks"]) == g1 and pred(r2["toks"]) == g2
    return {"pairs": n, "both_ok": round(ok / max(1, n), 3)}
def main():
    val = N.gen(11, N.FAM_TRAIN, 300, False)
    H = {"holdout_unseen_families": N.gen(7, N.FAM_HOLD, 300, False), "holdout_unseen_families_and_words": N.gen(8, N.FAM_HOLD, 300, True), "train_family_unseen_words": N.gen(9, N.FAM_TRAIN, 300, True), "val_train_families": val}
    out = {"gold": "ls_neural gold v2", "runs": []}
    for seed in (1, 2, 3):
        tr = N.gen(seed, N.FAM_TRAIN, 800, False); t = time.time(); MB = trainB(tr, 6, seed); tb = time.time() - t; MC = N.train(tr, 6, seed)
        for hn, rows in H.items():
            for arm, pr in (("B_flat_no_LS", lambda tk: predB(MB, tk)), ("C_tagger_assembler", lambda tk: predC(MC, tk))):
                acc = sum(pr(r["toks"]) == view(r) for r in rows) / len(rows)
                out["runs"].append({"set": hn, "seed": seed, "arm": arm, "sentiment_view_acc": round(acc, 3), "contrast": contrast(rows, pr), **({"train_s": round(tb, 2)} if arm[0] == "B" else {})})
    out["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
    print(json.dumps(out, indent=1))
main()
