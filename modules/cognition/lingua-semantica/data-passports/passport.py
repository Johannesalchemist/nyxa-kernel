#!/usr/bin/env python3
"""Data License Passport (v0.1): machine-readable provenance/rights record per dataset. decide() is TOTAL and FAIL-CLOSED: any unresolved or
unverified right on the ingestion path yields HOLD. It never grants rights; it only records what a verifier has evidenced. Code licence, data licence,
annotation rights and model-weight rights are SEPARATE fields. Ingestion also requires evidence (URL + retrieval date + verifier note)."""
import json, sys
SCHEMA = "nyxa-data-passport-v0.1"
TRI = ("yes", "no", "unresolved")
FIELDS = {"dataset", "source_url", "retrieved_or_checked", "code_license", "data_license", "annotation_rights", "underlying_text_rights",
          "training_use", "redistribution", "commercial_use", "model_weight_rights", "terms_acceptance_required", "terms_accepted", "attribution", "evidence", "verifier"}
CLEAR = {"CC-BY-4.0", "CC-BY-3.0", "CC-BY", "CC0-1.0", "PUBLIC-DOMAIN", "MIT", "APACHE-2.0"}        # licence ids a verifier may mark as clear
def decide(p):
    """-> (decision, reasons). ALLOW only if every required right is explicitly 'yes' with evidence; otherwise HOLD (never raises)."""
    try:
        if not isinstance(p, dict) or p.get("schema") != SCHEMA: return "HOLD", ["bad_schema"]
        r = []
        miss = FIELDS - set(p)
        if miss: r.append("missing:" + ",".join(sorted(miss)))
        if p.get("data_license") not in CLEAR: r.append("data_license_not_clear:" + str(p.get("data_license")))
        for k in ("annotation_rights", "underlying_text_rights", "training_use", "model_weight_rights"):
            if p.get(k) != "yes": r.append(k + "_not_yes:" + str(p.get(k)))
        if p.get("terms_acceptance_required") not in ("no",): r.append("terms_acceptance_required:" + str(p.get("terms_acceptance_required")))
        if p.get("terms_accepted") not in ("no", "n/a"): r.append("terms_accepted_by_agent:" + str(p.get("terms_accepted")))
        ev = p.get("evidence")
        if not (isinstance(ev, list) and ev and all(isinstance(e, str) and e.startswith("http") for e in ev)): r.append("no_evidence_urls")
        if not p.get("verifier"): r.append("no_verifier")
        return ("ALLOW_LOCAL_TRAINING" if not r else "HOLD"), r
    except Exception as e: return "HOLD", ["validator_error:" + type(e).__name__]
if __name__ == "__main__":
    for f in sys.argv[1:]:
        d, r = decide(json.load(open(f))); print(f, d, r)
