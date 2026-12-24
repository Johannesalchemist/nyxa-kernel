#!/usr/bin/env python3
"""Data License Passport v0.2: per-ACTION decisions, fail-closed per action (an unknown right holds only the affected action).
Actions: acquire | local_training | evaluation | redistribute | model_publication | commercial.
Legal basis may be: license | public_domain | statutory_exception (record only, jurisdiction + exception text + rights_reservation required; covers only the actions listed in legal_basis_scope).
This module records evidenced facts; it grants nothing and is not legal advice. Contract licence, statutory exception and public-domain status are different bases."""
import json, sys
SCHEMA = "nyxa-data-passport-v0.2"   # v0.2.1: commercial split into commercial_training / commercial_exploitation; statutory exception scoped by legal_basis_scope
ACTIONS = ("acquire", "local_training", "evaluation", "commercial_training", "redistribute", "model_publication", "commercial_exploitation")
CLEAR = {"NYXA-SYNTHETIC-OWNER", "CC-BY-SA-4.0", "CC-BY-4.0", "CC-BY-3.0", "CC-BY", "CC0-1.0", "PUBLIC-DOMAIN", "MIT", "APACHE-2.0"}
BASES = {"license", "public_domain", "statutory_exception"}
def _common(p):
    r = []; ev = p.get("evidence")
    if not (isinstance(ev, list) and ev and all(isinstance(e, str) and e.startswith("http") for e in ev)): r.append("no_evidence_urls")
    if not p.get("verifier"): r.append("no_verifier")
    if p.get("terms_accepted") not in ("no", "n/a"): r.append("terms_accepted_by_agent")
    return r
def _basis_ok(p, action):
    b = p.get("legal_basis")
    if b in ("license", "public_domain"): return p.get("data_license") in CLEAR, "data_license_not_clear:" + str(p.get("data_license"))
    if b == "statutory_exception":
        if action not in (p.get("legal_basis_scope") or []): return False, "statutory_exception_scope_excludes_" + action        # reach is DOCUMENTED per dataset, not assumed by the validator
        ok = bool(p.get("jurisdiction")) and bool(p.get("statutory_exception")) and p.get("rights_reservation") == "none_found" and p.get("evidence_quality") in ("primary", "secondary")
        return ok, "statutory_exception_incomplete"
    return False, "legal_basis_unresolved:" + str(b)
def decide(p):
    """-> {action: (ALLOW|HOLD, reasons)}; total, never raises; non-dict -> all HOLD."""
    try:
        if not isinstance(p, dict) or p.get("schema") != SCHEMA: return {a: ("HOLD", ["bad_schema"]) for a in ACTIONS}
        out = {}; com = _common(p)
        for a in ACTIONS:
            r = list(com); ok, why = _basis_ok(p, a)
            if not ok: r.append(why)
            if p.get("terms_acceptance_required") not in ("no",) and a == "acquire": r.append("terms_acceptance_required:" + str(p.get("terms_acceptance_required")))
            need = {"acquire": ("access_lawful",), "local_training": ("training_use",), "evaluation": ("evaluation_use",), "commercial_training": ("training_use", "commercial_training"), "redistribute": ("redistribution",), "model_publication": ("training_use", "model_weight_rights"), "commercial_exploitation": ("commercial_exploitation",)}[a]
            for k in need:
                if p.get(k) != "yes": r.append(k + "_not_yes:" + str(p.get(k)))
            if a != "acquire" and p.get("underlying_text_rights") != "yes": r.append("underlying_text_rights_not_yes:" + str(p.get("underlying_text_rights")))
            if a != "acquire" and p.get("annotation_rights") != "yes": r.append("annotation_rights_not_yes:" + str(p.get("annotation_rights")))
            out[a] = ("ALLOW" if not r else "HOLD", r)
        return out
    except Exception as e: return {a: ("HOLD", ["validator_error:" + type(e).__name__]) for a in ACTIONS}
if __name__ == "__main__":
    for f in sys.argv[1:]: print(f, {a: d for a, (d, _) in decide(json.load(open(f))).items()})
