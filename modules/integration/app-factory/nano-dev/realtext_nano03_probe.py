#!/usr/bin/env python3
"""Nano.03 Realtext-Sonde auf LR-Sum eng (CC BY 4.0), NUR validation (Entwicklung; test versiegelt, wird nicht gelesen). Reine Messung, kein Tuning, keine Gates.
Fragen: (1) Referenzqualitaet/Extraktivitaet, (2) Orakel-Obergrenze (greedy ROUGE-1-F, k=2), (3) Lead-2 / TextRank / das synthetisch trainierte dev-Modell (mit und ohne Position) auf Realtext.
Metrik: ROUGE-1-F (Unigramm, lowercase, ohne Stoppwortentfernung) der gewaehlten Saetze gegen die menschliche Referenz. Stichprobe: erste 600 Dokumente von validation (Reihenfolge der Datei), Seed fuer Training 1."""
import json, os, sys, re, random, hashlib, statistics as st
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "lib"))
import n03, slots as S
import pyarrow.parquet as pq
P = "/home/user/data-nano03/lrsum-eng/validation.parquet"
raw = open(P, "rb").read(); sha = hashlib.sha256(raw).hexdigest(); assert sha == "a1952d57879f7e22d0fd986cbf52aedb7d68ff3fb542b8012a5702864a3e3e0c"
rows = pq.read_table(P).to_pylist()[:600]
def toks(s): return re.findall(r"\w+", s.lower())
def rf(sel, ref):
    a, b = toks(sel), toks(ref)
    if not a or not b: return 0.0
    from collections import Counter
    o = sum((Counter(a) & Counter(b)).values()); p, r = o / len(a), o / len(b); return 0 if o == 0 else 2 * p * r / (p + r)
def oracle(ss, ref, k=2):
    chosen = []
    for _ in range(k):
        best = max((i for i in range(len(ss)) if i not in chosen), key=lambda i: rf(" ".join(ss[j] for j in sorted(chosen + [i])), ref), default=None)
        if best is None: break
        if chosen and rf(" ".join(ss[j] for j in sorted(chosen + [best])), ref) <= rf(" ".join(ss[j] for j in sorted(chosen)), ref): break
        chosen.append(best)
    return sorted(chosen)
tr = S.gen03(random.Random(1 + 70), 800); W = S.lr_fit(tr, True, 1); Wn = S.lr_fit(tr, False, 1)
arms = {"lead2": lambda ss: S.lead(ss, 2), "textrank": lambda ss: S.textrank(ss, 2), "dev_model": lambda ss: n03.select(ss, W, 2, True), "dev_model_no_position": lambda ss: n03.select(ss, Wn, 2, False)}
res = {k: [] for k in arms}; res["oracle"] = []; stats = {"ref_words": [], "doc_sents": [], "novel_unigram_rate": [], "oracle_pos": []}; skipped = 0
for r in rows:
    ss = n03.sents(r["text"])
    if len(ss) < 3 or not r["summary"].strip(): skipped += 1; continue
    ref = r["summary"]; o = oracle(ss, ref); res["oracle"].append(rf(" ".join(ss[i] for i in o), ref)); stats["oracle_pos"] += o
    for k, f in arms.items(): res[k].append(rf(" ".join(ss[i] for i in f(ss)), ref))
    d = set(toks(r["text"])); rt = toks(ref); stats["novel_unigram_rate"].append(sum(w not in d for w in rt) / max(1, len(rt))); stats["ref_words"].append(len(rt)); stats["doc_sents"].append(len(ss))
pos = stats["oracle_pos"]
out = {"corpus": "bltlab/lr-sum eng validation", "file_sha256": sha, "n_docs": len(res["oracle"]), "skipped": skipped, "rouge1_f_mean": {k: round(st.mean(v), 4) for k, v in res.items()},
       "reference": {"median_words": st.median(stats["ref_words"]), "median_doc_sentences": st.median(stats["doc_sents"]), "novel_unigram_rate_mean": round(st.mean(stats["novel_unigram_rate"]), 3)},
       "oracle_sentence_position": {"share_first_3": round(sum(p < 3 for p in pos) / len(pos), 3), "share_first_sentence": round(sum(p == 0 for p in pos) / len(pos), 3), "median_pos": st.median(pos)},
       "note": "synthetisches dev-Modell ohne Anpassung an Realtext; Messung, keine Qualifikation"}
print(json.dumps(out, indent=1, sort_keys=True))
