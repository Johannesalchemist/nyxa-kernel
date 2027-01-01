"""Lingua Semantica (LS) Operatorvertrag v0.2 (Dev/Sandbox, nicht deployt). Typisierter rekursiver AST mit expliziten Referenzen und Scope.
v0.2 ersetzt v0.1 (Review Ari/Codex-Linie: globale Negationszaehlung, verlorene Entitaet/Praedikat, Unsicherheit 0, crashender Validator, bool als Tiefe, fehlende Relationsendpunkte).
Dokument-Felder u. a.: unparsed[] (nicht verstandene Teilsaetze, explizit, nie still verworfen), uncertainty. Knoten: prop{id,subject,predicate,pol} | not{scope,degree,time,lexical?,arg} | quant{q,arg} | said{speaker,arg} | and/but/also{args[2..8]}.
Lexikalische Polaritaet (pol) bleibt Eigenschaft des Praedikats; Negation/Quantifikation/Sprechakt sind Operatoren darueber. Sentiment ist eine abgeleitete Sicht (ls_parser.sentiment_view), kein Feld.
Relationen: Typen == psl.mjs RELATIONS (Beziehungen zwischen Strategien, KEINE vollstaendige Sprachsemantik); Endpunkte muessen Entitaets- oder Knoten-IDs des Dokuments sein."""
import hashlib, json

SCHEMA = "nyxa-ls-op-v0.2"
RELATIONS = ("complements", "conflicts_with", "specializes", "generalizes", "requires", "supersedes", "alternative_to")   # == psl.mjs RELATIONS
NEG_SCOPES = ("predicate", "clause", "quantifier", "speech_act")
QUANTIFIERS = ("none", "some", "all", "most")
POLARITY = ("pos", "neg", "neu")
DEGREES = ("full", "weak")
TIMES = ("always", "unspecified")
CONJ = ("and", "but", "also")
LIMITS = {"nodes": 64, "depth": 8, "entities": 16, "relations": 32, "str": 200}

def sha(o): return hashlib.sha256(json.dumps(o, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
_isid = lambda x: isinstance(x, str) and 0 < len(x) <= 40
_isnum = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)

def validate(doc):
    """Returns violations (empty == valid). Bounded, total: never raises, never recurses beyond LIMITS."""
    try: return _validate(doc)
    except Exception as e: return [f"validator_internal:{type(e).__name__}"]

def _validate(doc):
    v = []
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA: return ["schema"]
    if "sentiment" in doc: v.append("sentiment_is_a_view_not_a_field")
    ents = doc.get("entities"); ids = set()
    if not isinstance(ents, list) or not ents or len(ents) > LIMITS["entities"]: v.append("entities_invalid"); ents = []
    for i, e in enumerate(ents):
        if not isinstance(e, dict) or not _isid(e.get("id")) or e["id"] in ids: v.append(f"entities[{i}].id"); continue
        if not isinstance(e.get("text", ""), str) or len(e.get("text", "")) > LIMITS["str"]: v.append(f"entities[{i}].text")
        ids.add(e["id"])
    u = doc.get("uncertainty")
    if not _isnum(u) or not 0 <= u <= 1: v.append("uncertainty")
    un = doc.get("unparsed", [])
    if not isinstance(un, list) or len(un) > 8 or not all(isinstance(x, str) and 0 < len(x) <= LIMITS["str"] for x in un): v.append("unparsed_invalid"); un = []
    if un and doc.get("incomplete") is not True: v.append("unparsed_requires_incomplete_true")          # consistency both ways: no manipulated "complete" document with unparsed spans
    if doc.get("incomplete") is True and not un: v.append("incomplete_requires_unparsed")
    if "incomplete" in doc and not isinstance(doc["incomplete"], bool): v.append("incomplete_invalid")
    if un and _isnum(u) and u < 0.3: v.append("unparsed_requires_uncertainty")              # an incomplete AST must not claim confidence
    p = doc.get("provenance")
    if not isinstance(p, dict) or not _isid(p.get("source")): v.append("provenance_source")
    nodes = {}; count = [0]
    def walk(n, d, path):
        count[0] += 1
        if count[0] > LIMITS["nodes"]: v.append("too_many_nodes"); return
        if d > LIMITS["depth"]: v.append(f"{path}.too_deep"); return
        if not isinstance(n, dict): v.append(f"{path}.not_an_object"); return
        op = n.get("op")
        if op == "prop":
            if not _isid(n.get("id")) or n["id"] in nodes or n["id"] in ids: v.append(f"{path}.id")
            else: nodes[n["id"]] = n
            if not _isid(n.get("subject")) or n["subject"] not in ids: v.append(f"{path}.subject_unknown_entity")
            if not isinstance(n.get("predicate"), str) or not n["predicate"] or len(n["predicate"]) > LIMITS["str"]: v.append(f"{path}.predicate")
            if n.get("pol") not in POLARITY: v.append(f"{path}.pol")
        elif op == "not":
            if n.get("scope") not in NEG_SCOPES: v.append(f"{path}.scope_required")
            if n.get("degree", "full") not in DEGREES: v.append(f"{path}.degree")
            if n.get("time", "unspecified") not in TIMES: v.append(f"{path}.time")
            a = n.get("arg"); ao = a.get("op") if isinstance(a, dict) else None
            if n.get("scope") == "speech_act" and ao != "said": v.append(f"{path}.scope_operand_mismatch")      # a denied speech act must wrap a speech act
            if n.get("scope") == "quantifier" and ao != "quant": v.append(f"{path}.scope_operand_mismatch")      # quantifier-scope negation must wrap a quantifier
            if n.get("scope") in ("predicate", "clause") and ao in ("said", "quant") and n.get("scope") == "predicate": v.append(f"{path}.scope_operand_mismatch")
            walk(a, d + 1, path + ".arg")
        elif op == "quant":
            if n.get("q") not in QUANTIFIERS: v.append(f"{path}.q")
            walk(n.get("arg"), d + 1, path + ".arg")
        elif op == "said":
            if not _isid(n.get("speaker")) or n["speaker"] not in ids: v.append(f"{path}.speaker_unknown_entity")
            walk(n.get("arg"), d + 1, path + ".arg")
        elif op in CONJ:
            a = n.get("args")
            if not isinstance(a, list) or not 2 <= len(a) <= 8: v.append(f"{path}.args"); return
            for j, c in enumerate(a): walk(c, d + 1, f"{path}.args[{j}]")
        else: v.append(f"{path}.op_unknown")
    walk(doc.get("root"), 0, "root")
    rels = doc.get("relations", [])
    if not isinstance(rels, list) or len(rels) > LIMITS["relations"]: v.append("relations_invalid"); rels = []
    for i, r in enumerate(rels):
        if not isinstance(r, dict): v.append(f"relations[{i}].not_an_object"); continue
        if r.get("type") not in RELATIONS: v.append(f"relations[{i}].type")
        if not r.get("evidence"): v.append(f"relations[{i}].evidence_missing")
        for k in ("from", "to"):
            if not _isid(r.get(k)) or (r[k] not in ids and r[k] not in nodes): v.append(f"relations[{i}].{k}_unknown_endpoint")
    return v
