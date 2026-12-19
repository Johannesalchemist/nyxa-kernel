#!/usr/bin/env python3
"""nano.02 v2 (lokal, synthetisch): Negation/Mischsaetze im Training, eingefrorener Blind-Holdout mit NEUEN Templates, Hybrid-Variante.
Hyperparameter nur auf Validation. Regelbaseline bleibt. Keine Gate-Absenkung. Importiert v1 unveraendert."""
import json, random, sys, nano02 as n
from nano02 import *
BLIND_FAM = {"en": ["Overall the {n} turned out {a}.", "Everyone agreed the {n} was {a}.", "Last week the {n} looked {a}."],
             "de": ["Insgesamt erwies sich der {n} als {a}.", "Alle fanden den {n} {a}.", "Letzte Woche wirkte der {n} {a}."]}
BLIND_NEG = {"en": "Overall the {n} was not {a}.", "de": "Insgesamt war der {n} nicht {a}."}
BLIND_MIX = {"en": "Everyone said the {n} was {a} but also {b}.", "de": "Alle sagten, der {n} sei {a}, aber auch {b}."}
NEVER = {"en": "The {n} was never {a}.", "de": "Der {n} war nie {a}."}

NOUN_SPLIT = {'train': [0, 1, 2, 3], 'val': [4], 'blind': [5]}   # gruppierter Split: Nomen sind je Split disjunkt
def make(rng, n_, kind, exclude, blind=False, group='train'):
    out, seen, tries = [], set(exclude), 0
    while len(out) < n_ and tries < n_ * 80:
        tries += 1; lang = rng.choice(["en", "de"]); lab = LABELS[len(out) % 3]; noun = NOUNS[lang][rng.choice(NOUN_SPLIT[group])]
        fam = BLIND_FAM if blind else {l: FAMILIES[l][0:4] for l in FAMILIES}
        neg_t = BLIND_NEG if blind else NEGATION; mix_t = BLIND_MIX if blind else MIXED
        c = rng.choice(["plain", "neg"]) if lab != "pos" else "plain"
        if lab == "neu": c = rng.choice(["plain", "neg", "mix"])
        if kind == "plain_only": c = "plain"
        if kind == "never": c = "never"
        if c == "plain": txt = rng.choice(fam[lang]).format(n=noun, a=rng.choice({"pos": POS, "neg": NEG, "neu": NEU}[lab][lang]))
        elif c == "neg": txt = neg_t[lang].format(n=noun, a=rng.choice((POS if lab == "neg" else NEG)[lang]))     # not+pos->neg ; not+neg->neu
        elif c == "mix": txt = mix_t[lang].format(n=noun, a=rng.choice(POS[lang]), b=rng.choice(NEG[lang]))
        else: txt = NEVER[lang].format(n=noun, a=rng.choice(POS[lang])); lab = "neg"   # Stress: neues Negationswort, Label neg
        if kind == "never" and lab != "neg": continue
        if txt in seen: continue
        seen.add(txt); out.append({"text": txt, "label": lab, "lang": lang, "construct": c})
    return out

def gen(seed, n_train=1500, n_val=300, n_blind=300):
    rng = random.Random(seed); d = {}; used = set()
    d["train"] = make(rng, n_train, "mixed", used, group="train"); used |= {r["text"] for r in d["train"]}
    d["val"] = make(rng, n_val, "mixed", used, group="val"); used |= {r["text"] for r in d["val"]}
    d["blind"] = make(rng, n_blind, "mixed", used, blind=True, group="blind"); used |= {r["text"] for r in d["blind"]}
    d["blind_never"] = make(rng, 90, "never", used, blind=True, group="blind")
    return d

def f(text, hybrid):
    ft = feats(text)
    if hybrid:
        for k, name in enumerate((rule_predict(text, False), rule_predict(text, True))): ft[1 + zlib.crc32((f"__r{k}_" + name).encode()) % (D - 1)] = 1.0
    return ft
import zlib
def train(rows, seed, hybrid, epochs, lr, l2):
    rng = random.Random(seed); W = [[0.0] * D for _ in LABELS]; data = [(f(r["text"], hybrid), LABELS.index(r["label"])) for r in rows]
    for ep in range(epochs):
        rng.shuffle(data); eta = lr / (1 + 0.3 * ep)
        for ft, y in data:
            z = [sum(W[k][i] * v for i, v in ft.items()) for k in range(3)]; m = max(z); e = [math.exp(x - m) for x in z]; s = sum(e)
            for k in range(3):
                g = e[k] / s - (1.0 if k == y else 0.0)
                for i, v in ft.items(): W[k][i] -= eta * (g * v + l2 * W[k][i])
    return W
import math
def pred(W, t, hybrid): 
    ft = f(t, hybrid); z = [sum(W[k][i] * v for i, v in ft.items()) for k in range(3)]; return LABELS[max(range(3), key=lambda k: (z[k], -k))]
def mf1(rows, fn): return n.metrics([r["label"] for r in rows], [fn(r["text"]) for r in rows])["macro_f1"]

if __name__ == "__main__":
    grid = [(lr, ep, l2) for lr in (0.05, 0.2) for ep in (6, 12, 24) for l2 in (1e-5, 1e-3)]; res = {}
    for hybrid in (False, True):
        d1 = gen(1); best = max(grid, key=lambda g: mf1(d1["val"], lambda t, W=train(d1["train"], 1, hybrid, g[1], g[0], g[2]): pred(W, t, hybrid)))
        runs = []
        for s in range(1, 6):
            d = gen(s); W = train(d["train"], s, hybrid, best[1], best[0], best[2])
            runs.append({"val": mf1(d["val"], lambda t: pred(W, t, hybrid)), "blind": mf1(d["blind"], lambda t: pred(W, t, hybrid)), "blind_never": mf1(d["blind_never"], lambda t: pred(W, t, hybrid)) if False else n.metrics([r["label"] for r in d["blind_never"]], [pred(W, r["text"], hybrid) for r in d["blind_never"]])["accuracy"]})
        res["hybrid" if hybrid else "logreg"] = {"params": best, "runs": runs}
    rb = []; 
    for s in range(1, 6): d = gen(s); rb.append({"rule": mf1(d["blind"], lambda t: rule_predict(t, False)), "rule_neg": mf1(d["blind"], lambda t: rule_predict(t, True)), "never_acc_rule_neg": n.metrics([r["label"] for r in d["blind_never"]], [rule_predict(r["text"], True) for r in d["blind_never"]])["accuracy"]})
    res["rules"] = rb; print(json.dumps(res, indent=1))
