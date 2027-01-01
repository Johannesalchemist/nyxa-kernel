#!/usr/bin/env python3
"""Nano05 Language-ID: CPU-Training (Stdlib, Dev/Sandbox, lokal, synthetisch). Zeichen-1..3-Gramm Multinomial-Naive-Bayes mit persistierten Gewichten (JSON + sha256).
Minimaler LS-Teacher (Kandidatenproduzent, KEINE Autoritaet, keine automatische Promotion): erzeugt Lehrbeispiele UND Gegenbeispiele (minimale Paare mit Fremdwoertern),
jedes Kandidat wird von einem UNABHAENGIGEN Pruefer (Vokabular-Zugehoerigkeit, anderer Code als der Generator) bestaetigt oder verworfen. Labels per Konstruktion; keine Realweltleistung.
Arme: A Stopwort-Regel (lexikalisch, wie ls_parser._lang), B NB ohne Teacher-Gegenbeispiele, C NB mit Teacher-Gegenbeispielen (gleiches Datenbudget). Abstention bei geringer Marge."""
import json, math, random, hashlib, sys, time, resource, os
LANGS = ["en", "de", "es", "fr"]
V = {"en": "the a of and to in is was great good service movie report meal tool lecture people said that with for because always never really often small large house city friend time water morning".split(),
     "de": "der die das und zu in ist war gut toll Service Film Bericht Essen Werkzeug Vortrag Leute sagte dass mit für weil immer nie wirklich oft klein groß Haus Stadt Freund Zeit Wasser Morgen".split(),
     "es": "el la los de y a en es fue muy bueno malo servicio película informe comida herramienta gente dijo que con para porque siempre nunca realmente pequeño grande casa ciudad amigo tiempo agua mañana".split(),
     "fr": "le la les de et à en est était très bon mauvais service film rapport repas outil gens dit que avec pour parce toujours jamais vraiment petit grand maison ville ami temps eau matin".split()}
V = {l: [w.lower() for w in ws] for l, ws in V.items()}
FAM_TRAIN = ["{a} {b} {c}", "{a} {b} {c} {d}", "{b} {a} {c} {d} {e}"]; FAM_HOLD = ["{e} {d} {a}", "{c} {a} {b} {d} {e} {a}"]       # families disjoint between train and holdout
def sample(rng, lang, fam, vocab=None, foreign=0):
    ws = [rng.choice(vocab or V[lang]) for _ in range(6)]
    if foreign: 
        other = rng.choice([x for x in LANGS if x != lang]); ws[rng.randrange(len(ws))] = rng.choice(V[other])      # counter-example: ONE foreign word, majority language unchanged
    return fam.format(**dict(zip("abcde", ws[:5]))).strip()
def teacher(seed, n, with_counter):
    rng = random.Random(seed); out = []
    for i in range(n):
        lang = LANGS[i % 4]; fam = rng.choice(FAM_TRAIN)
        out.append({"text": sample(rng, lang, fam), "lang": lang, "kind": "example"})
        if with_counter and i % 3 == 0: out.append({"text": sample(rng, lang, fam, foreign=1), "lang": lang, "kind": "counter"})
    return out
def checker(c):
    """Independent validation (different code path): majority of words must belong to the claimed language's vocabulary."""
    ws = c["text"].lower().split(); hit = {l: sum(w in V[l] for w in ws) for l in LANGS}
    return max(hit, key=hit.get) == c["lang"] and hit[c["lang"]] > len(ws) / 2
def grams(t):
    t = f" {t.lower()} "; return [t[i:i + n] for n in (1, 2, 3) for i in range(len(t) - n + 1)]
def train(rows, alpha=0.5):
    cnt = {l: {} for l in LANGS}; tot = {l: 0 for l in LANGS}
    for r in rows:
        for g in grams(r["text"]): cnt[r["lang"]][g] = cnt[r["lang"]].get(g, 0) + 1; tot[r["lang"]] += 1
    vocab = sorted({g for l in LANGS for g in cnt[l]}); logp = {l: {g: math.log((cnt[l].get(g, 0) + alpha) / (tot[l] + alpha * (len(vocab) + 1))) for g in vocab} for l in LANGS}
    unk = {l: math.log(alpha / (tot[l] + alpha * (len(vocab) + 1))) for l in LANGS}
    return {"schema": "nyxa-nano05-nb-v0.1", "langs": LANGS, "alpha": alpha, "logp": logp, "unk": unk, "n_train": len(rows)}
def predict(M, text, margin=0.0):
    sc = {l: sum(M["logp"][l].get(g, M["unk"][l]) for g in grams(text)) for l in M["langs"]}; b = sorted(sc, key=sc.get, reverse=True)
    return b[0] if (sc[b[0]] - sc[b[1]]) >= margin * max(1, len(text)) else None            # abstain on a thin margin (normalised by length)
STOP = {"en": set("the a of and to in is was with that for".split()), "de": set("der die das und zu in ist war mit dass für".split()), "es": set("el la los de y a en es fue con que para".split()), "fr": set("le la les de et à en est était avec que pour".split())}
def rule(text):
    ws = text.lower().split(); sc = {l: sum(w in STOP[l] for w in ws) for l in LANGS}; b = sorted(sc, key=sc.get, reverse=True)
    return b[0] if sc[b[0]] > sc[b[1]] else None
def holdouts(seed=20261210, n=200):
    rng = random.Random(seed); H = {"unseen_templates": [], "short_2_3_words": [], "foreign_word": [], "unseen_words_charlevel": []}
    UNSEEN = {"en": "reasonable wonderful thoughtful perfectly".split(), "de": "vernünftig wunderbar nachdenklich vollkommen".split(), "es": "razonable maravilloso pensativo perfectamente".split(), "fr": "raisonnable merveilleux réfléchi parfaitement".split()}
    for i in range(n):
        l = LANGS[i % 4]
        H["unseen_templates"].append({"text": sample(rng, l, rng.choice(FAM_HOLD)), "lang": l})
        H["short_2_3_words"].append({"text": " ".join(rng.choice(V[l]) for _ in range(rng.choice([2, 3]))), "lang": l})
        H["foreign_word"].append({"text": sample(rng, l, rng.choice(FAM_HOLD), foreign=1), "lang": l})
        H["unseen_words_charlevel"].append({"text": " ".join(rng.choice(UNSEEN[l]) for _ in range(3)), "lang": l})
    return H
def evaluate(name, fn, H):
    out = {"arm": name, "sets": {}}
    for k, rows in H.items():
        t = time.time(); p = [fn(r["text"]) for r in rows]; ans = [(r, q) for r, q in zip(rows, p) if q is not None]
        out["sets"][k] = {"n": len(rows), "coverage": round(len(ans) / len(rows), 3), "acc_answered": round(sum(q == r["lang"] for r, q in ans) / max(1, len(ans)), 3), "strict_acc": round(sum(q == r["lang"] for r, q in ans) / len(rows), 3), "eval_ms": round((time.time() - t) * 1000, 1)}
    return out
def main():
    here = os.path.dirname(os.path.abspath(__file__)); H = holdouts(); hsha = hashlib.sha256(json.dumps(H, sort_keys=True, ensure_ascii=False).encode()).hexdigest(); res = {"holdout_sha256": hsha, "arms": [evaluate("A_stopword_rule", rule, H)]}; art = {}
    for seed in (1, 2, 3):
        for name, counter in (("B_nb_no_counter", False), ("C_nb_teacher_counter", True)):
            cand = teacher(seed, 1500 if not counter else 1200, counter); ok = [c for c in cand if checker(c)]; rej = len(cand) - len(ok)
            rows = ok[:1500]; t = time.time(); M = train(rows); tt = time.time() - t                      # equal data budget: both arms capped at 1500 accepted rows
            r = evaluate(f"{name}_seed{seed}", lambda x: predict(M, x), H); r.update({"train_rows": len(rows), "teacher_rejected": rej, "train_s": round(tt, 2), "counter_rows": sum(c["kind"] == "counter" for c in rows)}); res["arms"].append(r)
            if seed == 1:
                blob = json.dumps(M, sort_keys=True, ensure_ascii=False); p = os.path.join(here, f"nano05_{name}_seed1.weights.json"); open(p, "w").write(blob); art[os.path.basename(p)] = {"sha256": hashlib.sha256(blob.encode()).hexdigest(), "bytes": len(blob.encode())}
    res["artifacts"] = art; res["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1); res["labels_by"] = "construction (not real-world)"
    print(json.dumps(res, indent=1, ensure_ascii=False))
if __name__ == "__main__": main()
