#!/usr/bin/env python3
"""nano.02 v6: Seeds 21-23, siehe PREREG-NANO02-V6.md. Aenderung ggue. v5 (aus dem v5-Posthoc-Audit, Klassenprior-Shortcut): JEDE Nomenklasse traegt BEIDE Adjektive ihrer Achse (Antonympaar) in Training und Test -> Label = XOR(Klasse, Adjektiv); weder Klasse noch Adjektiv allein sagt das Label voraus. Ungesehene Adjektive (F3b/c) = Synonyme der Trainingsadjektive (KB_SYN, autorenseitig)."""
import random
import nano02_v3 as v3
from nano02_v4_gen import sent, subj, word, opp, noun_token, cap, DEGREE, PRON, TRAIN_FAMS, LABELS, N_GENERIC
NEW_POS = {"en": ["marvelous", "terrific", "dazzling", "first-rate"], "de": ["prachtvoll", "traumhaft", "famos", "bestens"]}
NEW_NEG = {"en": ["ghastly", "wretched", "dismal", "atrocious"], "de": ["grauenvoll", "erbärmlich", "trostlos", "mangelhaft"]}
for L in ("en", "de"):
    for w in NEW_POS[L] + NEW_NEG[L]: assert all(w not in v3.SEEN[p][L] + v3.UNSEEN[p][L] for p in v3.SEEN)
N5 = {"train": {"en": ["service", "movie", "coffee", "evening"], "de": [("der", "Service"), ("der", "Film"), ("die", "Reise"), ("das", "Essen")]},
      "val": {"en": ["plan"], "de": [("der", "Plan"), ("die", "Planung")]},
      "test": {"en": ["tour", "dinner", "session", "show"], "de": [("die", "Tour"), ("das", "Dinner"), ("die", "Sitzung"), ("die", "Show")]}}
# Kontext: Trainingsnomen / Test-Nomen (neu); (Artikel, Nomen) fuer de
CTX_TR = {"TIME": {"en": ["queue", "wait", "commute", "layover"], "de": [("die", "Schlange"), ("die", "Wartezeit"), ("die", "Anfahrt")]},
          "LASTING": {"en": ["battery", "warranty", "lifespan", "contract"], "de": [("der", "Akku"), ("die", "Garantie"), ("die", "Haltbarkeit")]},
          "MACHINE": {"en": ["engine", "fridge", "fan", "drill"], "de": [("der", "Motor"), ("der", "Ventilator"), ("der", "Bohrer")]},
          "LEISURE": {"en": ["concert", "party", "festival", "parade"], "de": [("das", "Konzert"), ("die", "Party"), ("das", "Fest")]}}
CTX_TE = {"TIME": {"en": ["delay", "processing"], "de": [("die", "Verspätung"), ("die", "Bearbeitung")]}, "LASTING": {"en": ["durability", "lease"], "de": [("die", "Laufzeit"), ("die", "Standzeit")]},
          "MACHINE": {"en": ["printer", "dryer"], "de": [("der", "Drucker"), ("der", "Trockner")]}, "LEISURE": {"en": ["match", "gala"], "de": [("das", "Spiel"), ("die", "Gala")]}}
KB_CLASS = {}
for D in (CTX_TR, CTX_TE):
    for cls, per in D.items():
        for L, ns in per.items():
            for n in ns: KB_CLASS[(n if L == "en" else n[1]).lower()] = cls
KB_ANTONYM = {"short": "long", "kurz": "lang", "quiet": "loud", "leise": "laut"}
# autorenseitige Synonym-Relation (KB): ungesehene Adjektive -> Trainingsadjektiv (Polaritaet wird aus dem Trainingsadjektiv abgeleitet)
KB_SYN = {"extended": "long", "brief": "short", "noisy": "loud", "silent": "quiet", "ausgedehnt": "lang", "knapp": "kurz", "geräuschvoll": "laut", "lautlos": "leise"}
CTX_POL = {("long", "TIME"): "neg", ("long", "LASTING"): "pos", ("loud", "MACHINE"): "neg", ("loud", "LEISURE"): "pos", ("lang", "TIME"): "neg", ("lang", "LASTING"): "pos", ("laut", "MACHINE"): "neg", ("laut", "LEISURE"): "pos"}
ADJ_OF = {"TIME": {"en": "long", "de": "lang"}, "LASTING": {"en": "long", "de": "lang"}, "MACHINE": {"en": "loud", "de": "laut"}, "LEISURE": {"en": "loud", "de": "laut"}}
ANT_ADJ = {"en": {"long": "short", "loud": "quiet"}, "de": {"lang": "kurz", "laut": "leise"}}
SYN_ADJ = {"en": {"long": "extended", "short": "brief", "loud": "noisy", "quiet": "silent"}, "de": {"lang": "ausgedehnt", "kurz": "knapp", "laut": "geräuschvoll", "leise": "lautlos"}}
for L in ("en", "de"):
    for w in SYN_ADJ[L].values(): assert all(w not in v3.SEEN[p][L] + v3.UNSEEN[p][L] for p in v3.SEEN) and w not in ADJ_OF.values()
FR_TR = {"en": ["{S} was {a}.", "{S} was {deg} {a}.", "{S} seemed {a}.", "{S} felt {a}.", "{S} is {a}."], "de": ["{S} war {a}.", "{S} war {deg} {a}.", "{S} schien {a}.", "{S} ist {a}.", "{S} wirkte {a}."]}
FR_TE = {"en": ["Honestly, {Sl} was {a}.", "They agreed that {Sl} was {a}.", "In the end {Sl} turned out {a}.", "Sadly {Sl} was {deg} {a}."], "de": ["Ehrlich gesagt war {Sl} {a}.", "Alle fanden, {Sl} sei {a}.", "Am Ende war {Sl} {a}.", "Leider war {Sl} {deg} {a}."]}
def base_adj(adj):
    adj = SYN_ADJ_INV.get(adj, adj); return KB_ANTONYM.get(adj, adj), adj in KB_ANTONYM
SYN_ADJ_INV = {v: k for L in SYN_ADJ for k, v in SYN_ADJ[L].items()}
def ctx_label(adj, noun):
    base, flip = base_adj(adj); p = CTX_POL[(base, KB_CLASS[noun.lower()])]; return {"pos": "neg", "neg": "pos"}[p] if flip else p
def ctx_sent(rng, lang, nn, adj, frames):
    return rng.choice(frames[lang]).format(S=subj(lang, nn), Sl=subj(lang, nn, False), a=adj, deg=rng.choice(["very", "really"] if lang == "en" else ["sehr", "wirklich"]))
def pick_ctx(rng, lang, pool, syn=False):
    """Klasse, Nomen und Adjektiv (Basis ODER Antonym, 50/50) gleichverteilt -> Label = XOR(Klasse, Adjektiv); syn=True: Synonym des gewaehlten Adjektivs (ungesehen)."""
    cls = rng.choice(list(pool)); nn = rng.choice(pool[cls][lang]); adj = ADJ_OF[cls][lang]
    if rng.random() < 0.5: adj = ANT_ADJ[lang][adj]
    if syn: adj = SYN_ADJ[lang][adj]
    return nn, adj
def build_train(rng, n):
    out, seen, tries = [], set(), 0
    while len(out) < n and tries < n * 80:
        tries += 1; lang = rng.choice(["en", "de"])
        if rng.random() < 0.30:
            nn, adj = pick_ctx(rng, lang, CTX_TR); t = ctx_sent(rng, lang, nn, adj, FR_TR); lab = ctx_label(adj, noun_token(lang, nn) if lang == "de" else nn)
        else:
            r = sent(rng, lang, rng.choice(TRAIN_FAMS), rng.choice(LABELS), N5["train"])
            if r is None: continue
            t, lab = r
        if t in seen: continue
        seen.add(t); out.append({"text": t, "label": lab, "lang": lang})
    return out
def A5(rng, lang, p, unseen=False): return rng.choice((NEW_POS if p == "pos" else NEW_NEG)[lang]) if unseen and p != "neu" else word(rng, lang, p, False)
FAMILIES = ["F0_control_new_nouns", "F1_concession_reordered", "F2_stacked_negation_interjection", "F3a_context_unseen_nouns", "F3b_context_unseen_adjectives_synonym", "F3c_context_both_unseen", "F4_unseen_contrast_cue_floor", "F6_unseen_lexicon_floor"]
def build_family(rng, fam, n, exclude):
    out, seen, tries = [], set(exclude), 0; nouns = N5["test"]
    while len(out) < n and tries < n * 100:
        tries += 1; lang = rng.choice(["en", "de"]); lab = rng.choice(LABELS); r = None; cop = "was" if lang == "en" else "war"
        if fam == "F0_control_new_nouns": r = sent(rng, lang, rng.choice(TRAIN_FAMS), lab, nouns)
        elif fam == "F1_concession_reordered":
            n_ = rng.choice(nouns[lang]); S = subj(lang, n_); pr = "it" if lang == "en" else PRON[n_[0]]; a2 = opp(rng, lab)
            r = ((f"{S} {cop} {word(rng, lang, lab)}, although it was {word(rng, lang, a2)}." if lang == "en" else f"{S} {cop} {word(rng, lang, lab)}, obwohl {pr} {word(rng, lang, a2)} war."), lab)
        elif fam == "F2_stacked_negation_interjection":
            if lab == "pos": continue
            n_ = rng.choice(nouns[lang]); S = subj(lang, n_); neg = rng.choice(["not", "never"] if lang == "en" else ["nicht", "nie"]); inter = rng.choice(["honestly", "really"] if lang == "en" else ["ehrlich", "wirklich"])
            r = (f"{S} {cop} {neg}, {inter}, {rng.choice(DEGREE[lang])} {word(rng, lang, 'pos' if lab == 'neg' else 'neg')}.", lab)
        elif fam.startswith("F3"):
            c = fam[2]
            if c == "a": nn, adj = pick_ctx(rng, lang, CTX_TE)
            elif c == "b": nn, adj = pick_ctx(rng, lang, CTX_TR, syn=True)
            else: nn, adj = pick_ctx(rng, lang, CTX_TE, syn=True)
            r = (ctx_sent(rng, lang, nn, adj, FR_TE), ctx_label(adj, noun_token(lang, nn) if lang == "de" else nn))
        elif fam == "F4_unseen_contrast_cue_floor":
            n_ = rng.choice(nouns[lang]); S = subj(lang, n_); cue = rng.choice(["though", "whereas"] if lang == "en" else ["wenngleich", "während"])
            r = (f"{S} {cop} {word(rng, lang, opp(rng, lab))}, {cue} it {cop} {word(rng, lang, lab)}." if lang == "en" else f"{S} {cop} {word(rng, lang, opp(rng, lab))}, {cue} {PRON[n_[0]]} {word(rng, lang, lab)} {cop}.", lab)
        elif fam == "F6_unseen_lexicon_floor":
            n_ = rng.choice(nouns[lang]); S = subj(lang, n_)
            if lab == "neu": continue
            r = (f"{S} {cop} {A5(rng, lang, lab, True)}.", lab)
        if r is None: continue
        t, l = r
        if t in seen: continue
        seen.add(t); out.append({"text": t, "label": l, "lang": lang, "family": fam})
    return out
def generate(seed, n_train=3000, n_val=300, n_fam=300):
    rng = random.Random(seed); d = {"train": build_train(rng, n_train)}; used = {r["text"] for r in d["train"]}; vr = random.Random(seed + 7); val = []; seen = set(used)
    while len(val) < n_val:
        lang = vr.choice(["en", "de"]); r = sent(vr, lang, vr.choice(TRAIN_FAMS), vr.choice(LABELS), N5["val"])
        if r and r[0] not in seen: seen.add(r[0]); val.append({"text": r[0], "label": r[1], "lang": lang})
    d["val"] = val; used |= seen
    for fam in FAMILIES: d[fam] = build_family(random.Random(seed * 1000 + FAMILIES.index(fam)), fam, n_fam, used); used |= {r["text"] for r in d[fam]}
    return d
if __name__ == "__main__":
    d = generate(11)
    for k, v in d.items(): print(k, len(v), [(r["text"], r["label"]) for r in v[:2]])
