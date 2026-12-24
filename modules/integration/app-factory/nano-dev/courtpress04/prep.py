#!/usr/bin/env python3
"""Stufe prep: Dedup, Train-Stichprobe, Satz-/Orakel-Cache. Nur Statistik im Report, keine Texte."""
import json, pickle, random, sys, time
from collections import Counter, defaultdict
import cp04 as C
t0 = time.time(); R = {"stage": "prep", "date": "2026-12-12"}
D = {s: C.load_split(s) for s in ("train", "validation", "test")}
R["raw"] = {s: len(v) for s, v in D.items()}
def key(r): return C.norm_hash(r["judgement"]), C.norm_hash(C.clean_ref(r["summary"]))
removed = Counter(); keep = {"train": [], "validation": [], "test": []}
seen_j = {}; seen_s = {}; seen_id = {}
sh_idx = defaultdict(set)  # sampled shingle -> train doc idx
for s in ("train", "validation", "test"):
    for r in D[s]:
        jh, sh = key(r); r["_sh"] = None
        if r["id"] in seen_id: removed[f"{s}:id_dup"] += 1; continue
        if jh in seen_j: removed[f"{s}:exact_judgement_vs_{seen_j[jh]}"] += 1; continue
        if sh in seen_s: removed[f"{s}:exact_summary_vs_{seen_s[sh]}"] += 1; continue
        seen_id[r["id"]] = s; seen_j[jh] = s; seen_s[sh] = s
        keep[s].append(r)
# Beinahe-Duplikate (Jaccard >= 0.5 auf Shingle-Stichprobe) val/test gegen frueheren Split
def near(src, ref_sets, ref_idx):
    out = []
    for r in src:
        a = C.sampled(r["judgement"])
        if not a: out.append(r); continue
        cand = Counter()
        for h in a:
            for j in ref_idx.get(h, ()): cand[j] += 1
        dup = any(c / len(a | ref_sets[j]) >= 0.5 for j, c in cand.items())
        if dup: removed[f"{r['_split']}:near_dup"] += 1
        else: out.append(r)
    return out
def index(rs):
    sets = [C.sampled(r["judgement"]) for r in rs]; idx = defaultdict(list)
    for j, st in enumerate(sets):
        for h in st: idx[h].append(j)
    return sets, idx
for s in keep:
    for r in keep[s]: r["_split"] = s
tr_sets, tr_idx = index(keep["train"])
keep["validation"] = near(keep["validation"], tr_sets, tr_idx)
keep["test"] = near(keep["test"], tr_sets, tr_idx)
va_sets, va_idx = index(keep["validation"])
keep["test"] = near(keep["test"], va_sets, va_idx)
R["removed"] = dict(removed); R["kept"] = {s: len(v) for s, v in keep.items()}
R["kept_by_court"] = {s: dict(Counter(r["court"] for r in v)) for s, v in keep.items()}
# Train-Stichprobe: 1500 Dokumente, proportional nach Gericht, seed 7
rng = random.Random(7); tr = keep["train"]; by = defaultdict(list)
for r in tr: by[r["court"]].append(r)
samp = []
for c, v in by.items(): m = max(1, round(1500 * len(v) / len(tr))); rng.shuffle(v); samp += v[:m]
samp = sorted(samp, key=lambda r: r["id"])[:1500]
def proc(rs, with_oracle):
    out = []
    for r in rs:
        ss = C.sentences(r["judgement"]); ref = C.clean_ref(r["summary"])
        if len(ss) < 8 or len(ref.split()) < 30: continue
        o = {"id": r["id"], "court": r["court"], "ss": ss, "ref": ref}
        o["oracle"] = C.oracle([C.toks(s) for s in ss], C.toks(ref)); out.append(o)
    return out
P = {"train": proc(samp, True), "validation": proc(keep["validation"], True), "test": proc(keep["test"], True)}
R["usable"] = {s: len(v) for s, v in P.items()}
R["sentences_per_doc_median"] = {s: float(sorted(len(o["ss"]) for o in v)[len(v) // 2]) for s, v in P.items()}
R["ref_words_median"] = {s: float(sorted(len(o["ref"].split()) for o in v)[len(v) // 2]) for s, v in P.items()}
R["oracle_size_mean"] = {s: sum(len(o["oracle"]) for o in v) / len(v) for s, v in P.items()}
R["ids_disjoint"] = not (set(o["id"] for o in P["train"]) & set(o["id"] for o in P["validation"])) and not (set(o["id"] for o in P["validation"]) & set(o["id"] for o in P["test"]))
pickle.dump(P, open(f"{C.CACHE}/prep.pkl", "wb"))
R["elapsed_s"] = round(time.time() - t0, 1)
json.dump(R, open(f"{__import__('os').path.dirname(__import__('os').path.abspath(__file__))}/prep_report_20261212.json", "w"), indent=1)
print(json.dumps({k: R[k] for k in ("raw", "removed", "kept", "usable", "oracle_size_mean", "ids_disjoint", "elapsed_s")}, indent=1))
