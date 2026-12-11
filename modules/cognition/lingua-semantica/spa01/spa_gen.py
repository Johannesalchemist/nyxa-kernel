"""SPA-01 generator: sentences (DE/EN) with gold structure (rel, agens, patiens, neg) and token role tags (AG, PA, V, NEG, O)."""
import random
# concept, en, de, gender(de)
NOUNS = [("dog","dog","Hund","m"),("cat","cat","Katze","f"),("fox","fox","Fuchs","m"),("mouse","mouse","Maus","f"),("horse","horse","Pferd","n"),("cow","cow","Kuh","f"),("wolf","wolf","Wolf","m"),("goat","goat","Ziege","f"),
         ("donkey","donkey","Esel","m"),("tiger","tiger","Tiger","m"),("duck","duck","Ente","f"),("sheep","sheep","Schaf","n"),("pig","pig","Schwein","n"),("chicken","chicken","Huhn","n")]
N_TRAIN, N_NEW = NOUNS[:8], NOUNS[8:]
# concept, en 3sg, en pp, en inf, de 3sg, de pp
VERBS = [("chase","chases","chased","chase","jagt","gejagt"),("push","pushes","pushed","push","schiebt","geschoben"),("pull","pulls","pulled","pull","zieht","gezogen"),("carry","carries","carried","carry","trägt","getragen"),
         ("lift","lifts","lifted","lift","hebt","gehoben"),("find","finds","found","find","findet","gefunden"),("hit","hits","hit","hit","trifft","getroffen"),("catch","catches","caught","catch","fängt","gefangen"),("move","moves","moved","move","bewegt","bewegt"),("shove","shoves","shoved","shove","stößt","gestoßen")]
V_TRAIN, V_NEW = VERBS[:4], VERBS[4:]
NEGW = {"not","nicht","never","nie"}   # analyzer-known negators (author lexicon, used only by B2/B3/B5-abstraction as 'function words'; probe negators are NOT here)
# ---- morphological analyzer (given to ALL arms): word form -> (kind, concept)
LEX = {}
for c, en, de, g in NOUNS: LEX[en] = ("N", c); LEX[de.lower()] = ("N", c)
for c, a, b, i, d, e in VERBS:
    for w in (a, b, i): LEX[w] = ("V", c)
    for w in (d, e): LEX[w] = ("V", c)
LEX["bewegt"] = ("V", "move")
def lex(w): return LEX.get(w.lower().strip(".,"))
ART_NOM = {"m": "der", "f": "die", "n": "das"}; ART_ACC = {"m": "den", "f": "die", "n": "das"}; VON = {"m": "vom", "f": "von der", "n": "vom"}; ART_DAT = {"m": "dem", "f": "der", "n": "dem"}
def seg(*parts): return parts
def render(lang, cons, A, P, V):          # A,P noun tuples; V verb tuple; returns [(token, tag)]
    ca, en_a, de_a, ga = A; cp, en_p, de_p, gp = P; out = []; T = lambda s, t="O": [(w, t) for w in s.split()]
    if lang == "en":
        a, p = en_a, en_p; v3, pp, inf = V[1], V[2], V[3]
        if cons == "act": out = T("The") + T(a, "AG") + T(v3, "V") + T("the") + T(p, "PA")
        elif cons == "pas": out = T("The") + T(p, "PA") + T("is") + T(pp, "V") + T("by the") + [(a, "AG")]
        elif cons == "neg_act": out = T("The") + T(a, "AG") + T("does") + T("not", "NEG") + T(inf, "V") + T("the") + T(p, "PA")
        elif cons == "neg_pas": out = T("The") + T(p, "PA") + T("is") + T("not", "NEG") + T(pp, "V") + T("by the") + [(a, "AG")]
        elif cons == "cleft": out = T("It is the") + T(a, "AG") + T("that") + T(v3, "V") + T("the") + T(p, "PA")
        elif cons == "neg_never": out = T("The") + T(a, "AG") + T("never", "NEG") + T(v3, "V") + T("the") + T(p, "PA")
        elif cons == "get_pas": out = T("The") + T(p, "PA") + T("gets") + T(pp, "V") + T("by the") + [(a, "AG")]
        elif cons == "neg_front": out = T("Never", "NEG") + T("does the") + T(a, "AG") + T(inf, "V") + T("the") + T(p, "PA")
        elif cons == "neg_bymeans": out = T("The") + T(a, "AG") + T("by no means", "NEG") + T(v3, "V") + T("the") + T(p, "PA")
        else: raise ValueError(cons)
    else:
        a, p = de_a, de_p; v3, pp = V[4], V[5]
        if cons == "act": out = T(ART_NOM[ga]) + T(a, "AG") + T(v3, "V") + T(ART_ACC[gp]) + T(p, "PA")
        elif cons == "pas": out = T(ART_NOM[gp]) + T(p, "PA") + T("wird") + T(VON[ga]) + T(a, "AG") + T(pp, "V")
        elif cons == "neg_act": out = T(ART_NOM[ga]) + T(a, "AG") + T(v3, "V") + T(ART_ACC[gp]) + T(p, "PA") + T("nicht", "NEG")
        elif cons == "neg_pas": out = T(ART_NOM[gp]) + T(p, "PA") + T("wird") + T(VON[ga]) + T(a, "AG") + T("nicht", "NEG") + T(pp, "V")
        elif cons == "cleft": out = T(ART_ACC[gp]) + T(p, "PA") + T(v3, "V") + T(ART_NOM[ga]) + T(a, "AG")           # OVS (needs gp == 'm')
        elif cons == "neg_never": out = T(ART_NOM[ga]) + T(a, "AG") + T(v3, "V") + T(ART_ACC[gp]) + T(p, "PA") + T("nie", "NEG")
        elif cons == "get_pas": out = T("Von") + T(ART_DAT[ga]) + T(a, "AG") + T("wird") + T(ART_NOM[gp]) + T(p, "PA") + T(pp, "V")
        elif cons == "neg_front": out = T("Nie", "NEG") + T(v3, "V") + T(ART_NOM[ga]) + T(a, "AG") + T(ART_ACC[gp]) + T(p, "PA")
        elif cons == "neg_bymeans": out = T(ART_NOM[ga]) + T(a, "AG") + T(v3, "V") + T(ART_ACC[gp]) + T(p, "PA") + T("keineswegs", "NEG")
        else: raise ValueError(cons)
    return out
NEG_CONS = {"neg_act", "neg_pas", "neg_never", "neg_front", "neg_bymeans"}
SETS = {"train": ["act", "pas", "neg_act"], "lex": ["act", "pas", "neg_act"], "syn": ["cleft", "neg_never"], "syn_probe": ["get_pas", "neg_front", "neg_bymeans"], "comp": ["neg_pas"], "probe": ["get_pas", "neg_front", "neg_bymeans"]}
LEXSET = {"train": (N_TRAIN, V_TRAIN), "lex": (N_NEW, V_NEW), "syn": (N_TRAIN, V_TRAIN), "syn_probe": (N_TRAIN, V_TRAIN), "comp": (N_TRAIN, V_TRAIN), "probe": (N_NEW, V_NEW)}
def sample(rng, name, lang=None, cons=None, struct=None):
    nouns, verbs = LEXSET[name]; lang = lang or rng.choice(["en", "de"]); cons = cons or rng.choice(SETS[name])
    if struct: A, P, V = struct
    else:
        while True:
            A, P = rng.sample(nouns, 2); V = rng.choice(verbs)
            if not (lang == "de" and cons == "cleft" and P[3] != "m"): break
    if lang == "de" and cons == "cleft" and P[3] != "m":  # OVS impossible without masculine patiens -> fall back to neg_never
        cons = "neg_never"
    toks = render(lang, cons, A, P, V); return {"toks": [t for t, _ in toks], "tags": [g for _, g in toks], "lang": lang, "cons": cons, "struct": (V[0], A[0], P[0], int(cons in NEG_CONS)), "set": name, "_src": (A, P, V)}
def build(seed, n, name): rng = random.Random(seed); return [sample(rng, name) for _ in range(n)]
def pairs(seed, n, name):
    """equivalence pairs; kinds: same(+) | swap | neg | verb | ent  (the second sentence is rendered in a random language/construction of the same set)"""
    rng = random.Random(seed); out = []
    for i in range(n):
        s1 = sample(rng, name); A, P, V = s1["_src"]; neg = s1["struct"][3]; kind = ["same", "swap", "neg", "verb", "ent"][i % 5]; nouns, verbs = LEXSET[name]
        if kind == "same": st = (A, P, V); nn = neg
        elif kind == "swap": st = (P, A, V); nn = neg
        elif kind == "neg": st = (A, P, V); nn = 1 - neg
        elif kind == "verb": st = (A, P, rng.choice([v for v in verbs if v[0] != V[0]])); nn = neg
        else: st = (A, rng.choice([x for x in nouns if x[0] not in (A[0], P[0])]), V); nn = neg
        pool = [c for c in SETS[name] + SETS["train"] if (c in NEG_CONS) == bool(nn)]
        for _ in range(20):
            lang = rng.choice(["en", "de"]); cons = rng.choice(pool)
            if not (lang == "de" and cons == "cleft" and st[1][3] != "m"): break
        s2 = sample(rng, name, lang, cons, st); out.append({"s1": s1, "s2": s2, "kind": kind, "equal": int(s1["struct"] == s2["struct"])})
    return out
if __name__ == "__main__":
    for nm in SETS:
        for s in build(1, 4, nm): print(nm, s["lang"], s["cons"], " ".join(s["toks"]), s["struct"], s["tags"])
