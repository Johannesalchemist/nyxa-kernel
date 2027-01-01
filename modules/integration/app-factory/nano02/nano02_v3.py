#!/usr/bin/env python3
"""nano.02 v3 (lokal, synthetisch, CPU, numpy): anspruchsvollerer Benchmark.

Gegenueber v2 (Decke: rule_neg 1,0) prueft v3 KOMPOSITIONALE Generalisierung:
  * Konstruktions-Holdout: einzelne Konstruktionen (Intensivierer, 'but'-Kontrast, 'although', Negationsreichweite,
    Distraktor-Nebensatz, Frage) kommen im Training NIE vor oder nur als Teilmenge.
  * Lexikon-Holdout: Polaritaetswoerter im Test sind ungesehen (teils mit morphologischem Hinweis un-/-los/-voll).
  * Nomen- und Familien-Holdout (gruppierter Split).
Label-Konvention (Konstruktion, dokumentiert, kein Realweltmass):
  not+pos -> neg ; not+neg -> neu ; never+pos -> neg ; Intensivierer/Abschwaecher behalten Polaritaet ;
  'X but Y' / 'although X, Y' -> Polaritaet von Y (letzter Fokus) ; Distraktor-Nebensatz zaehlt nicht ;
  'I don't think the N was X' -> Negation reicht ueber X (pos->neg, neg->neu) ; Frage -> neu.
Arme: A Mehrheit, B Lexikonregel, C rule_neg (nur not/nicht/never/nie), D rule_spec (kennt ALLE Konstruktionen;
Obergrenze/Orakel, aus derselben Spezifikation, daher NICHT als Gegner, sondern als Messlatte gelesen),
E logreg Wort+Bigramm, F logreg + Zeichen-3..5-Gramme, G Hybrid (F + Regelmerkmale B/C),
H 'gelerntes Lexikon + feste Kompositionsoperatoren' (Polaritaet pro Wort aus einfachen Saetzen gelernt, dann Operatoren).
Keine Netzzugriffe, keine Downloads, keine personenbezogenen Daten. Ergebnisse gelten nur fuer diesen synthetischen Satz."""
import hashlib, json, math, random, re, resource, sys, time, zlib
import numpy as np

LABELS = ["neg", "neu", "pos"]
SEEN = {"pos": {"en": ["great", "excellent", "wonderful", "fantastic", "lovely", "impressive"], "de": ["großartig", "ausgezeichnet", "wunderbar", "fantastisch", "toll", "beeindruckend"]},
        "neg": {"en": ["terrible", "awful", "horrible", "disappointing", "poor", "useless"], "de": ["schrecklich", "furchtbar", "enttäuschend", "schlecht", "nutzlos", "mies"]},
        "neu": {"en": ["red", "large", "new", "wooden", "round", "heavy"], "de": ["rot", "groß", "neu", "hölzern", "rund", "schwer"]}}
# ungesehene Woerter; Markierung 'morph' = trage sichtbare Hinweise (un-/-los/-voll/-lich) auf Polaritaet
UNSEEN = {"pos": {"en": ["superb", "splendid", "delightful", "flawless"], "de": ["erstklassig", "hervorragend", "vorzüglich", "makellos"]},
          "neg": {"en": ["dreadful", "abysmal", "pathetic", "unbearable"], "de": ["katastrophal", "miserabel", "jämmerlich", "unerträglich"]},
          "neu": {"en": ["blue", "small", "old", "metal"], "de": ["blau", "klein", "alt", "metallisch"]}}
NOUNS = {"en": ["service", "movie", "coffee", "evening", "plan", "test", "trip", "visit"], "de": ["Service", "Film", "Kaffee", "Abend", "Plan", "Test", "Urlaub", "Besuch"]}
NOUN_SPLIT = {"train": [0, 1, 2, 3], "val": [4], "test": [5, 6, 7]}
INTENS = {"en": ["very", "really", "extremely"], "de": ["sehr", "wirklich", "äußerst"]}
DIM = {"en": ["slightly", "somewhat"], "de": ["etwas", "ziemlich"]}
DISTR = {"en": ["The weather was awful.", "The queue was terrible.", "The start was poor."], "de": ["Das Wetter war schrecklich.", "Die Schlange war furchtbar.", "Der Start war schlecht."]}
DISTR_POS = {"en": ["The weather was lovely.", "The start was great."], "de": ["Das Wetter war wunderbar.", "Der Start war toll."]}
BASE_FAM = {"en": ["The {n} was {a}.", "I found the {n} {a}.", "The {n} is really {a}.", "Today the {n} was {a}."],
            "de": ["Der {n} war {a}.", "Ich fand den {n} {a}.", "Der {n} ist wirklich {a}.", "Heute war der {n} {a}."]}
TEST_FAM = {"en": ["Overall the {n} turned out {a}.", "Everyone agreed the {n} was {a}.", "Last week the {n} looked {a}."],
            "de": ["Insgesamt erwies sich der {n} als {a}.", "Alle fanden den {n} {a}.", "Letzte Woche wirkte der {n} {a}."]}
NOT = {"en": ["not", "never"], "de": ["nicht", "nie"]}
FEASIBLE = {"never": ["neg", "neu"], "scope": ["neg", "neu"], "question": ["neu"]}   # Labels, die die Konstruktion erzeugen kann
CONSTRUCTS = ["plain", "neg", "never", "intens", "dim", "but", "although", "scope", "distr", "question"]
TRAIN_C = ["plain", "neg", "mixed_seen"]        # Konstruktionen im Training: plain, einfache Negation (nicht 'never'/'nie')
STRESS_C = ["never", "intens", "dim", "but", "although", "scope", "distr", "question"]

def sha(b): return hashlib.sha256(b).hexdigest()
def toks(s): return re.findall(r"[\wäöüßÄÖÜ]+", s.lower())

def word(rng, lang, pol, unseen): return rng.choice((UNSEEN if unseen else SEEN)[pol][lang])
def flip(pol): return {"pos": "neg", "neg": "neu", "neu": "neu"}[pol]   # not+pos->neg ; not+neg->neu ; not+neu->neu

def build(rng, lang, c, lab, noun, fam, unseen):
    """Liefert (Text, Label) fuer Konstruktion c mit Ziellabel lab; None, wenn Konstruktion lab nicht erzeugen kann."""
    S = lambda p: word(rng, lang, p, unseen)
    A = lambda p: fam.format(n=noun, a=S(p))
    if c == "plain": return A(lab), lab
    if c == "neg":
        if lab == "neg": return f"{BASE_NEG[lang].format(n=noun, a=S('pos'), neg=NOT[lang][0])}", "neg"
        if lab == "neu": return f"{BASE_NEG[lang].format(n=noun, a=S('neg'), neg=NOT[lang][0])}", "neu"
        return A("pos"), "pos"
    if c == "never":
        if lab == "neg": return f"{BASE_NEG[lang].format(n=noun, a=S('pos'), neg=NOT[lang][1])}", "neg"
        if lab == "neu": return f"{BASE_NEG[lang].format(n=noun, a=S('neg'), neg=NOT[lang][1])}", "neu"
        return A("pos"), "pos"
    if c == "intens": w = rng.choice(INTENS[lang]); return BASE_INT[lang].format(n=noun, i=w, a=S(lab)), lab
    if c == "dim": w = rng.choice(DIM[lang]); return BASE_INT[lang].format(n=noun, i=w, a=S(lab)), lab
    if c == "but":     # letzter Fokus gewinnt; 'neu' = beide Haelften neutral
        first = ("neg" if lab == "pos" else "pos") if lab != "neu" else "neu"
        return BASE_BUT[lang].format(n=noun, a=S(first), b=S(lab)), lab
    if c == "although":
        first = ("neg" if lab == "pos" else "pos") if lab != "neu" else "neu"
        return BASE_ALTH[lang].format(n=noun, a=S(first), b=S(lab)), lab
    if c == "scope":   # 'I don't think the N was X': Negation reicht ueber X
        if lab == "neg": return BASE_SCOPE[lang].format(n=noun, a=S("pos")), "neg"
        if lab == "neu": return BASE_SCOPE[lang].format(n=noun, a=S("neg")), "neu"
        return None
    if c == "distr":   # Distraktor-Nebensatz mit Gegenpolaritaet zaehlt nicht
        if lab == "pos": return rng.choice(DISTR[lang]) + " " + A("pos"), "pos"
        if lab == "neg": return rng.choice(DISTR_POS[lang]) + " " + A("neg"), "neg"
        return rng.choice(DISTR[lang]) + " " + A("neu"), "neu"
    if c == "question": return BASE_Q[lang].format(n=noun, a=S(rng.choice(["pos", "neg"]))), "neu"
    return None

BASE_NEG = {"en": "The {n} was {neg} {a}.", "de": "Der {n} war {neg} {a}."}
BASE_INT = {"en": "The {n} was {i} {a}.", "de": "Der {n} war {i} {a}."}
BASE_BUT = {"en": "The {n} was {a}, but {b}.", "de": "Der {n} war {a}, aber {b}."}
BASE_ALTH = {"en": "Although the {n} was {a}, it was {b}.", "de": "Obwohl der {n} {a} war, war er {b}."}
BASE_SCOPE = {"en": "I don't think the {n} was {a}.", "de": "Ich glaube nicht, dass der {n} {a} war."}
BASE_Q = {"en": "Was the {n} {a}?", "de": "War der {n} {a}?"}
def lower_first(s): return s[0].lower() + s[1:]

def make(rng, n, group, constructs, unseen_lex, fam_set, used):
    out, seen, tries = [], set(used), 0
    while len(out) < n and tries < n * 100:
        tries += 1
        lang = rng.choice(["en", "de"]); c = rng.choice(constructs); lab = rng.choice(FEASIBLE.get(c, LABELS))
        noun = NOUNS[lang][rng.choice(NOUN_SPLIT[group])]; fam = rng.choice(fam_set[lang])
        r = build(rng, lang, c, lab, noun, fam, unseen_lex)
        if r is None: continue
        t, l = r
        if t in seen: continue
        seen.add(t); out.append({"text": t, "label": l, "lang": lang, "construct": c, "group": group})
    return out

def gen(seed, n_train=1800, n_val=300, n_test=240):
    rng = random.Random(seed); d = {}; used = set()
    d["train"] = make(rng, n_train, "train", ["plain", "plain", "neg"], False, BASE_FAM, used); used |= {r["text"] for r in d["train"]}
    d["val"] = make(rng, n_val, "val", ["plain", "neg"], False, BASE_FAM, used); used |= {r["text"] for r in d["val"]}
    # Test-Saetze: gleiche Konstruktionen wie Training, aber neue Nomen+Familien (T0), danach je Stress-Konstruktion einzeln (T1..)
    d["t0_plain_neg_newfam"] = make(rng, n_test, "test", ["plain", "neg"], False, TEST_FAM, used)
    for r in d["t0_plain_neg_newfam"]: used.add(r["text"])
    d["t1_unseen_lexicon"] = make(rng, n_test, "test", ["plain", "neg"], True, TEST_FAM, used)
    for r in d["t1_unseen_lexicon"]: used.add(r["text"])
    for c in STRESS_C:
        d["t2_" + c] = make(rng, n_test // 2, "test", [c], False, TEST_FAM if c in ("never", "intens", "dim", "distr", "question") else BASE_FAM, used)
        for r in d["t2_" + c]: used.add(r["text"])
    d["t2_pooled_seen_lexicon"] = make(rng, n_test * 2, "test", STRESS_C, False, TEST_FAM, used)
    for r in d["t2_pooled_seen_lexicon"]: used.add(r["text"])
    d["t3_stress_unseen_lexicon"] = make(rng, n_test, "test", STRESS_C, True, TEST_FAM, used)
    return d

# ---------------- Regeln ----------------
POSW = {w for l in SEEN["pos"] for w in SEEN["pos"][l]}; NEGW = {w for l in SEEN["neg"] for w in SEEN["neg"][l]}
def pol_of(t): return 1 if t in POSW else -1 if t in NEGW else 0
def rule_B(text):
    s = sum(pol_of(t) for t in toks(text)); return "pos" if s > 0 else "neg" if s < 0 else "neu"
def rule_C(text):
    t = toks(text); s = 0
    for i, w in enumerate(t):
        p = pol_of(w)
        if p and i > 0 and t[i - 1] in {"not", "nicht", "never", "nie"}: p = -1 if p == 1 else 0
        s += p
    return "pos" if s > 0 else "neg" if s < 0 else "neu"
def rule_D(text):
    """Orakel aus der Spezifikation: kennt alle Konstruktionen und das GESEHENE Lexikon (nicht das ungesehene)."""
    raw = text.strip(); low = raw.lower()
    if raw.endswith("?"): return "neu"
    t = toks(raw)
    neg_scope = any(x in t for x in ["think", "glaube"]) and ("don" in t or "nicht" in t)
    def clause_pol(tt):
        s = 0
        for i, w in enumerate(tt):
            p = pol_of(w)
            if p and i > 0 and tt[i - 1] in {"not", "nicht", "never", "nie"}: p = -1 if p == 1 else 0
            s += p
        return s
    if neg_scope:
        p = clause_pol([w for w in t if w not in {"don", "nicht"}]); p = -1 if p > 0 else 0 if p < 0 else 0
        return "neg" if p < 0 else "neu"
    # Fokus = letzter Teil: nach 'but'/'aber', nach Komma bei although/obwohl, letzter Satz bei mehreren Saetzen
    sents = [x for x in re.split(r"(?<=[.!])\s+", raw) if x]
    last = sents[-1]
    lt = toks(last)
    for sep in (["but"], ["aber"]):
        if sep[0] in lt: lt = lt[lt.index(sep[0]) + 1:]
    if "although" in lt or "obwohl" in lt:
        pass
    lw = last.lower()
    if lw.startswith(("although", "obwohl")) and "," in last: lt = toks(last.split(",", 1)[1])
    s = clause_pol(lt); return "pos" if s > 0 else "neg" if s < 0 else "neu"
rule_D_neutral = rule_D

# ---------------- Merkmale / Modelle (numpy) ----------------
DIM_F = 1 << 15
def h(s): return 1 + zlib.crc32(s.encode()) % (DIM_F - 1)
def feats_word(t):
    w = toks(t); f = {0}
    f |= {h("u:" + x) for x in w}; f |= {h("b:" + a + "_" + b) for a, b in zip(w, w[1:])}; return f
def feats_char(t, hybrid=False):
    f = feats_word(t)
    for x in toks(t):
        y = f"<{x}>"
        for n in (3, 4, 5):
            for i in range(len(y) - n + 1): f.add(h("c:" + y[i:i + n]))
    if hybrid:
        f.add(h("rB:" + rule_B(t))); f.add(h("rC:" + rule_C(t)))
    return f
def tomat(rows, ff):
    idx = [sorted(ff(r["text"])) for r in rows]; y = np.array([LABELS.index(r["label"]) for r in rows]); return idx, y
def train_lr(idx, y, epochs=20, lr=0.3, l2=1e-5, seed=1):
    rng = np.random.default_rng(seed); W = np.zeros((DIM_F, 3)); order = np.arange(len(y))
    for ep in range(epochs):
        rng.shuffle(order); eta = lr / (1 + 0.3 * ep)
        for k in order:
            ix = idx[k]; z = W[ix].sum(0); z -= z.max(); e = np.exp(z); p = e / e.sum(); p[y[k]] -= 1.0
            W[ix] -= eta * (p + l2 * W[ix])
    return W
def pred_lr(W, rows, ff): return [LABELS[int(np.argmax(W[sorted(ff(r["text"]))].sum(0)))] for r in rows]

def train_H(train_rows):
    """Gelerntes Lexikon aus EINFACHEN Saetzen (plain): Polaritaet je Wort = Gewicht einer Wort-Logreg; danach feste Operatoren."""
    plain = [r for r in train_rows if r["construct"] == "plain"]
    idx, y = tomat(plain, lambda t: {0} | {h("u:" + x) for x in toks(t)})
    W = train_lr(idx, y, epochs=15); return W
def pred_H(W, rows):
    out = []
    for r in rows:
        t = toks(r["text"]); raw = r["text"].strip()
        def wp(x):
            sc = W[h("u:" + x)] - W[h("u:" + x)].mean(); k = int(np.argmax(sc))
            return (1 if LABELS[k] == "pos" else -1 if LABELS[k] == "neg" else 0) if abs(sc[k]) > 0.3 else 0
        last_s = [x for x in re.split(r"(?<=[.!])\s+", raw) if x][-1]
        if last_s != raw: t = toks(last_s)   # Operator 'letzter Satz = Fokus' (Distraktor-Satz davor)
        pol = [(i, wp(x)) for i, x in enumerate(t)]; pol = [(i, p) for i, p in pol if p]
        adj = []
        for i, p in pol:
            if i > 0 and t[i - 1] in {"not", "nicht", "never", "nie"}: p = -1 if p == 1 else 0
            adj.append((i, p))
        neg_scope = any(x in t for x in ["think", "glaube"]) and ("don" in t or "nicht" in t)
        if raw.endswith("?"): out.append("neu"); continue
        if neg_scope and adj: p = -1 if adj[-1][1] == 1 else 0; out.append("neg" if p < 0 else "neu"); continue
        if any(x in t for x in ["but", "aber", "although", "obwohl"]) and adj:
            p = adj[-1][1]; out.append("pos" if p > 0 else "neg" if p < 0 else "neu"); continue
        s = sum(p for _, p in adj); out.append("pos" if s > 0 else "neg" if s < 0 else "neu")
    return out

def metrics(y, p):
    n = len(y); acc = sum(a == b for a, b in zip(y, p)) / n if n else 0.0; f1s = []
    for l in LABELS:
        tp = sum(a == l and b == l for a, b in zip(y, p)); fp = sum(a != l and b == l for a, b in zip(y, p)); fn = sum(a == l and b != l for a, b in zip(y, p))
        pr = tp / (tp + fp) if tp + fp else 0.0; rc = tp / (tp + fn) if tp + fn else 0.0; f1s.append(2 * pr * rc / (pr + rc) if pr + rc else 0.0)
    z = 1.96; c = (acc + z * z / (2 * n)) / (1 + z * z / n); hw = z * math.sqrt(acc * (1 - acc) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return {"n": n, "acc": round(acc, 3), "macro_f1": round(sum(f1s) / 3, 3), "acc_ci95": [round(max(0, c - hw), 3), round(min(1, c + hw), 3)]}

def run(seed):
    d = gen(seed); maj = max(LABELS, key=lambda l: sum(r["label"] == l for r in d["train"]))
    I_tr, y_tr = tomat(d["train"], feats_word); I_trc, _ = tomat(d["train"], feats_char); I_trh, _ = tomat(d["train"], lambda t: feats_char(t, True))
    # Hyperparameter nur auf Validation: kleines Raster fuer E
    best = max(((lr, ep) for lr in (0.1, 0.3) for ep in (10, 20)), key=lambda g: metrics([r["label"] for r in d["val"]], pred_lr(train_lr(I_tr, y_tr, g[1], g[0], seed=seed), d["val"], feats_word))["macro_f1"])
    WE = train_lr(I_tr, y_tr, best[1], best[0], seed=seed); WF = train_lr(I_trc, y_tr, best[1], best[0], seed=seed); WG = train_lr(I_trh, y_tr, best[1], best[0], seed=seed); WH = train_H(d["train"])
    arms = {"A_majority": lambda rows: [maj] * len(rows), "B_rule_lex": lambda rows: [rule_B(r["text"]) for r in rows], "C_rule_neg": lambda rows: [rule_C(r["text"]) for r in rows],
            "D_rule_spec_ORACLE": lambda rows: [rule_D(r["text"]) for r in rows], "E_logreg_word": lambda rows: pred_lr(WE, rows, feats_word),
            "F_logreg_char": lambda rows: pred_lr(WF, rows, feats_char), "G_hybrid": lambda rows: pred_lr(WG, rows, lambda t: feats_char(t, True)), "H_lexicon_plus_operators": lambda rows: pred_H(WH, rows)}
    res = {"hyper_val": {"lr": best[0], "epochs": best[1]}}
    for name, rows in d.items():
        if name == "train": continue
        assert len(rows) >= 48, f"set {name} too small: {len(rows)}"   # Schutz gegen das n=2-Verhungern (Labelzyklus)
        y = [r["label"] for r in rows]; res[name] = {a: metrics(y, f(rows)) for a, f in arms.items()}
    return res, d

if __name__ == "__main__":
    t0 = time.process_time(); allr = {}; hashes = {}
    for s in (1, 2, 3):
        r, d = run(s); allr[f"seed{s}"] = r
        hashes[f"seed{s}"] = {k: sha(("\n".join(json.dumps(x, sort_keys=True, ensure_ascii=False) for x in v)).encode()) for k, v in d.items()}
    rep = {"script_sha256": sha(open(__file__, "rb").read()), "synthetic_only": True, "seeds": [1, 2, 3], "data_sha256": hashes, "results": allr,
           "resources": {"cpu_seconds": round(time.process_time() - t0, 1), "peak_rss_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1), "threads": 1}}
    print(json.dumps(rep, indent=1, ensure_ascii=False, sort_keys=True))
