"""Transfer: LS arms on the Nano02 v2 sentiment task (frozen parser A, tagger C) vs Nano02 logreg/rule_neg. Read-only use of nano02 code."""
import sys, os, json, re, time, resource
HERE = os.path.dirname(os.path.abspath(__file__)); N02 = os.path.join(HERE, "..", "..", "integration", "app-factory", "nano02")
sys.path.insert(0, N02); sys.path.insert(1, HERE)
import nano02 as n, nano02_v2 as v2, ls_neural as N, ls_parser as P
def lsA(t):
    d = P.parse(t)[0]; return P.sentiment_view(d) if d else None
def mk_C(M):
    def f(t):
        toks = re.findall(r"\w+", t); d, _ = N.assemble(toks, N.tag(M, toks)); return P.sentiment_view(d) if d else None
    return f
def acc(rows, fn):
    ok = ans = 0
    for r in rows:
        p = fn(r["text"]); ans += p is not None; ok += p == r["label"]
    return {"acc_strict": round(ok / len(rows), 3), "coverage": round(ans / len(rows), 3), "macro_f1_strict": round(n.metrics([r["label"] for r in rows], [fn(r["text"]) or "none" for r in rows])["macro_f1"], 3)}
def main():
    out = {"task": "nano02_v2 blind (new templates) and blind_never", "runs": []}
    for seed in (1, 2, 3):
        d = v2.gen(seed); W = v2.train(d["train"], seed, False, 12, 0.2, 1e-5); tr = N.gen(seed, N.FAM_TRAIN, 800, False); MC = N.train(tr, 6, seed)
        arms = {"nano02_logreg": lambda t: v2.pred(W, t, False), "nano02_rule_neg": lambda t: n.rule_predict(t, True), "LS_A_frozen_parser": lsA, "LS_C_tagger_assembler": mk_C(MC)}
        for sn in ("blind", "blind_never"):
            for an, fn in arms.items(): out["runs"].append({"seed": seed, "set": sn, "arm": an, "n": len(d[sn]), **acc(d[sn], fn)})
    out["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1); print(json.dumps(out, indent=1))
main()
