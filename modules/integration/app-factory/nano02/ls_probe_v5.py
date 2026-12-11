#!/usr/bin/env python3
"""LS-v0.2-Sonde auf den v5-Holdouts: Wie weit traegt die vorhandene gemeinsame Struktur (ls_parser/ls_contract) ohne Training? Reine Messung, kein Tuning; LS-Lexikon ist fremdgeschrieben (v0.2) und nicht an v5 angepasst."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../cognition/lingua-semantica"))
import ls_parser as P, nano02_v5_gen as g
out = {}
for seed in (11, 12, 13):
    d = g.generate(seed); res = {}
    for fam in ["val"] + g.FAMILIES:
        rows = d[fam]; ans = ok = 0; reasons = {}
        for x in rows:
            doc, why = P.parse(x["text"]); lab = P.sentiment_view(doc) if doc else None
            if lab is None: reasons[why or "incomplete"] = reasons.get(why or "incomplete", 0) + 1; continue
            ans += 1; ok += lab == x["label"]
        res[fam] = {"n": len(rows), "coverage": round(ans / len(rows), 3), "acc_answered": round(ok / max(1, ans), 3), "strict_acc": round(ok / len(rows), 3), "top_abstain": sorted(reasons.items(), key=lambda kv: -kv[1])[:2]}
    out[f"seed{seed}"] = res
print(json.dumps({"note": "LS v0.2 Sonde (regelbasiert, ungetraint)", "results": out}, indent=1, sort_keys=True))
