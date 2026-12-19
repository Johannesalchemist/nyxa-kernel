#!/usr/bin/env python3
"""LS CPU-Pilot (Dev/Sandbox, lokal, Stdlib, synthetisch). Slot Nano02 Sentiment (+Sprachpfad Nano05 ueber Abstention bei unbekannter Sprache).
Arme: A lexikalische Baseline (nano02 rule_predict, plain), A2 negationsbewusste Regel (nano02 rule_neg), B Logreg mit Datenaugmentation (nano02_v2-Pipeline),
C LS-Operatorrepraesentation mit echtem Parser (ls_parser), D Oracle (Gold-LS -> View, OBERE SCHRANKE, getrennt). Versiegelter Satz: neue Negationswoerter, Doppelnegation,
Litotes, neue Templates, Mehrsprachigkeit (ES/FR: Abstention erwartet). Labels per Konstruktion (Konvention, keine Realweltleistung)."""
import json, os, random, sys, time, resource, hashlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "../../integration/app-factory/nano02"))
import nano02 as n, nano02_v2 as v2, ls_parser as P, ls_contract as C
NOUN = {"en": ["report", "meal", "tool", "lecture"], "de": ["Bericht", "Essen", "Werkzeug", "Vortrag"], "es": ["informe", "comida"], "fr": ["rapport", "repas"]}
NEW_FAM = {"en": ["Frankly, the {n} was {a}.", "Everyone felt the {n} was {a}."], "de": ["Ehrlich, der {n} war {a}.", "Alle fanden, der {n} war {a}."]}
NEW_NEGATOR = {"en": ["hardly", "barely"], "de": ["kaum", "keineswegs"]}
ES_FR = {"es": ["El {n} fue {a}.", "bueno malo".split(), "bueno", "malo"], "fr": ["Le {n} etait {a}.", None, "bon", "mauvais"]}
OLD = {"en": {"pos": "great excellent wonderful fantastic lovely impressive superb splendid brilliant", "neg": "terrible awful horrible disappointing poor useless dreadful abysmal", "neu": "red large new wooden round heavy blue small old"},
       "de": {"pos": "großartig ausgezeichnet wunderbar fantastisch toll beeindruckend erstklassig hervorragend", "neg": "schrecklich furchtbar enttäuschend schlecht nutzlos mies katastrophal miserabel", "neu": "rot groß neu hölzern rund schwer blau klein alt"}}
OLD = {l: {p: set(w.split()) for p, w in d.items()} for l, d in OLD.items()}   # fixed v0.1 word lists: the v0.2 parser lexicon grew, the sealed set must not drift
def lab_neg(lex, depth):        # same construction convention as nano02/ls_parser.sentiment_view, computed independently here from (lexical polarity, depth)
    return lex if lex == "neu" or depth % 2 == 0 else ("neg" if lex == "pos" else "neu")
def sealed(seed=20261210):
    rng = random.Random(seed); rows = []
    def add(cat, lang, text, lex, depth, expect_abstain=False): rows.append({"cat": cat, "lang": lang, "text": text, "label": lab_neg(lex, depth), "lex": lex, "depth": depth, "abstain_expected": expect_abstain})
    for lang in ("en", "de"):
        P_, N_, U_ = OLD[lang]["pos"], OLD[lang]["neg"], OLD[lang]["neu"]
        for _ in range(60):
            nn, a, lex = rng.choice(NOUN[lang]), None, rng.choice(["pos", "neg", "neu"]); a = rng.choice(sorted({"pos": P_, "neg": N_, "neu": U_}[lex]))
            fam = rng.choice(NEW_FAM[lang]); neg = rng.choice(NEW_NEGATOR[lang])
            add("new_negator", lang, fam.format(n=nn, a=f"{neg} {a}"), lex, 1)
            add("new_template_plain", lang, fam.format(n=nn, a=a), lex, 0)
        dn = {"en": "never not", "de": "nie nicht"}[lang]
        for _ in range(50):
            lex = rng.choice(["pos", "neg"]); a = rng.choice(sorted({"pos": P_, "neg": N_}[lex])); add("double_negation", lang, rng.choice(NEW_FAM[lang]).format(n=rng.choice(NOUN[lang]), a=f"{dn} {a}"), lex, 2)
        for anti, base in P.ANTONYM[lang].items():
            for _ in range(10): add("litotes_prefix", lang, rng.choice(NEW_FAM[lang]).format(n=rng.choice(NOUN[lang]), a=anti), "pos", 1)
        for _ in range(40):   # negation must not flip sentiment of neutral words ("not red")
            a = rng.choice(sorted(U_)); add("neg_on_neutral", lang, rng.choice(NEW_FAM[lang]).format(n=rng.choice(NOUN[lang]), a=("not " if lang == "en" else "nicht ") + a), "neu", 1)
    for lang, (t, _, pos, neg) in ES_FR.items():
        for _ in range(30): lex = rng.choice(["pos", "neg"]); add("unknown_language", lang, t.format(n=rng.choice(NOUN[lang]), a=pos if lex == "pos" else neg), lex, 0, True)
    seen = set(); out = []
    for r in rows:
        if r["text"] not in seen: seen.add(r["text"]); out.append(r)
    return out
def augment(rows, seed):
    rng = random.Random(seed); aug = []
    for lang in ("en", "de"):
        for fam in n.FAMILIES[lang]:
            for _ in range(15):
                lex = rng.choice(["pos", "neg"]); a = rng.choice({"pos": n.POS, "neg": n.NEG}[lex][lang]); nn = rng.choice(n.NOUNS[lang])
                txt = fam.format(n=nn, a=("not " if lang == "en" else "nicht ") + a); aug.append({"text": txt, "label": lab_neg(lex, 1), "lang": lang})
    return rows + aug
def evalarm(name, fn, S):
    t = time.time(); preds = [fn(r["text"]) for r in S]; w = time.time() - t
    ans = [(r, p) for r, p in zip(S, preds) if p is not None]
    out = {"arm": name, "n": len(S), "answered": len(ans), "coverage": round(len(ans) / len(S), 3), "eval_s": round(w, 3),
           "macro_f1_answered": round(n.metrics([r["label"] for r, _ in ans], [p for _, p in ans])["macro_f1"], 4) if ans else None,
           "strict_acc_abstain_wrong": round(sum(p == r["label"] for r, p in ans) / len(S), 4), "by_cat": {}}
    for c in sorted({r["cat"] for r in S}):
        sub = [(r, p) for r, p in zip(S, preds) if r["cat"] == c]; a = [(r, p) for r, p in sub if p is not None]
        out["by_cat"][c] = {"n": len(sub), "abstained": len(sub) - len(a), "acc_answered": round(sum(p == r["label"] for r, p in a) / len(a), 3) if a else None}
    return out
def main():
    S = sealed(); seal = hashlib.sha256(json.dumps(S, sort_keys=True, ensure_ascii=False).encode()).hexdigest(); res = {"sealed_n": len(S), "sealed_sha256": seal, "arms": []}
    ls = lambda t: (lambda d_r: P.sentiment_view(d_r[0]) if d_r[0] and not C.validate(d_r[0]) else None)(P.parse(t))
    res["arms"] += [evalarm("A_lexical_rule", lambda t: n.rule_predict(t, False), S), evalarm("A2_rule_neg", lambda t: n.rule_predict(t, True), S), evalarm("C_ls_parser", ls, S)]
    gold = {r["text"]: r for r in S}
    def oracle(t):
        r = gold[t]; node = {"op": "prop", "id": "p1", "subject": "e1", "predicate": "x", "pol": r["lex"]}
        for _ in range(r["depth"]): node = {"op": "not", "scope": "predicate", "degree": "full", "time": "unspecified", "arg": node}
        return P.sentiment_view({"schema": C.SCHEMA, "entities": [{"id": "e1"}], "uncertainty": 0.0, "provenance": {"source": "oracle"}, "root": node})
    res["oracle_D_upper_bound_not_comparable"] = evalarm("D_oracle", oracle, S)
    for seed in (1, 2, 3):
        d = v2.gen(seed); tr = augment(d["train"], seed); t0 = time.time(); W = v2.train(tr, seed, False, 6, 0.2, 1e-5); tt = time.time() - t0
        r = evalarm(f"B_logreg_aug_seed{seed}", lambda t: v2.pred(W, t, False), S); r["train_s"] = round(tt, 2); r["train_rows"] = len(tr); res["arms"].append(r)
    res["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1); res["labels_by"] = "construction convention (not real-world truth)"
    print(json.dumps(res, indent=1, ensure_ascii=False))
if __name__ == "__main__": main()
