#!/usr/bin/env python3
"""Nano04 Keywords: CPU pilot (stdlib, Dev/Sandbox, synthetic). Gold = planted topic terms BY CONSTRUCTION (not real-world relevance).
Arms: A RAKE-like (stopword-split phrase scoring, no training), B TF-IDF (IDF frozen from train corpus), C learned logistic scorer over token features (tf, idf, first-pos, length, capitalised, in-first-sentence).
Metric: F1@3 vs the 3 planted terms (k = |gold|, so P=R=F1). Holdouts: unseen_topic_words, tf1_vs_frequent_distractor, short_docs, mixed_de. Seeds 1-3. No authority; no promotion."""
import json, math, random, hashlib, time, resource, os
STOP = {"en": "the a of and to in is was with that for it on as at by this from be are".split(), "de": "der die das und zu in ist war mit dass für es auf als an von dies sind".split()}
COMMON = {"en": "report team meeting plan result system time work year part case point group".split(), "de": "Bericht Team Treffen Plan Ergebnis System Zeit Arbeit Jahr Teil Fall Punkt Gruppe".split()}
TOPIC = {"en": "turbine glacier mortgage vaccine satellite harbor orchard tariff enzyme lantern quarry sensor pigment delta kiln reactor tundra cipher monsoon alloy fossil pylon bakery canyon ledger moth plasma regatta sonar thicket".split(),
         "de": "Turbine Gletscher Hypothek Impfstoff Satellit Hafen Obstgarten Zoll Enzym Laterne Steinbruch Sensor Pigment Mündung Brennofen Reaktor Tundra Chiffre Monsun Legierung Fossil Mast Bäckerei Schlucht Kontobuch Motte Plasma Regatta Sonar Dickicht".split()}
SPLIT = {"train": range(0, 20), "hold": range(20, 30)}
def doc(rng, lang, group, nkw=3, nfill=40, hard=False):
    kws = rng.sample([TOPIC[lang][i] for i in SPLIT[group]], nkw); toks = []
    cm = rng.sample(COMMON[lang], 2)
    for _ in range(nfill): toks.append(rng.choice(STOP[lang]) if rng.random() < .5 else rng.choice(COMMON[lang]))
    if hard: toks += [cm[0]] * 8                                          # frequent distractor, never a keyword
    for k in kws:
        for _ in range(1 if hard else rng.choice([1, 2, 3, 4])): toks.insert(rng.randrange(len(toks) + 1), k)
    rng.shuffle(toks) if False else None
    s = " ".join(toks); return {"text": s, "gold": sorted(w.lower() for w in kws), "lang": lang}
def words(text): return [w for w in text.replace(".", " ").split()]
def df_table(docs):
    df = {}
    for d in docs:
        for w in set(x.lower() for x in words(d["text"])): df[w] = df.get(w, 0) + 1
    return {"n": len(docs), "df": df}
def idf(T, w): return math.log((T["n"] + 1) / (T["df"].get(w, 0) + 1)) + 1
def cands(text, lang):
    ws = words(text); lo = [w.lower() for w in ws]; seen = {}
    for i, (w, l) in enumerate(zip(ws, lo)):
        if l in STOP[lang]: continue
        e = seen.setdefault(l, {"tf": 0, "first": i, "cap": w[:1].isupper()}); e["tf"] += 1
    return seen, len(ws)
def predB(T, d, k=3):
    c, n = cands(d["text"], d["lang"]); return sorted(c, key=lambda w: (-c[w]["tf"] * idf(T, w), w))[:k]
def predD(d, k=3):                                                         # CONTROL: shortcut = "not in the common pool" (uses the generator's construction; not a real keyword method)
    c, n = cands(d["text"], d["lang"]); cm = {x.lower() for x in COMMON[d["lang"]]}; return sorted((w for w in c if w not in cm), key=lambda w: (-c[w]["tf"], w))[:k]
def predA(d, k=3):                                                         # RAKE-like: split on stopwords; single-word phrases; score = deg/freq ~ freq here -> by word freq*len
    c, n = cands(d["text"], d["lang"]); return sorted(c, key=lambda w: (-(c[w]["tf"] * (len(w) ** .5)), w))[:k]
def fv(T, w, e, n, d):
    return [1.0, math.log(1 + e["tf"]), idf(T, w), e["first"] / max(1, n), len(w) / 10, 1.0 if e["cap"] and d["lang"] == "en" else 0.0, math.log(1 + e["tf"]) * idf(T, w)]
def trainC(T, docs, seed, epochs=8, lr=0.1):
    rng = random.Random(seed); X = []
    for d in docs:
        c, n = cands(d["text"], d["lang"])
        for w, e in c.items(): X.append((fv(T, w, e, n, d), 1.0 if w in d["gold"] else 0.0))
    W = [0.0] * 7
    for ep in range(epochs):
        rng.shuffle(X)
        for x, y in X:
            z = sum(a * b for a, b in zip(W, x)); p = 1 / (1 + math.exp(-max(-30, min(30, z))))
            for i in range(7): W[i] -= lr / (1 + .3 * ep) * ((p - y) * x[i] + 1e-4 * W[i])
    return {"schema": "nyxa-nano04-lr-v0.1", "w": [round(v, 5) for v in W], "n_cands": len(X)}
def predC(T, M, d, k=3):
    c, n = cands(d["text"], d["lang"]); return sorted(c, key=lambda w: (-sum(a * b for a, b in zip(M["w"], fv(T, w, c[w], n, d))), w))[:k]
def f1(pred, gold): h = len(set(pred) & set(gold)); return h / max(1, len(gold))
def holdouts(seed=20261210, n=200):
    rng = random.Random(seed); H = {"unseen_topic_words": [], "tf1_vs_frequent_distractor": [], "short_docs": [], "mixed_de": [], "seen_words_new_docs": []}
    for i in range(n):
        l = ["en", "de"][i % 2]
        H["unseen_topic_words"].append(doc(rng, l, "hold")); H["tf1_vs_frequent_distractor"].append(doc(rng, l, "hold", hard=True))
        H["short_docs"].append(doc(rng, l, "hold", nfill=6)); H["mixed_de"].append(doc(rng, "de", "hold")); H["seen_words_new_docs"].append(doc(rng, l, "train"))
    return H
def ev(fn, H): return {k: round(sum(f1(fn(d), d["gold"]) for d in rows) / len(rows), 3) for k, rows in H.items()}
def main():
    here = os.path.dirname(os.path.abspath(__file__)); H = holdouts(); hsha = hashlib.sha256(json.dumps(H, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    res = {"holdout_sha256": hsha, "labels_by": "construction (not real-world)", "runs": []}; res["runs"].append({"arm": "A_rake_like", **ev(predA, H)}); res["runs"].append({"arm": "D_control_common_pool_shortcut", **ev(predD, H)})
    for seed in (1, 2, 3):
        rng = random.Random(seed); docs = [doc(rng, ["en", "de"][i % 2], "train", hard=(i % 4 == 0)) for i in range(800)]
        t = time.time(); T = df_table(docs); M = trainC(T, docs, seed); tt = time.time() - t
        res["runs"].append({"arm": "B_tfidf", "seed": seed, **ev(lambda d: predB(T, d), H)}); res["runs"].append({"arm": "C_learned_lr", "seed": seed, "train_s": round(tt, 2), "w": M["w"], **ev(lambda d: predC(T, M, d), H)})
        if seed == 1:
            blob = json.dumps({"model": M, "df": T}, sort_keys=True); p = os.path.join(here, "nano04_C_seed1.weights.json"); open(p, "w").write(blob); res["artifact"] = {"file": os.path.basename(p), "sha256": hashlib.sha256(blob.encode()).hexdigest()}
    res["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1); print(json.dumps(res, indent=1))
if __name__ == "__main__": main()
