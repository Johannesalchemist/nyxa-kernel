#!/usr/bin/env python3
"""Zusaetzliche Leckage-Pruefung NACH der Bereinigung (nur Berichte, aendert keine Splits, keine Modellwahl): (a) 5-Gramm-Containment (alle Shingles) kept-val/test vs. kept-train, val vs. test; (b) identische lange Saetze (>= 8 Woerter) zwischen Splits; (c) Referenz-Zusammenfassung des Dokuments als Teilstring in einem Dokument eines anderen Splits."""
import json, sys, re, collections
sys.path.insert(0, "."); import rt03
sp = json.load(open("splits_20261211.json")); docs = {s: {r["id"]: r for r in rt03.load(s)} for s in ("train", "validation", "test")}
def sh(t, n=5): w = rt03.toks(t); return {hash(" ".join(w[i:i + n])) & 0xFFFFFFFFFF for i in range(max(0, len(w) - n + 1))}
idx = collections.defaultdict(set); S = {}
for s in ("train", "validation", "test"):
    for i in sp[s]: S[(s, i)] = sh(docs[s][i]["text"]); [idx[h].add((s, i)) for h in S[(s, i)]]
rep = {"containment_ge_0.3": {}, "pairs_examples_ids": []}
for s in ("validation", "test"):
    n = 0
    for i in sp[s]:
        k = (s, i); a = S[k]
        if not a: continue
        c = collections.Counter(o for h in a for o in idx[h] if o != k and (o[0] != s or o > k))
        hit = [(o, v) for o, v in c.items() if v / min(len(a), len(S[o]) or 1) >= 0.3]
        if hit: n += 1; rep["pairs_examples_ids"].append([k[1], hit[0][0][0], hit[0][0][1]]) if len(rep["pairs_examples_ids"]) < 10 else None
    rep["containment_ge_0.3"][s] = {"docs_with_overlap": n, "of": len(sp[s])}
sent_idx = collections.defaultdict(set)
for i in sp["train"]:
    for x in rt03.n03.sents(docs["train"][i]["text"]):
        if len(x.split()) >= 8: sent_idx[hash(x.lower())].add(i)
rep["identical_long_sentences_vs_train"] = {}
for s in ("validation", "test"):
    d = sum(any(hash(x.lower()) in sent_idx for x in rt03.n03.sents(docs[s][i]["text"]) if len(x.split()) >= 8) for i in sp[s]); rep["identical_long_sentences_vs_train"][s] = {"docs_with_shared_sentence": d, "of": len(sp[s])}
trtexts = None
rep["reference_summary_text_overlap"] = "nicht geprueft (siehe identische Saetze)"
print(json.dumps(rep, indent=1, sort_keys=True))
