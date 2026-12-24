#!/usr/bin/env python3
"""nano.02 v4: Generator mit VORAB FESTGELEGTEN Holdout-Familien (PREREG-NANO02-V4.md). Synthetisch, DE/EN. Keine Optimierung auf Testdaten.
Konventionen (wie v3): not+pos->neg ; not+neg->neu ; never wie not ; Grad-/Abschwaecher erhalten Polaritaet ; 'X but Y' -> Y ; Konzessiv (although/obwohl) -> Hauptsatz ;
Distraktorsatz davor zaehlt nicht (letzter Satz) ; Frage -> neu ; 'don't think'/'glaube nicht' -> Negation reicht ueber den Inhalt.
Kontextabhaengige Adjektive (KB): long/lang: Zeit-Nomen -> neg, Dauer-Nomen -> pos ; loud/laut: Maschine -> neg, Freizeit -> pos ; short/kurz und quiet/leise = Antonyme (Polaritaet umgekehrt)."""
import random, re
import nano02_v3 as v3
LABELS = ["neg", "neu", "pos"]
SEEN, UNSEEN = v3.SEEN, v3.UNSEEN
# Nomen mit Artikel (nominativ); Klassen nur fuer Kontextnomen
N_GENERIC = {"train": {"en": ["service", "movie", "coffee", "evening"], "de": [("der", "Service"), ("der", "Film"), ("die", "Reise"), ("das", "Essen")]},
             "val": {"en": ["plan"], "de": [("der", "Plan"), ("die", "Planung")]},
             "test": {"en": ["trip", "visit", "hotel", "lesson"], "de": [("der", "Urlaub"), ("der", "Besuch"), ("das", "Hotel"), ("der", "Kurs")]}}
KB_CLASS = {  # Nomen -> Klasse (vom Autor gelieferte symbolische Wissensbasis)
    "queue": "TIME", "wait": "TIME", "delivery": "TIME", "Schlange": "TIME", "Wartezeit": "TIME", "Lieferung": "TIME",
    "battery": "LASTING", "warranty": "LASTING", "lifetime": "LASTING", "Akku": "LASTING", "Garantie": "LASTING", "Lebensdauer": "LASTING",
    "engine": "MACHINE", "fridge": "MACHINE", "Motor": "MACHINE", "Kühlschrank": "MACHINE",
    "concert": "LEISURE", "party": "LEISURE", "Konzert": "LEISURE", "Party": "LEISURE"}
KB_ANTONYM = {"short": "long", "kurz": "lang", "quiet": "loud", "leise": "laut"}
CTX_POL = {("long", "TIME"): "neg", ("long", "LASTING"): "pos", ("loud", "MACHINE"): "neg", ("loud", "LEISURE"): "pos", ("lang", "TIME"): "neg", ("lang", "LASTING"): "pos", ("laut", "MACHINE"): "neg", ("laut", "LEISURE"): "pos"}  # nur Generator-Wahrheit
CTX_TRAIN = {"en": [("queue", "long"), ("wait", "long"), ("battery", "long"), ("warranty", "long"), ("engine", "loud"), ("concert", "loud")], "de": [(("die", "Schlange"), "lang"), (("die", "Wartezeit"), "lang"), (("der", "Akku"), "lang"), (("die", "Garantie"), "lang"), (("der", "Motor"), "laut"), (("das", "Konzert"), "laut")]}
CTX_UNSEEN_NOUN = {"en": [("delivery", "long"), ("lifetime", "long"), ("fridge", "loud"), ("party", "loud")], "de": [(("die", "Lieferung"), "lang"), (("die", "Lebensdauer"), "lang"), (("der", "Kühlschrank"), "laut"), (("die", "Party"), "laut")]}
ANT_ADJ = {"en": {"long": "short", "loud": "quiet"}, "de": {"lang": "kurz", "laut": "leise"}}
def ctx_label(adj, noun):
    base = adj; flip = False
    if adj in KB_ANTONYM: base = KB_ANTONYM[adj]; flip = True
    p = CTX_POL[(base, KB_CLASS[noun])]
    return {"pos": "neg", "neg": "pos"}[p] if flip else p
PRON = {"der": "er", "die": "sie", "das": "es"}
DEGREE = {"en": ["very", "really", "extremely", "slightly", "somewhat"], "de": ["sehr", "wirklich", "äußerst", "etwas", "ziemlich"]}
UNSEEN_CUE = {"contrast": {"en": "yet", "de": "doch"}, "negation": {"en": "hardly", "de": "kaum"}}
CTX_FRAMES_TRAIN = {"en": ["{S} was {a}.", "{S} was {deg} {a}."], "de": ["{S} war {a}.", "{S} war {deg} {a}."]}
CTX_FRAMES_TEST = {"en": ["Overall {Sl} was {a}.", "Everyone said {Sl} was {a}.", "Today {Sl} was {deg} {a}.", "Last week {Sl} was {a}."], "de": ["Insgesamt war {Sl} {a}.", "Alle sagten, {Sl} sei {a}.", "Heute war {Sl} {deg} {a}.", "Letzte Woche war {Sl} {a}."]}
def ctx_sentence(rng, lang, nn, adj, frames):
    f = rng.choice(frames[lang]); return f.format(S=subj(lang, nn), Sl=subj(lang, nn, False), a=adj, deg=rng.choice(["very", "really"] if lang == "en" else ["sehr", "wirklich"]))
def cap(s): return s[0].upper() + s[1:]
def subj(lang, n, cap_=True):
    if lang == "en": s = f"the {n}"
    else: s = f"{n[0]} {n[1]}"
    return cap(s) if cap_ else s
def noun_token(lang, n): return n if lang == "en" else n[1]
def word(rng, lang, pol, unseen=False): return rng.choice((UNSEEN if unseen else SEEN)[pol][lang])
def flipn(p): return {"pos": "neg", "neg": "neu", "neu": "neu"}[p]
def opp(rng, p): return rng.choice(["neg"]) if p == "pos" else rng.choice(["pos"]) if p == "neg" else rng.choice(["pos", "neg"])

def sent(rng, lang, fam, lab, nouns, unseen_lex=False):
    n = rng.choice(nouns[lang]); S = subj(lang, n); Sl = subj(lang, n, False); cop = "was" if lang == "en" else "war"
    pr = "it" if lang == "en" else PRON[n[0]]
    A = lambda p: word(rng, lang, p, unseen_lex)
    if fam == "plain": return f"{S} {cop} {A(lab)}.", lab
    if fam in ("neg", "never"):
        if lab == "pos": return f"{S} {cop} {A('pos')}.", "pos"
        cue = {"neg": ("not", "nicht"), "never": ("never", "nie")}[fam][0 if lang == "en" else 1]
        return (f"{S} {cop} {cue} {A('pos' if lab == 'neg' else 'neg')}.", lab) if lab in ("neg", "neu") else None
    if fam == "degree": return f"{S} {cop} {rng.choice(DEGREE[lang])} {A(lab)}.", lab
    if fam == "but":
        a1 = opp(rng, lab); sep = "but" if lang == "en" else "aber"
        return f"{S} {cop} {A(a1)}, {sep} {A(lab)}.", lab
    if fam == "although":
        a1 = opp(rng, lab)
        return (f"Although {Sl} was {A(a1)}, it was {A(lab)}." if lang == "en" else f"Obwohl {Sl} {A(a1)} war, war {pr} {A(lab)}."), lab
    if fam == "scope":
        if lab == "pos": return None
        c = "pos" if lab == "neg" else "neg"
        return (f"I don't think {Sl} was {A(c)}." if lang == "en" else f"Ich glaube nicht, dass {Sl} {A(c)} war."), lab
    if fam == "distr":
        d = rng.choice(["awful", "terrible", "poor"] if lang == "en" else ["schrecklich", "furchtbar", "schlecht"]) if lab != "neg" else rng.choice(["lovely", "great", "wonderful"] if lang == "en" else ["wunderbar", "toll", "großartig"])
        pre = f"The weather was {d}." if lang == "en" else f"Das Wetter war {d}."
        return f"{pre} {S} {cop} {A(lab)}.", lab
    if fam == "question": return (f"Was {Sl} {A(rng.choice(['pos', 'neg']))}?" if lang == "en" else f"War {Sl} {A(rng.choice(['pos', 'neg']))}?"), "neu"
    return None

TRAIN_FAMS = ["plain", "plain", "neg", "never", "degree", "but", "although", "scope", "distr", "question"]
def build_train(rng, n):
    out, seen = [], set(); tries = 0
    nouns = N_GENERIC["train"]
    while len(out) < n and tries < n * 60:
        tries += 1; lang = rng.choice(["en", "de"])
        if rng.random() < 0.15:   # Kontextbeispiele (nur Trainingsnomen, nur long/loud)
            nn, adj = rng.choice(CTX_TRAIN[lang]); noun = noun_token(lang, nn) if lang == "de" else nn
            t = ctx_sentence(rng, lang, nn, adj, CTX_FRAMES_TRAIN); lab = ctx_label(adj, noun)
        else:
            r = sent(rng, lang, rng.choice(TRAIN_FAMS), rng.choice(LABELS), nouns)
            if r is None: continue
            t, lab = r
        if t in seen: continue
        seen.add(t); out.append({"text": t, "label": lab, "lang": lang})
    return out

def build_family(rng, fam, n, exclude=frozenset()):
    out, seen, tries = [], set(exclude), 0
    nouns = N_GENERIC["test"]
    while len(out) < n and tries < n * 80:
        tries += 1; lang = rng.choice(["en", "de"]); lab = rng.choice(LABELS); r = None
        if fam == "F0_control_new_nouns": r = sent(rng, lang, rng.choice(TRAIN_FAMS), lab, nouns)
        elif fam == "F1_concession_reordered":
            n_ = rng.choice(nouns[lang]); S = subj(lang, n_); pr = "it" if lang == "en" else PRON[n_[0]]; cop = "was" if lang == "en" else "war"
            a2 = opp(rng, lab); A = lambda p: word(rng, lang, p)
            r = ((f"{S} {cop} {A(lab)}, although it was {A(a2)}." if lang == "en" else f"{S} {cop} {A(lab)}, obwohl {pr} {A(a2)} war."), lab)
        elif fam == "F2_stacked_negation_degree":
            if lab == "pos": continue
            n_ = rng.choice(nouns[lang]); S = subj(lang, n_); cop = "was" if lang == "en" else "war"; A = lambda p: word(rng, lang, p)
            neg = rng.choice(["not", "never"] if lang == "en" else ["nicht", "nie"]); deg = rng.choice(DEGREE[lang])
            r = (f"{S} {cop} {neg} {deg} {A('pos' if lab == 'neg' else 'neg')}.", lab)
        elif fam.startswith("F3"):
            lang_ = lang; cls = fam[2]
            if cls == "a": nn, adj = rng.choice(CTX_UNSEEN_NOUN[lang])
            elif cls == "b": nn, adj = rng.choice(CTX_TRAIN[lang]); adj = ANT_ADJ[lang][adj]
            else: nn, adj = rng.choice(CTX_UNSEEN_NOUN[lang]); adj = ANT_ADJ[lang][adj]
            noun = noun_token(lang, nn) if lang == "de" else nn
            r = (ctx_sentence(rng, lang, nn, adj, CTX_FRAMES_TEST), ctx_label(adj, noun))
        elif fam == "F4a_unseen_contrast_cue":
            n_ = rng.choice(nouns[lang]); S = subj(lang, n_); cop = "was" if lang == "en" else "war"; A = lambda p: word(rng, lang, p)
            r = (f"{S} {cop} {A(opp(rng, lab))}, {UNSEEN_CUE['contrast'][lang]} {A(lab)}.", lab)
        elif fam == "F4b_unseen_negation_cue":
            if lab == "pos": continue
            n_ = rng.choice(nouns[lang]); S = subj(lang, n_); cop = "was" if lang == "en" else "war"; A = lambda p: word(rng, lang, p)
            r = (f"{S} {cop} {UNSEEN_CUE['negation'][lang]} {A('pos' if lab == 'neg' else 'neg')}.", lab)
        elif fam == "F6_unseen_lexicon":
            r = sent(rng, lang, rng.choice(TRAIN_FAMS), lab, nouns, unseen_lex=True)
        if r is None: continue
        t, l = r
        if t in seen: continue
        seen.add(t); out.append({"text": t, "label": l, "lang": lang, "family": fam})
    return out
FAMILIES = ["F0_control_new_nouns", "F1_concession_reordered", "F2_stacked_negation_degree", "F3a_context_unseen_nouns", "F3b_context_unseen_adjectives_antonym", "F3c_context_both_unseen", "F4a_unseen_contrast_cue", "F4b_unseen_negation_cue", "F6_unseen_lexicon"]
def generate(seed, n_train=3000, n_val=300, n_fam=300):
    rng = random.Random(seed); d = {"train": build_train(rng, n_train)}; used = {r["text"] for r in d["train"]}
    vr = random.Random(seed + 7); val = []; seen = set(used)
    while len(val) < n_val:
        lang = vr.choice(["en", "de"]); r = sent(vr, lang, vr.choice(TRAIN_FAMS), vr.choice(LABELS), N_GENERIC["val"])
        if r and r[0] not in seen: seen.add(r[0]); val.append({"text": r[0], "label": r[1], "lang": lang})
    d["val"] = val; used |= seen
    for fam in FAMILIES:
        d[fam] = build_family(random.Random(seed * 1000 + FAMILIES.index(fam)), fam, n_fam, used); used |= {r["text"] for r in d[fam]}
    return d
if __name__ == "__main__":
    d = generate(1)
    for k, v in d.items(): print(k, len(v), [ (r["text"], r["label"]) for r in v[:2]])
