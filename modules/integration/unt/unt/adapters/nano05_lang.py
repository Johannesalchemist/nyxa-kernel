"""UNT-01 Adapter Nano.05 (language-ID): NEUES kleines Trainingsprogramm (kein vorhandenes gefunden, siehe REUSE-MATRIX). Zeichen-N-Gramm-Profile (stdlib), 5 Sprachen (en, de, fr, es, it).
Daten: vollstaendig SYNTHETISCH (handgeschriebene Wortlisten, zufaellig zu Saetzen kombiniert); Holdout nutzt DISJUNKTE Woerter → misst Transfer ueber Vokabular, nicht reale Sprachvielfalt. Baseline: Funktionswort-Regel.
Aussagekraft begrenzt: kein echtes Korpus, Autor-Holdout (nicht unabhaengig). Entwicklungsnachweis."""
import math, random, time
from collections import Counter
from .. import datasets, evaluation
from ..contracts import sha
LANGS = ["en", "de", "fr", "es", "it"]
TRAIN_W = {"en": "the house water green people always before there which because under between small great morning garden window mother father city".split(),
           "de": "der haus wasser gruen leute immer bevor dort welche weil unter zwischen klein gross morgen garten fenster mutter vater stadt".split(),
           "fr": "la maison eau vert gens toujours avant la lequel parce sous entre petit grand matin jardin fenetre mere pere ville".split(),
           "es": "la casa agua verde gente siempre antes alli cual porque bajo entre pequeno grande manana jardin ventana madre padre ciudad".split(),
           "it": "la casa acqua verde gente sempre prima li quale perche sotto tra piccolo grande mattina giardino finestra madre padre citta".split()}
HOLD_W = {"en": "yesterday mountain butterfly although through neighbour thousand reading country winter silver breakfast between wonder".split(),
          "de": "gestern berg schmetterling obwohl durch nachbar tausend lesen land winter silber fruehstueck zwischen wunder".split(),
          "fr": "hier montagne papillon bien que par voisin mille lire pays hiver argent petit dejeuner entre merveille".split(),
          "es": "ayer montana mariposa aunque por vecino mil leer pais invierno plata desayuno entre maravilla".split(),
          "it": "ieri montagna farfalla sebbene per vicino mille leggere paese inverno argento colazione tra meraviglia".split()}
FUNC = {"en": {"the", "and", "of", "is"}, "de": {"der", "und", "ist", "das"}, "fr": {"le", "et", "est", "les"}, "es": {"el", "y", "es", "los"}, "it": {"il", "e", "che", "gli"}}
FW = {"en": "the and of is a to".split(), "de": "der und ist das ein zu".split(), "fr": "le et est les un de".split(), "es": "el y es los un de".split(), "it": "il e che gli un di".split()}
def gen(seed, words, n, lo=3, hi=8, func=True):
    r = random.Random(seed); out = []
    for _ in range(n):
        l = r.choice(LANGS); k = r.randint(lo, hi); toks = [r.choice(words[l]) if (not func or r.random() < .6) else r.choice(FW[l]) for _ in range(k)]; out.append({"text": " ".join(toks), "label": l})
    return out
def grams(t, n=(1, 2, 3)):
    t = f" {t.lower()} "; return [t[i:i + k] for k in n for i in range(len(t) - k + 1)]
def fit(rows):
    C = {l: Counter() for l in LANGS}
    for x in rows: C[x["label"]].update(grams(x["text"]))
    V = len({g for c in C.values() for g in c}); M = {}
    for l, c in C.items(): tot = sum(c.values()); M[l] = {"tot": tot, "V": V, "c": dict(c)}
    return M
def scores(M, t):
    g = grams(t); return {l: sum(math.log((m["c"].get(x, 0) + 0.5) / (m["tot"] + 0.5 * m["V"])) for x in g) / max(1, len(g)) for l, m in M.items()}
def predict(M, t, margin=0.0):
    s = sorted(scores(M, t).items(), key=lambda kv: -kv[1]); return (s[0][0], s[0][1] - s[1][1]) if s[0][1] - s[1][1] >= margin else (None, s[0][1] - s[1][1])
def rule(t):
    tk = set(t.lower().split()); sc = {l: len(tk & FUNC[l]) for l in LANGS}; b = max(sc.values()); w = [l for l in LANGS if sc[l] == b]; return w[0] if b > 0 and len(w) == 1 else None
def gates(job):
    G = [{"id": "holdout_acc_unseen_vocab", "class": "holdout_generalization", "kind": "min", "metric": "acc.holdout_unseen_vocab", "threshold": 0.95}, {"id": "holdout_acc_short", "class": "holdout_generalization", "kind": "min", "metric": "acc.holdout_short_1_2_words", "threshold": 0.90},
         {"id": "independent_holdout", "class": "holdout_generalization", "kind": "min", "metric": "independent_holdout", "threshold": 1},
         {"id": "beats_rule_baseline", "class": "baseline", "kind": "beats_baseline", "metric": "acc.holdout_unseen_vocab", "baseline_metric": "rule.acc", "margin": 0.10},
         {"id": "calibration_ece", "class": "calibration", "kind": "max", "metric": "ece", "threshold": 0.10},
         {"id": "abstain_on_gibberish", "class": "robustness", "kind": "min", "metric": "abstain.gibberish", "threshold": 0.80},
         {"id": "no_regression_val", "class": "regression", "kind": "no_regression", "metric": "val_acc", "tolerance": 0.0, "allow_no_predecessor": True},
         {"id": "train_cpu_s", "class": "resources", "kind": "max", "metric": "train_cpu_s", "threshold": 60}, {"id": "pii_findings", "class": "privacy", "kind": "max", "metric": "pii_findings", "threshold": 0},
         {"id": "repro_same_model_sha", "class": "reproducibility", "kind": "min", "metric": "repro_match", "threshold": 1}]
    return evaluation.freeze(G)
SEED_TR, SEED_VA, SEED_HO = 5, 6, 7
def prepare(job):
    tr = gen(SEED_TR, TRAIN_W, 1500); va = gen(SEED_VA, TRAIN_W, 300); seen = {datasets.rec_hash(x) for x in tr}; va = [x for x in va if datasets.rec_hash(x) not in seen]
    seen2 = set(); tr2 = []
    for x in tr:
        h = datasets.rec_hash(x)
        if h not in seen2: seen2.add(h); tr2.append(x)
    seenv = set(); va2 = []
    for x in va:
        h = datasets.rec_hash(x)
        if h not in seenv: seenv.add(h); va2.append(x)
    splits = {"train": tr2, "val": va2}
    return splits, datasets.passport("nano05-synthetic-lang", "v0", splits, "SYNTHETIC", {"generator": "unt/adapters/nano05_lang.py", "sha256": sha(open(__file__, "rb").read()), "seeds": [SEED_TR, SEED_VA, SEED_HO], "note": "handgeschriebene Wortlisten; keine Realtexte"}, True, languages=tuple(LANGS))
def baseline(job, splits): return {"rule.acc": round(sum(rule(x["text"]) == x["label"] for x in gen(SEED_HO, HOLD_W, 600)) / 600, 4)}
def train(job, splits, ckpt): M = fit(splits["train"]); ckpt("fit", {"model_sha256": sha(M)}); return M
def evaluate(job, M, splits):
    t = time.process_time(); again = fit(splits["train"]); tcpu = time.process_time() - t; m = {"repro_match": 1 if sha(again) == sha(M) else 0, "train_cpu_s": round(tcpu, 3)}
    acc = lambda rows: sum(predict(M, x["text"])[0] == x["label"] for x in rows) / len(rows)
    m["acc.holdout_unseen_vocab"] = round(acc(gen(SEED_HO, HOLD_W, 600)), 4); m["acc.holdout_short_1_2_words"] = round(acc(gen(SEED_HO + 1, HOLD_W, 600, 1, 2, func=False)), 4); m["val_acc"] = round(acc(splits["val"]), 4)
    r = random.Random(9); gib = ["".join(r.choice("xqzjkwvy") for _ in range(r.randint(4, 12))) for _ in range(200)]
    # Abstention-Schwelle (Margin) wird auf den VALIDIERUNGSdaten bestimmt (kleinster Margin, der gueltige Antworten >= 99 % behaelt) und fix auf Holdout/Gibberish angewandt
    vm = sorted(predict(M, x["text"])[1] for x in splits["val"]); thr = vm[int(0.01 * len(vm))]; m["margin_thr_from_val"] = round(thr, 4)
    m["abstain.gibberish"] = round(sum(predict(M, g, thr)[0] is None for g in gib) / len(gib), 4); m["independent_holdout"] = 0
    m["pii_findings"] = sum(1 for v in splits.values() for x in v for t in datasets.rec_strings(x) for _, rx in datasets.PII if rx.search(t)); return m
