"""Echter (regelbasierter) LS-Parser fuer einfache Bewertungssaetze, EN/DE. Kein Oracle, keine Lernparameter. Unbekannte Sprache/Struktur => ABSTENTION.
Erzeugt LS-Dokumente (ls_contract) mit Negation + Scope + Tiefe; sentiment_view() ist die einzige Stelle, die daraus ein Label ableitet."""
import re
import ls_contract as C
LEX = {"en": {"pos": "great excellent wonderful fantastic lovely impressive superb splendid brilliant", "neg": "terrible awful horrible disappointing poor useless dreadful abysmal", "neu": "red large new wooden round heavy blue small old"},
       "de": {"pos": "großartig ausgezeichnet wunderbar fantastisch toll beeindruckend erstklassig hervorragend", "neg": "schrecklich furchtbar enttäuschend schlecht nutzlos mies katastrophal miserabel", "neu": "rot groß neu hölzern rund schwer blau klein alt"}}
LEX = {l: {p: set(w.split()) for p, w in d.items()} for l, d in LEX.items()}
NEGATORS = {"en": {"not", "never", "hardly", "barely", "no"}, "de": {"nicht", "nie", "kaum", "kein", "keineswegs"}}
NEG_PREFIX = {"en": ("un",), "de": ("un",)}      # un+X as lexical negation (litotes): "unimpressive" handled via explicit pairs below
ANTONYM = {"en": {"unimpressive": "impressive", "unlovely": "lovely"}, "de": {"unbeeindruckend": "beeindruckend"}}
TIMEW = {"was": "past", "war": "past", "is": "present", "ist": "present", "will": "future", "wird": "future", "wirkte": "past", "stays": "present", "bleibt": "present"}
QUANT = {"nobody": "none", "niemand": "none", "everyone": "all", "alle": "all", "most": "most", "some": "some"}
def _tok(s): return re.findall(r"\w+", s.lower())
def _lang(toks):
    sc = {l: sum(t in LEX[l][p] for p in LEX[l] for t in toks) + sum(t in NEGATORS[l] for t in toks) for l in LEX}
    stop = {"en": {"the", "was", "is", "overall", "everyone", "said", "that", "turned", "out"}, "de": {"der", "die", "das", "war", "ist", "insgesamt", "alle", "sagten", "dass"}}
    for l in sc: sc[l] += sum(t in stop[l] for t in toks)
    best = max(sc, key=sc.get)
    return best if sc[best] >= 2 and sorted(sc.values())[-1] > sorted(sc.values())[-2] else None
def parse(text, source="ls_parser/0.1"):
    """Returns (doc|None, abstain_reason|None)."""
    toks = _tok(text); lang = _lang(toks)
    if lang is None: return None, "language_unknown"
    depth, anti, pol, qn, tm = 0, False, None, "none", "unspecified"
    for t in toks:
        if t in NEGATORS[lang]: depth += 1
        if t in ANTONYM[lang]: depth += 1; t = ANTONYM[lang][t]
        for p in ("pos", "neg", "neu"):
            if t in LEX[lang][p]: pol = p
        qn = C.QUANTIFIERS[0] if False else QUANT.get(t, qn); tm = TIMEW.get(t, tm)
    if pol is None: return None, "no_known_predicate"
    if depth > 3: return None, "negation_too_deep"
    doc = {"schema": C.SCHEMA, "lang": lang, "entities": [{"id": "e1", "text": "subject"}],
           "props": [{"subject": "e1", "predicate": pol + "_pred", "polarity_lexical": pol, "negation": depth, "negation_scope": "predicate" if depth else None,
                      "quantifier": qn, "time": tm, "uncertainty": 0.0 if lang and depth <= 2 else 0.3, "provenance": {"source": source, "text_sha256": C.sha(text)}}]}
    if not depth: doc["props"][0].pop("negation_scope")
    return doc, None
def sentiment_view(doc):
    """Documented, replaceable VIEW: pos/neg/neu from lexical polarity + negation depth. Convention (Konstruktion, wie nano02): odd negation of pos -> neg;
    odd negation of neg -> neu (not bad); even depth keeps the lexical polarity; neu stays neu."""
    p = doc["props"][0]; pol, n = p["polarity_lexical"], p.get("negation", 0)
    if pol == "neu": return "neu"
    if n % 2 == 0: return pol
    return "neg" if pol == "pos" else "neu"
