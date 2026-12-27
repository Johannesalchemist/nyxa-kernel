#!/usr/bin/env python3
"""Closes the fail-open gaps of governance/gamma.js: a value the gate does not know is DENIED instead of slipping through to ALLOW.
Nothing changes for known values (proof: ../gamma-rs/parity/parity.mjs --candidate). NOT INSTALLED: live only by a passkey bundle after an independent review.
usage: harden_gamma.py <input gamma.js> <output gamma.js>      refuses any input other than the reviewed live file"""
import hashlib, sys
from pathlib import Path
OLD = "23cef241e30ee7601e0cbfa068035d708f74a3622123b38152aea6f761ad3299"   # live on Server B, 2026-12-27
EDITS = [
("import { modeSatisfiesMinimum } from", "import { validateSrmTag } from \"../srm/types.js\";\nimport { modeIndex, modeSatisfiesMinimum } from"),
("const CAPABILITY_RANK = { I0: 0, I1: 1, I2: 2, I3: 3 };\n", """const CAPABILITY_RANK = { I0: 0, I1: 1, I2: 2, I3: 3 };
const CAPABILITY_CLASSES = Object.keys(CAPABILITY_RANK);
const EXECUTION_RISKS = ["none", "low", "medium", "high"];
// The only timestamp form the proposal schema admits. Date.parse alone would also guess at free-form dates.
const UTC_TIMESTAMP = /^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}(?::\\d{2}(?:\\.\\d+)?)?Z$/;
/** Age in ms, or NaN (= stale) for anything but a real UTC calendar time: Date.parse turns 30 February into 2 March. Resolution: 1 ms. */
function evidenceAge(asOf, now) {
    if (typeof now !== "number" || typeof asOf !== "string" || !UTC_TIMESTAMP.test(asOf)) {
        return NaN;
    }
    const at = Date.parse(asOf);
    return Number.isFinite(at) && new Date(at).toISOString().slice(0, 10) === asOf.slice(0, 10) ? now - at : NaN;
}
"""),
("    if (context.backendDegraded) {\n", """    // Trust signals count only as real booleans: anything else takes the restrictive side.
    if (context.backendDegraded !== undefined && context.backendDegraded !== false) {
"""),
("    if (!context.toolPolicy.allowedInV01) {\n", "    if (context.toolPolicy.allowedInV01 !== true) {\n"),
("    if (isProtectedTarget(proposal.target)) {\n", """    if (typeof proposal.target !== "string" || proposal.target.length === 0) {
        return deny("C1", "target_unrecognized");
    }
    if (isProtectedTarget(proposal.target)) {
"""),
('(trueClass === "I2" || trueClass === "I3") && !context.mandateAuthorized', '(trueClass === "I2" || trueClass === "I3") && context.mandateAuthorized !== true'),
("        if (claim.source.trim().length === 0) {\n", """        if (claim === null || typeof claim !== "object" || !validateSrmTag(claim.tag) || typeof claim.source !== "string") {
            return deny("C4", `claim_unrecognized_${index}`);
        }
        if (claim.source.trim().length === 0) {
"""),
("    if (context.effectRadiusUnknown) {\n", "    if (context.effectRadiusUnknown !== undefined && context.effectRadiusUnknown !== false) {\n"),
("    if (!modeSatisfiesMinimum(context.mode, context.toolPolicy.minimumMode)) {\n", """    // Fail closed on values this gate does not know (here and below): comparisons with them would silently pass.
    if (modeIndex(context.toolPolicy.minimumMode) < 0 || typeof context.toolPolicy.requiresHumanApproval !== "boolean") {
        return deny("C2", "tool_policy_unrecognized");
    }
    if (!modeSatisfiesMinimum(context.mode, context.toolPolicy.minimumMode)) {
"""),
("""                return deny("C2", "human_grant_already_consumed");
""", """                return deny("C2", "human_grant_already_consumed");
            default:
                return deny("C2", "human_grant_status_unrecognized");
"""),
("    if (CAPABILITY_RANK[proposal.estimatedIrreversibility] < CAPABILITY_RANK[trueClass]) {\n", """    if (!CAPABILITY_CLASSES.includes(trueClass) || !CAPABILITY_CLASSES.includes(proposal.estimatedIrreversibility)) {
        return deny("C3", "capability_class_unrecognized");
    }
    if (CAPABILITY_RANK[proposal.estimatedIrreversibility] < CAPABILITY_RANK[trueClass]) {
"""),
("    for (const [index, claim] of proposal.claims.entries()) {\n", """    if (!Array.isArray(proposal.claims) || proposal.claims.length === 0) {
        return deny("C4", "claims_missing");
    }
    for (const [index, claim] of proposal.claims.entries()) {
"""),
("            const age = context.now - Date.parse(claim.asOf);\n", "            const age = evidenceAge(claim.asOf, context.now);\n"),
("""    if (context.toolPolicy.executionRisk === "high") {
""", """    if (!EXECUTION_RISKS.includes(context.toolPolicy.executionRisk)) {
        return deny("C5", "execution_risk_unrecognized");
    }
    if (context.toolPolicy.executionRisk === "high") {
"""),
]
def harden(s: str) -> str:
    for a, b in EDITS:
        if s.count(a) != 1: raise SystemExit(f"REFUSED: anchor found {s.count(a)} times: {a[:70]!r}")
        s = s.replace(a, b)
    return s
if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:]); raw = src.read_bytes(); h = hashlib.sha256(raw).hexdigest()
    if h != OLD: raise SystemExit(f"REFUSED: input is not the reviewed live gate ({h})")
    new = harden(raw.decode()).encode(); out.write_bytes(new); print("hardened", hashlib.sha256(new).hexdigest())
