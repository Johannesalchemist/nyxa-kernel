"""Lingua Semantica (LS) Operatorvertrag v0.1 (Dev/Sandbox, nicht deployt). Modellunabhaengig, JSON-serialisierbar, reine Stdlib.
Kompatibel mit dem relationalen Kern: LS-Relationen nutzen exakt die Typen von modules/cognition/strategy-library/psl.mjs (RELATIONS).
Kernregel: Negation ist ein OPERATOR MIT SCOPE ueber einer Proposition, KEINE Sentimentumkehr. Sentiment ist eine abgeleitete Sicht (siehe ls_parser.sentiment_view)."""
import hashlib, json

SCHEMA = "nyxa-ls-op-v0.1"
RELATIONS = ("complements", "conflicts_with", "specializes", "generalizes", "requires", "supersedes", "alternative_to")   # == psl.mjs RELATIONS
NEG_SCOPES = ("predicate", "clause", "quantifier")
QUANTIFIERS = ("none", "some", "all", "most")
TIMES = ("past", "present", "future", "habitual", "unspecified")
POLARITY = ("pos", "neg", "neu")
OPS = ("entity", "predicate", "relation", "negation", "quantification", "time", "context", "uncertainty", "provenance")

def sha(o): return hashlib.sha256(json.dumps(o, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

def validate(doc):
    """Returns a list of violations (empty == valid). Never raises."""
    v = []
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA: return ["schema"]
    if not isinstance(doc.get("props"), list) or not doc["props"]: v.append("props_missing")
    ents = {e.get("id") for e in doc.get("entities", [])} if isinstance(doc.get("entities"), list) else set()
    for i, p in enumerate(doc.get("props", []) if isinstance(doc.get("props"), list) else []):
        t = f"props[{i}]"
        for k in ("predicate", "polarity_lexical"): 
            if k not in p: v.append(f"{t}.{k}_missing")
        if p.get("subject") not in ents: v.append(f"{t}.subject_unknown_entity")
        if p.get("polarity_lexical") not in POLARITY: v.append(f"{t}.polarity_lexical")
        n = p.get("negation", 0)
        if not isinstance(n, int) or n < 0 or n > 3: v.append(f"{t}.negation_depth")
        if n and p.get("negation_scope") not in NEG_SCOPES: v.append(f"{t}.negation_scope_required")
        if p.get("quantifier", "none") not in QUANTIFIERS: v.append(f"{t}.quantifier")
        if p.get("time", "unspecified") not in TIMES: v.append(f"{t}.time")
        u = p.get("uncertainty", 0.0)
        if not isinstance(u, (int, float)) or isinstance(u, bool) or not 0 <= u <= 1: v.append(f"{t}.uncertainty")
        if not isinstance(p.get("provenance"), dict) or not p["provenance"].get("source"): v.append(f"{t}.provenance_source")
    for i, r in enumerate(doc.get("relations", []) if isinstance(doc.get("relations"), list) else []):
        if r.get("type") not in RELATIONS: v.append(f"relations[{i}].type")
        if not r.get("evidence"): v.append(f"relations[{i}].evidence_missing")
    if "sentiment" in doc: v.append("sentiment_is_a_view_not_a_field")   # negation must never be stored as flipped sentiment
    return v
