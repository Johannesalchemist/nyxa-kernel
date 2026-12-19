"""LS-Parser v0.2 (regelbasiert, EN/DE, Dev/Sandbox). Erzeugt typisierte ASTs (ls_contract v0.2): Klauseln, lokaler Negationsscope, Quantoren, Sprechakte, Konjunktionen.
Grenzen (ehrlich): kleines Lexikon, keine Syntaxanalyse; Unsicherheit ist eine HEURISTIK (Anteil unbekannter Tokens, unbekanntes Subjekt, ambige Woerter) und wird in ls_pilot gegen
Treffer binnenweise geprueft, nicht als kalibriert behauptet. Bei unbekannter Sprache/Struktur oder hoher Unsicherheit: ABSTENTION (None, Grund)."""
import re
import ls_contract as C
W = lambda s: set(s.split())
LEX = {"en": {"pos": W("great excellent wonderful fantastic lovely impressive superb splendid brilliant good reliable liked loved cheap"),
              "neg": W("terrible awful horrible disappointing poor useless dreadful abysmal bad unreliable hated"), "neu": W("red large new wooden round heavy blue small old")},
       "de": {"pos": W("großartig ausgezeichnet wunderbar fantastisch toll beeindruckend erstklassig hervorragend gut zuverlässig gefiel mochten günstig"),
              "neg": W("schrecklich furchtbar enttäuschend schlecht nutzlos mies katastrophal miserabel unzuverlässig"), "neu": W("rot groß neu hölzern rund schwer blau klein alt")}}
AMBIG = {"cheap", "günstig"}                                  # price vs. quality reading
NEGATORS = {"en": {"not": ("full", "unspecified"), "no": ("full", "unspecified"), "never": ("full", "always"), "hardly": ("weak", "unspecified"), "barely": ("weak", "unspecified")},
            "de": {"nicht": ("full", "unspecified"), "kein": ("full", "unspecified"), "nie": ("full", "always"), "kaum": ("weak", "unspecified"), "keineswegs": ("full", "unspecified")}}
ANTONYM = {"en": {"unimpressive": "impressive", "unlovely": "lovely"}, "de": {"unbeeindruckend": "beeindruckend"}}
QWORDS = {"everyone": "all", "everybody": "all", "alle": "all", "jeder": "all", "nobody": "none", "niemand": "none", "most": "most", "some": "some"}
MODALS = {"must", "should", "can", "could", "may", "might", "need", "needn", "muss", "musst", "müssen", "soll", "sollte", "kann", "darf", "könnte", "dürfen", "sollen"}   # modality: OUT OF SCOPE, abstain
SAID = {"said", "claimed", "sagte", "sagten", "behauptete"}
DET = {"the", "der", "die", "das", "den", "dem"}; PRON = {"it", "es", "i", "ich", "we", "wir"}
STOP = {"en": W("the was is were overall everyone said that turned out frankly felt agreed it i only also but and of to a an at all"), "de": W("der die das war ist waren insgesamt alle sagten dass ehrlich nur auch aber und es ich den dem")}
NOUNS = W("service movie coffee evening plan test report meal tool lecture film kaffee abend plan bericht essen werkzeug vortrag")
def _tok(s): return re.findall(r"\w+", s.lower())
def _lang(toks):
    sc = {}
    for l in LEX:
        known = set().union(*LEX[l].values()) | set(NEGATORS[l]) | STOP[l] | set(ANTONYM[l]) | set(QWORDS) | SAID
        sc[l] = sum(t in known for t in toks if t not in {"i", "and", "a", "to", "it", "plan", "test"}) + sum(t in set().union(*LEX[l].values()) for t in toks)
    b = sorted(sc, key=sc.get, reverse=True)
    return b[0] if sc[b[0]] >= 2 and sc[b[0]] > sc[b[1]] else None

class _Ctx:
    def __init__(s, lang): s.lang, s.ents, s.n, s.unk, s.tot, s.amb, s.unparsed = lang, [], 0, 0, 0, 0, []
    def ent(s, text):
        for e in s.ents:
            if e["text"] == text: return e["id"]
        s.ents.append({"id": f"e{len(s.ents) + 1}", "text": text}); return s.ents[-1]["id"]
    def pid(s): s.n += 1; return f"p{s.n}"
def _pol(lang, t):
    for p in ("pos", "neg", "neu"):
        if t in LEX[lang][p]: return p

def _clause(toks, cx):
    """One clause -> AST node or None. Negators bind locally (to the predicate they precede), quantifier/speech-act scope is separate."""
    lang = cx.lang
    for i, t in enumerate(toks):                                  # speech act: "<spk> (never) said (that) <clause>"
        if t in SAID:
            pre = toks[:i]; neg = [x for x in pre if x in NEGATORS[lang]]; spk = next((x for x in reversed(pre) if x in PRON or x in NOUNS), None)
            inner = _clause([x for x in toks[i + 1:] if x not in ("that", "dass")], cx)
            if inner is None: return None
            node = {"op": "said", "speaker": cx.ent(spk or "unknown"), "arg": inner}
            if spk is None: cx.unk += 1
            for x in neg: node = {"op": "not", "scope": "speech_act", "degree": NEGATORS[lang][x][0], "time": NEGATORS[lang][x][1], "arg": node}
            return node
    pred_i = next((i for i in range(len(toks) - 1, -1, -1) if _pol(lang, toks[i]) or toks[i] in ANTONYM[lang]), None)
    if pred_i is None: return None
    t = toks[pred_i]; lexneg = t in ANTONYM[lang]; base = ANTONYM[lang].get(t, t); pol = _pol(lang, base)
    subj = next((toks[j + 1] for j in range(pred_i) if toks[j] in DET and j + 1 < pred_i), None) or next((x for x in toks[:pred_i] if x in PRON), None)
    if subj is None: cx.unk += 1; subj = "unknown"
    if base in AMBIG: cx.amb += 1
    node = {"op": "prop", "id": cx.pid(), "subject": cx.ent(subj), "predicate": base, "pol": pol}
    if lexneg: node = {"op": "not", "scope": "predicate", "degree": "full", "time": "unspecified", "lexical": True, "arg": node}
    q = next((QWORDS[x] for x in toks[:pred_i] if x in QWORDS), None); qi = next((i for i, x in enumerate(toks[:pred_i]) if x in QWORDS), None)
    for x in [x for x in toks[:pred_i] if x in NEGATORS[lang]][::-1]:
        before_q = qi is not None and toks.index(x) < qi
        d, tm = NEGATORS[lang][x]
        if before_q: continue                                      # handled below with quantifier scope
        node = {"op": "not", "scope": "predicate", "degree": d, "time": tm, "arg": node}
    if q is not None:
        node = {"op": "quant", "q": q, "arg": node}
        for x in [x for x in toks[:qi] if x in NEGATORS[lang]]: node = {"op": "not", "scope": "quantifier", "degree": NEGATORS[lang][x][0], "time": NEGATORS[lang][x][1], "arg": node}
    return node

def parse(text, source="ls_parser/0.2"):
    """Returns (doc|None, abstain_reason|None)."""
    toks = _tok(text)
    if any(t in MODALS for t in toks): return None, "modality_out_of_scope"      # negation over/under modality is not modelled: never read as predicate negation
    lang = _lang(toks)
    if lang is None: return None, "language_unknown"
    cx = _Ctx(lang)
    known = set().union(*LEX[lang].values()) | set(NEGATORS[lang]) | STOP[lang] | set(ANTONYM[lang]) | set(QWORDS) | SAID | DET | PRON | NOUNS
    cx.tot = len(toks); cx.unk_tok = sum(t not in known for t in toks)
    also = None
    for k, t in enumerate(toks):                                   # "not only X but (also) Y"  /  "nicht nur X sondern auch Y"
        if t == "only" and k and toks[k - 1] == "not" or t == "nur" and k and toks[k - 1] == "nicht": also = k; break
    if also is not None:
        j = next((i for i in range(also, len(toks)) if toks[i] in ("but", "sondern")), None)
        if j is None: return None, "structure_unknown"
        a, b = _clause(toks[:also - 1] + toks[also + 1:j], cx), _clause(toks[:also - 1] + [x for x in toks[j + 1:] if x != "also" and x != "auch"], cx)
        for sg, nd in ((toks[:also - 1] + toks[also + 1:j], a), (toks[j + 1:], b)):
            if nd is None and sg: cx.unparsed.append(" ".join(sg)[:200])
        parts = [x for x in (a, b) if x]; root = {"op": "also", "args": parts} if len(parts) == 2 else (parts[0] if parts else None)
        if root is not None and len(parts) == 2 and a["op"] == "prop" and b["op"] == "prop": pass
    else:
        idx = [i for i, t in enumerate(toks) if t in ("but", "aber", "and", "und") and 0 < i < len(toks) - 1]
        segs, last, ops = [], 0, []
        for i in idx: segs.append(toks[last:i]); ops.append("but" if toks[i] in ("but", "aber") else "and"); last = i + 1
        segs.append(toks[last:]); ctxsubj = toks
        nodes = []
        for si, seg in enumerate(segs):                            # later segments inherit the subject context of the first (elliptical clauses)
            nodes.append(_clause(seg if si == 0 or any(x in DET or x in PRON for x in seg) else toks[:next((i for i, x in enumerate(toks) if _pol(lang, x) or x in ANTONYM[lang]), 0)] + seg, cx))
        for sg, nd in zip(segs, nodes):
            if nd is None and sg: cx.unparsed.append(" ".join(sg)[:200])       # never silently dropped: reported in the document
        nodes = [x for x in nodes if x]
        root = nodes[0] if len(nodes) == 1 else ({"op": ops[0], "args": nodes[:2]} if len(nodes) == 2 else None)
        if len(nodes) > 2: return None, "too_many_clauses"
    if root is None: return None, "no_known_predicate"
    ratio = cx.unk_tok / max(1, cx.tot)
    u = round(min(1.0, 0.05 + 0.3 * (cx.unk > 0) + 0.15 * (cx.amb > 0) + 0.5 * ratio + 0.3 * (len(cx.unparsed) > 0)), 3)
    if u > 0.6: return None, "uncertainty_too_high"
    doc = {"schema": C.SCHEMA, "lang": lang, "entities": cx.ents, "root": root, "uncertainty": u, "provenance": {"source": source, "text_sha256": C.sha(text)}}
    if cx.unparsed: doc["unparsed"] = cx.unparsed; doc["incomplete"] = True
    bad = C.validate(doc)
    if bad: return None, "invalid_ast:" + bad[0]
    return doc, None

# ---- Sicht (ersetzbar, dokumentierte Konvention; Labels sind Konstruktion, keine Realweltaussage) ----
def _view(n):
    op = n["op"]
    if op == "prop": return n["pol"]
    if op == "not":
        if n["scope"] == "speech_act": return None                 # denied speech act: nothing asserted about the subject
        if n["scope"] == "quantifier": return "neu"                # "not everyone liked it": mixed
        d, m = 0, n
        while m["op"] == "not" and m["scope"] in ("predicate", "clause"): d += 1; m = m["arg"]
        x = _view(m)
        if x is None or x == "neu" or d % 2 == 0: return x
        return "neg" if x == "pos" else "neu"
    if op == "quant":
        x = _view(n["arg"])
        return ("neg" if x == "pos" else "neu") if n["q"] == "none" and x not in (None, "neu") else x
    if op == "said": return _view(n["arg"])
    xs = [y for y in (_view(a) for a in n["args"]) if y is not None]
    if not xs: return None
    if op == "but" or op in ("and", "also"):
        nz = [y for y in xs if y != "neu"]
        if not nz: return "neu"
        return nz[0] if len(set(nz)) == 1 else "neu"
def sentiment_view(doc, allow_incomplete=False):
    """Incomplete ASTs (unparsed clauses) yield NO label unless the caller explicitly accepts a partial view."""
    if (doc.get("incomplete") or doc.get("unparsed")) and not allow_incomplete: return None     # fail closed on EITHER signal (a tampered flag must not yield a label)
    return _view(doc["root"])
def strength_view(doc):
    """Graded companion view: 'hardly good' (weak negation) differs from 'never good' (full, time=always) although both map to 'neg' in the 3-class view."""
    n = doc["root"]; out = []
    while n.get("op") == "not": out.append((n["scope"], n.get("degree", "full"), n.get("time", "unspecified"))); n = n["arg"]
    return out
