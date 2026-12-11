#!/usr/bin/env python3
"""Shortcut-Audit v6 (VOR jedem Modelllauf). Triviale Merkmal-Tabellen (aus TRAININGSdaten) auf den gegateten Familien; Regel: <= Mehrheitsrate IN der Familie + 0,10.
Merkmale (v6 ergaenzt gegenueber v5): Nomenklasse (KB), Adjektiv-Wort (Kontext), Nomen, Rahmen-Form (Nomen/Adjektiv maskiert), (Klasse, erstes Funktionswort). Ausgabe JSON."""
import json, re, sys, hashlib, collections
import nano02_v6_gen as g
KBN = {k.lower(): v for k, v in g.KB_CLASS.items()}
ADJS = {"long", "short", "loud", "quiet", "lang", "kurz", "laut", "leise"} | set(g.KB_SYN)
def toks(t): return re.findall(r"[\wäöüßÄÖÜ]+|[?.!,]", t.lower())
def cls(t): return next((KBN[w] for w in toks(t) if w in KBN), "NONE")
def adj(t): return next((w for w in toks(t) if w in ADJS), "NONE")
def noun(t): return next((w for w in toks(t) if w in KBN), "NONE")
def shape(t): return " ".join("N" if w in KBN else "A" if w in ADJS else w for w in toks(t))
def first_fw(t): ts = toks(t); return ts[0] if ts else ""
FEATS = {"last_word": lambda t: toks(t)[-2] if len(toks(t)) > 1 else "", "length": lambda t: len(toks(t)), "noun_class": cls, "adjective": adj, "noun": noun, "frame_shape": shape,
         "class_x_firstword": lambda t: (cls(t), first_fw(t)), "class_x_lang": lambda t: (cls(t), bool(re.search(r"\b(der|die|das|war|ist)\b", t.lower())))}
def table(f_tr, y_tr, f_te, y_te):
    d = collections.defaultdict(list)
    for f, y in zip(f_tr, y_tr): d[f].append(y)
    best = {f: collections.Counter(v).most_common(1)[0][0] for f, v in d.items()}; m = collections.Counter(y_tr).most_common(1)[0][0]
    return sum(best.get(f, m) == y for f, y in zip(f_te, y_te)) / len(y_te)
GATED = ["F1_concession_reordered", "F2_stacked_negation_interjection", "F3a_context_unseen_nouns", "F3b_context_unseen_adjectives_synonym", "F3c_context_both_unseen"]
out = {"generator_sha256": hashlib.sha256(open(g.__file__, "rb").read()).hexdigest(), "rule": "feature table <= in-family majority + 0.10", "seeds": {}, "violations": []}
for seed in (21, 22, 23):
    d = g.generate(seed); tr = d["train"]; ytr = [r["label"] for r in tr]; res = {}
    for fam in GATED:
        te = d[fam]; yte = [r["label"] for r in te]; maj = max(collections.Counter(yte).values()) / len(yte)
        row = {"n": len(te), "in_family_majority": round(maj, 3)}
        for nm, fn in FEATS.items():
            a = table([fn(r["text"]) for r in tr], ytr, [fn(r["text"]) for r in te], yte); row[nm] = round(a, 3)
            if a > maj + 0.10: out["violations"].append({"seed": seed, "family": fam, "feature": nm, "acc": round(a, 3), "limit": round(maj + 0.10, 3)})
        res[fam] = row
    out["seeds"][f"seed{seed}"] = res
out["n_violations"] = len(out["violations"])
print(json.dumps(out, indent=1, sort_keys=True, ensure_ascii=False))
