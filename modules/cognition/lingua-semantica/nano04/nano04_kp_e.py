#!/usr/bin/env python3
"""Arm E (v0): discourse-relational centrality, NO training. Each sentence is typed by a relation lexicon (DEFINITION/FOCUS = central, CONTRAST/ASIDE/ELSEWHERE = peripheral, else neutral);
a phrase's score = sum over its mentions of the relation weight of the sentence it occurs in (+ title bonus); maximal n-gram preferred. This is a hand-written multilingual discourse-relation lexicon
(no SPO parsing, no learned parts; the LS parser has ~1.5% coverage on real text and cannot supply relations here). CONTAMINATION DISCLOSURE: the author of this lexicon also wrote the held-out
family wording ('hold'); 'hold' results for E are therefore an optimistic upper bound. The 'probe' family uses wording deliberately NOT in the lexicon and measures lexicon brittleness.
Also: paraphrase stability = mean Jaccard of predicted top-3 between the same underlying document rendered in train/hold/probe wording."""
import re, json, random, time, os, resource, hashlib
import numpy as np
import kp_gen as G, nano04_kp as K
CENTRAL = {"en": ["defined as", "main subject", "we describe", "focus of this", "centres on", "closer look"], "de": ["bezeichnet", "hauptthema", "beschreiben wir", "im mittelpunkt", "dreht sich um", "genauerer blick"]}
PERIPH = {"en": ["unlike", "in passing", "side note", "elsewhere", "not here"], "de": ["anders als", "am rande", "nebenbei", "anderswo", "nicht hier"]}
def sent_split(text): return [s for s in re.split(r"(?<=[.!?])\s+|\n", text) if s.strip()]
def scoreE(d, T=None):
    C, n, tt = K.cands(d); lang = d["lang"]; S = sent_split(d["text"]); sc = {k: 0.0 for k in C}
    for s in S:
        sl = s.lower(); w = 2.0 if any(m in sl for m in CENTRAL[lang]) else (0.0 if any(m in sl for m in PERIPH[lang]) else 1.0)
        toks = K.toks(s); st = set(G.S[lang]); seen = set()
        for m in (1, 2, 3):
            for i in range(len(toks) - m + 1):
                g = toks[i:i + m]
                if g[0] in st or g[-1] in st or any(len(x) < 3 for x in g): continue
                k = " ".join(g)
                if k in sc: sc[k] += w
    for k in sc:
        if all(x in tt for x in k.split()): sc[k] += 1.0
        if T is not None: sc[k] *= K.idf(T, k)                                 # E2: relation-weighted tf x idf (idf from TRAIN docs only)
        sc[k] += 0.01 * len(k.split())                                      # prefer maximal n-gram on ties
    keys = list(C); return keys, [sc[k] for k in keys]
def predE(d, T=None): keys, s = scoreE(d, T); return K.topk(s, keys)
def pred_lr_mlp(models, d, T):
    mu, sd, LR, ML, which = models; C, n, tt = K.cands(d); keys = list(C); X = np.array([K.fvec(T, k, C[k], n, tt) for k in keys]); Xn = (X - mu) / sd
    return K.topk(K.sc_lr(LR, Xn) if which == "C" else K.sc_mlp(ML, Xn), keys)
def jac(a, b): a, b = set(a), set(b); return len(a & b) / max(1, len(a | b))
def f1m(preds, rows): return round(sum(K.f1(p, d["gold"]) for p, d in zip(preds, rows)) / len(rows), 3)
def main():
    out = {"labels_by": "construction (interim)", "runs": [], "stability": []}
    R = {"hold_unseen_dom": G.build(20261211 + 4, 300, "hold", G.HOLD_DOM), "probe_unseen_dom": G.build(20261211 + 4, 300, "probe", G.HOLD_DOM),
         "hard_hold_unseen_dom": G.build(20261211 + 5, 300, "hold", G.HOLD_DOM, hard=True), "hard_probe_unseen_dom": G.build(20261211 + 5, 300, "probe", G.HOLD_DOM, hard=True), "seen_fam_unseen_dom": G.build(20261211 + 3, 300, "train", G.HOLD_DOM)}
    PAIR = {f: G.build(20261211 + 9, 300, f, G.TRAIN_DOM) for f in ("train", "hold", "probe")}              # SAME underlying docs, 3 renderings
    for seed in (1, 2, 3):
        tr = [d for i in range(2) for d in G.build(seed * 10 + i, 600, "train", G.TRAIN_DOM)]; T = K.dfT(tr); X, Y = K.build(T, tr); mu, sd = X.mean(0), X.std(0) + 1e-6; Xn = (X - mu) / sd
        LR = K.fit_lr(Xn, Y, seed); ML = K.fit_mlp(Xn, Y, seed); preds = {}
        arms = {"A_tf_rule": lambda d: K.topk(*(lambda C: ([C[k]["tf"] * len(k.split()) ** .5 for k in C], list(C)))(K.cands(d)[0])[::-1]) if False else None}
        def A(d): C = K.cands(d)[0]; keys = list(C); return K.topk([C[k]["tf"] * len(k.split()) ** .5 for k in keys], keys)
        fn = {"A_tf_rule": A, "C_logreg": lambda d: pred_lr_mlp((mu, sd, LR, ML, "C"), d, T), "D_mlp32": lambda d: pred_lr_mlp((mu, sd, LR, ML, "D"), d, T), "E_relational_v0": predE, "E2_relational_x_idf": lambda d: predE(d, T)}
        for sn, rows in R.items():
            for an, f in fn.items(): out["runs"].append({"seed": seed, "set": sn, "arm": an, "f1_at3": f1m([f(d) for d in rows], rows)})
        for an, f in fn.items():
            P = {fam: [f(d) for d in rows] for fam, rows in PAIR.items()}
            out["stability"].append({"seed": seed, "arm": an, "f1_train_wording": f1m(P["train"], PAIR["train"]), "f1_hold_wording": f1m(P["hold"], PAIR["hold"]), "f1_probe_wording": f1m(P["probe"], PAIR["probe"]),
                                     "jaccard_train_vs_hold": round(sum(jac(a, b) for a, b in zip(P["train"], P["hold"])) / 300, 3), "jaccard_train_vs_probe": round(sum(jac(a, b) for a, b in zip(P["train"], P["probe"])) / 300, 3), "jaccard_hold_vs_probe": round(sum(jac(a, b) for a, b in zip(P["hold"], P["probe"])) / 300, 3)})
    out["lexicon_sha256"] = hashlib.sha256(json.dumps([CENTRAL, PERIPH], sort_keys=True).encode()).hexdigest(); out["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1); print(json.dumps(out, indent=1))
if __name__ == "__main__": main()
