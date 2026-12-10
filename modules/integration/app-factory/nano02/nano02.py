#!/usr/bin/env python3
"""nano.02 sentiment Dev-Pilot (ENTWURF, lokal entwickelt, NICHT auf Server B ausgefuehrt).
Reines Python (stdlib), kein Netz, keine Downloads, keine personenbezogenen Daten. Daten sind SYNTHETISCH und
durch Konstruktion gelabelt: Ergebnisse sind KEINE Realweltleistung (siehe NANO02-SENTIMENT-PILOT-SPEC.md).
"""
import argparse, hashlib, json, math, os, random, re, resource, sys, time, zlib

LABELS = ["neg", "neu", "pos"]
POS = {"en": ["great", "excellent", "wonderful", "fantastic", "lovely", "impressive"], "de": ["großartig", "ausgezeichnet", "wunderbar", "fantastisch", "toll", "beeindruckend"]}
NEG = {"en": ["terrible", "awful", "horrible", "disappointing", "poor", "useless"], "de": ["schrecklich", "furchtbar", "enttäuschend", "schlecht", "nutzlos", "mies"]}
NEU = {"en": ["red", "large", "new", "wooden", "round", "heavy"], "de": ["rot", "groß", "neu", "hölzern", "rund", "schwer"]}
UPOS = {"en": ["superb", "splendid"], "de": ["erstklassig", "hervorragend"]}      # unseen at training time
UNEG = {"en": ["dreadful", "abysmal"], "de": ["katastrophal", "miserabel"]}
UNEU = {"en": ["blue", "small", "old"], "de": ["blau", "klein", "alt"]}
NOUNS = {"en": ["service", "movie", "coffee", "evening", "plan", "test"], "de": ["Service", "Film", "Kaffee", "Abend", "Plan", "Test"]}
FAMILIES = {"en": ["The {n} was {a}.", "I found the {n} {a}.", "Honestly, the {n} seems {a}.", "The {n} is really {a}.", "Today the {n} was {a}.", "People say the {n} is {a}.", "For me the {n} stays {a}.", "To be fair, the {n} felt {a}."],
            "de": ["Der {n} war {a}.", "Ich fand den {n} {a}.", "Ehrlich gesagt wirkt der {n} {a}.", "Der {n} ist wirklich {a}.", "Heute war der {n} {a}.", "Man sagt, der {n} sei {a}.", "Für mich ist der {n} {a}.", "Der {n} bleibt {a}."]}
SPLIT_IDX = {"train": range(0, 4), "val": range(4, 6), "test": range(6, 8)}     # template families are disjoint across splits
NEGATION = {"en": "The {n} was not {a}.", "de": "Der {n} war nicht {a}."}
MIXED = {"en": "The {n} was {a} but {b}.", "de": "Der {n} war {a}, aber {b}."}
NOT_WORDS = {"not", "nicht"}
# Labelkonvention (Konstruktion, kein Realweltmass): not+pos -> neg; not+neg -> neu; pos+neg gemischt -> neu.

def sha(b): return hashlib.sha256(b).hexdigest()
def tokens(s): return re.findall(r"\w+", s.lower())

def _items(rng, n, templates, picker, split, subset, exclude=frozenset()):
    out, seen, tries = [], set(exclude), 0
    while len(out) < n and tries < n * 50:
        tries += 1
        lang = rng.choice(["en", "de"]); label = LABELS[len(out) % 3]
        text, lab = picker(rng, lang, label, templates)
        if text in seen: continue
        seen.add(text); out.append({"text": text, "label": lab, "lang": lang, "split": split, "subset": subset})
    return out

def _plain(pos_pool, neg_pool, neu_pool):
    def pick(rng, lang, label, tmpl):
        pool = {"pos": pos_pool, "neg": neg_pool, "neu": neu_pool}[label][lang]
        return rng.choice(tmpl[lang]).format(n=rng.choice(NOUNS[lang]), a=rng.choice(pool)), label
    return pick

def generate(seed=1, n_train=1200, n_val=300, n_test=300, n_hold=150):
    rng = random.Random(seed); data = {}
    used = lambda: {r["text"] for rows in data.values() for r in rows}   # holdouts never repeat a sentence from any earlier split
    for split, n in (("train", n_train), ("val", n_val), ("test", n_test)):
        tm = {l: [FAMILIES[l][i] for i in SPLIT_IDX[split]] for l in FAMILIES}
        data[split] = _items(rng, n, tm, _plain(POS, NEG, NEU), split, split)
    tm_test = {l: [FAMILIES[l][i] for i in SPLIT_IDX["test"]] for l in FAMILIES}
    data["ho_unseen"] = _items(rng, n_hold, tm_test, _plain(UPOS, UNEG, UNEU), "holdout", "ho_unseen", used())
    def neg_pick(rng, lang, label, _):
        n = rng.choice(NOUNS[lang])
        if label == "neg": return NEGATION[lang].format(n=n, a=rng.choice(POS[lang])), "neg"      # not good
        if label == "neu": return NEGATION[lang].format(n=n, a=rng.choice(NEG[lang])), "neu"      # not bad (convention)
        return rng.choice(FAMILIES[lang][6:8]).format(n=n, a=rng.choice(POS[lang])), "pos"
    data["ho_negation"] = _items(rng, n_hold, None, neg_pick, "holdout", "ho_negation", used())
    def mix_pick(rng, lang, label, _):
        n = rng.choice(NOUNS[lang])
        if label == "neu": return MIXED[lang].format(n=n, a=rng.choice(POS[lang]), b=rng.choice(NEG[lang])), "neu"
        pool = POS if label == "pos" else NEG
        return rng.choice(FAMILIES[lang][6:8]).format(n=n, a=rng.choice(pool[lang])), label
    data["ho_mixed"] = _items(rng, n_hold, None, mix_pick, "holdout", "ho_mixed", used())
    return data

# ---------- Baselines ----------
def majority_fit(rows): 
    c = {l: 0 for l in LABELS}
    for r in rows: c[r["label"]] += 1
    return max(LABELS, key=lambda l: (c[l], l))
def rule_predict(text, negation_aware):
    toks = tokens(text); score = 0
    pos = {w for l in POS for w in POS[l]}; neg = {w for l in NEG for w in NEG[l]}
    for i, t in enumerate(toks):
        pol = 1 if t in pos else -1 if t in neg else 0
        if pol and negation_aware and i > 0 and toks[i - 1] in NOT_WORDS: pol = -1 if pol == 1 else 0   # not pos -> neg ; not neg -> neutral
        score += pol
    return "pos" if score > 0 else "neg" if score < 0 else "neu"

# ---------- Hashed logistic regression (softmax, SGD) ----------
D = 1 << 14
def feats(text):
    t = tokens(text); f = {0: 1.0}
    for w in t: f[1 + zlib.crc32(w.encode()) % (D - 1)] = 1.0
    for a, b in zip(t, t[1:]): f[1 + zlib.crc32((a + "_" + b).encode()) % (D - 1)] = 1.0
    return f
def train_lr(rows, seed=1, epochs=12, lr=0.2, l2=1e-5):
    rng = random.Random(seed); W = [[0.0] * D for _ in LABELS]; data = [(feats(r["text"]), LABELS.index(r["label"])) for r in rows]
    for ep in range(epochs):
        rng.shuffle(data); eta = lr / (1 + 0.3 * ep)
        for f, y in data:
            z = [sum(W[k][i] * v for i, v in f.items()) for k in range(3)]; m = max(z); e = [math.exp(x - m) for x in z]; s = sum(e)
            for k in range(3):
                g = e[k] / s - (1.0 if k == y else 0.0)
                for i, v in f.items(): W[k][i] -= eta * (g * v + l2 * W[k][i])
    return W
def lr_predict(W, text):
    f = feats(text); z = [sum(W[k][i] * v for i, v in f.items()) for k in range(3)]
    return LABELS[max(range(3), key=lambda k: (z[k], -k))]

# ---------- Metrics ----------
def metrics(y, p):
    n = len(y); acc = sum(a == b for a, b in zip(y, p)) / n if n else 0.0; f1s = []
    for l in LABELS:
        tp = sum(a == l and b == l for a, b in zip(y, p)); fp = sum(a != l and b == l for a, b in zip(y, p)); fn = sum(a == l and b != l for a, b in zip(y, p))
        pr = tp / (tp + fp) if tp + fp else 0.0; rc = tp / (tp + fn) if tp + fn else 0.0; f1s.append(2 * pr * rc / (pr + rc) if pr + rc else 0.0)
    z = 1.96; c = (acc + z * z / (2 * n)) / (1 + z * z / n) if n else 0.0; h = z * math.sqrt(acc * (1 - acc) / n + z * z / (4 * n * n)) / (1 + z * z / n) if n else 0.0
    return {"n": n, "accuracy": round(acc, 4), "macro_f1": round(sum(f1s) / 3, 4), "acc_wilson95": [round(max(0, c - h), 4), round(min(1, c + h), 4)]}

def run(out, seed=1, sizes=None, margin=0.05):
    t0 = time.process_time(); os.makedirs(out, exist_ok=True); data = generate(seed, **(sizes or {}))
    files = {}
    for name, rows in data.items():
        p = os.path.join(out, name + ".jsonl"); b = ("\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in rows) + "\n").encode()
        open(p, "wb").write(b); files[name + ".jsonl"] = sha(b)
    maj = majority_fit(data["train"]); W = train_lr(data["train"], seed)
    ck = {"model": "hashed-logreg-v1", "dim": D, "labels": LABELS, "seed": seed, "weights": {LABELS[k]: {str(i): round(W[k][i], 6) for i in range(D) if W[k][i] != 0.0} for k in range(3)}}
    cb = json.dumps(ck, sort_keys=True).encode(); open(os.path.join(out, "checkpoint.json"), "wb").write(cb)
    preds = {"majority": lambda t: maj, "rule": lambda t: rule_predict(t, False), "rule_neg": lambda t: rule_predict(t, True), "logreg": lambda t: lr_predict(W, t)}
    res = {}
    for split in ["val", "test", "ho_unseen", "ho_negation", "ho_mixed"]:
        y = [r["label"] for r in data[split]]; res[split] = {m: metrics(y, [f(r["text"]) for r in data[split]]) for m, f in preds.items()}
    pooled = [r for s in ("ho_unseen", "ho_negation", "ho_mixed") for r in data[s]]; y = [r["label"] for r in pooled]
    res["holdout_pooled"] = {m: metrics(y, [f(r["text"]) for r in pooled]) for m, f in preds.items()}
    best_rule = max(res["holdout_pooled"]["rule"]["macro_f1"], res["holdout_pooled"]["rule_neg"]["macro_f1"])
    gate = {"holdout_macro_f1_logreg": res["holdout_pooled"]["logreg"]["macro_f1"], "best_rule_baseline": best_rule, "required_margin": margin,
            "model_better_than_rules": res["holdout_pooled"]["logreg"]["macro_f1"] >= best_rule + margin}
    report = {"seed": seed, "synthetic_only": True, "disclaimer": "Synthetische, durch Konstruktion gelabelte Daten; keine Realweltleistung.", "label_convention": "not+pos->neg; not+neg->neu; mixed pos+neg->neu",
              "majority_label": maj, "metrics": res, "gate": gate, "data_sha256": files, "checkpoint_sha256": sha(cb), "script_sha256": sha(open(__file__, "rb").read()),
              "resources": {"cpu_seconds": round(time.process_time() - t0, 2), "peak_rss_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1), "threads": 1}}
    rb = json.dumps(report, indent=1, sort_keys=True, ensure_ascii=False).encode(); open(os.path.join(out, "report.json"), "wb").write(rb)
    return report

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--seed", type=int, default=1); a = ap.parse_args()
    r = run(a.out, a.seed); print(json.dumps({"gate": r["gate"], "resources": r["resources"], "checkpoint_sha256": r["checkpoint_sha256"]}, indent=1))
