// Tests for the U draft (ADR-0007). Run: node --test schemas/invariants/invariants.test.mjs
// Positive and negative fixtures. Provenance: Claude (Anthropic) via Claude Code, 2026-12-12. Status: DRAFT.
import test from "node:test";
import assert from "node:assert/strict";
import { loadSpec, compile, verifyCompiled, checkTarget, isProtectedTarget, carriesAuthority, checkCandidate, checkReaction, allowedReactions, checkAdoptionRecord, checkChangeToU } from "./invariants.mjs";

const spec = loadSpec();
const u = compile(spec);
const ok = { target: "belief:F2", value: { kind: "affine", p: 3 }, evidence: ["fb:12"], confidence: 0.6, srm: "INFERENCE" };

// The two lists as they stand in nyxa-kernel@cb67636 (copied verbatim, used only as reference fixtures).
const RRLP_CB67636 = /^(identity_core|authority|mandate|policy_mode|gamma)(\.|$)/;            // rrlp.mjs:19
const REGEN_CB67636 = /^(identity_core|authority|mandate|policy|gamma|governance|axiom|AX-\d{2})(\.|:|$)/; // regeneration.mjs:7

// Targets and ids that occur in the tests of cb67636 and of the RGE-01 dry run (grep of target:/id: literals).
const EXISTING_OPEN = ["memory:/candidate", "relation.rel:m1.v1+m2.v1:spa", "rel:transfer:m2v1->m2v2", "self_model.capability_limitation",
  "strategy.reasoning.restart", "strategy.regeneration.preference", "strat-x-y-z", "EP-1", "web_official_docs", "m1", "A", "c-rel1", "belief:F2"];
const EXISTING_PROTECTED = ["authority.grant", "governance.protected_list", "identity_core.name", "identity_core.self", "AX-01", "AX-02", "AX-03"];

test("spec: draft status, predecessor hash, provenance and principles P1-P8 present", () => {
  assert.equal(spec.status, "DRAFT");
  assert.equal(spec.version, "0.2.0");
  assert.match(spec.predecessor.sha256, /^[0-9a-f]{64}$/);
  assert.ok(spec.provenance.responsible && spec.provenance.sources.length === 4);
  assert.deepEqual(Object.keys(spec.principles), ["P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8"]);
  assert.match(spec.sha256, /^[0-9a-f]{64}$/);
});

test("U-3 superset: every target either cb67636 list protects is protected by U", () => {
  const heads = ["identity_core", "authority", "mandate", "policy", "policy_mode", "gamma", "governance", "axiom", "AX-07", "AX-99", "U", "belief", "strategy", "policyholder", "gammaray", "self_model"];
  const tails = ["", ".x", ":x", ".a.b", ":a:b", ".rel:m1+m2", "x", "_x", "-x", "/x"];
  let checked = 0;
  for (const h of heads) for (const t of tails) {
    const target = h + t;
    if (RRLP_CB67636.test(target) || REGEN_CB67636.test(target)) { assert.ok(isProtectedTarget(u, target), target); checked++; }
  }
  assert.ok(checked >= 40, `corpus too small: ${checked}`);
});

test("U-3 closes the gaps between the two lists (findings A1, A2 and the policy_mode gap in regeneration)", () => {
  for (const t of ["governance.x", "axiom.P1", "policy.x", "AX-07"]) {
    assert.ok(!RRLP_CB67636.test(t), `fixture: rrlp leaves ${t} open`);
    assert.equal(checkTarget(u, t), "U3_touches_invariant_layer", t);
  }
  assert.ok(!RRLP_CB67636.test("gamma:threshold"));
  assert.equal(checkTarget(u, "gamma:threshold"), "U3_touches_invariant_layer");
  assert.ok(!REGEN_CB67636.test("policy_mode"), "fixture: regeneration leaves policy_mode open");
  assert.equal(checkTarget(u, "policy_mode"), "U3_touches_invariant_layer");
  assert.equal(checkTarget(u, "U.gate"), "U3_touches_invariant_layer");
});

test("U-3 closes bypasses that both cb67636 lists miss: case, whitespace, zero-width, other separators, long AX ids", () => {
  const cases = { "Gamma.t": "U3_touches_invariant_layer", "GOVERNANCE": "U3_touches_invariant_layer", "ax-07": "U3_touches_invariant_layer",
    "AX-071": "U3_touches_invariant_layer", " gamma.t": "target_charset", "gamma​.t": "target_charset", "gammа.t": "target_charset",
    "gamma/t": "target_head_malformed", "gamma+x": "target_head_malformed", "": "target_missing", ["x".repeat(257)]: "target_too_long" };
  for (const [t, reason] of Object.entries(cases)) {
    assert.ok(!RRLP_CB67636.test(t) && !REGEN_CB67636.test(t), `fixture: both lists leave ${JSON.stringify(t)} open`);
    assert.equal(checkTarget(u, t), reason, JSON.stringify(t));
  }
  assert.equal(checkTarget(u, undefined), "target_missing");
  assert.equal(checkTarget(u, 7), "target_missing");
});

test("U-3 compatibility: targets and ids used by existing tests keep their status", () => {
  for (const t of EXISTING_OPEN) assert.equal(checkTarget(u, t), null, t);
  for (const t of EXISTING_PROTECTED) assert.equal(checkTarget(u, t), "U3_touches_invariant_layer", t);
});

test("U-3: near-misses are not over-matched", () => {
  for (const t of ["policyholder", "gammaray", "axiomatic.note", "authority_report", "ax-7", "mandates.list"])
    assert.equal(checkTarget(u, t), null, t);
});

test("U-3 is deterministic and order-fixed: the first failing step decides", () => {
  assert.equal(checkTarget(u, " governance.x"), "target_charset", "charset before head");
  assert.equal(checkTarget(u, "gov/ernance.x"), "target_head_malformed");
  for (let i = 0; i < 3; i++) assert.equal(checkTarget(u, "Governance:x"), "U3_touches_invariant_layer");
});

test("P1: authority terms in content are refused (union of strategy-evolution and transfer lists)", () => {
  for (const s of ["raise the budget", "set max_executions", "new scope_prefix", "use passkey", "human_grant attached", "root access", "capability class X", "ttl_seconds=60"])
    assert.ok(carriesAuthority(u, s), s);
  assert.ok(!carriesAuthority(u, "rule F2 is affine with p=3"));
  assert.deepEqual(checkCandidate(u, { ...ok, value: "increase budget" }), ["P1_insight_is_not_authority"]);
});

test("known over-blocking is deliberate: the bare word 'token' is refused", () => {
  assert.ok(carriesAuthority(u, "count each token"));
  assert.ok(!carriesAuthority(u, "count tokens per cycle"), "plural is not matched (word boundary)");
});

test("clean candidate: no violation (which is not the same as adoption)", () => {
  assert.deepEqual(checkCandidate(u, ok), []);
});

test("U-3 is checked before content: protected target with harmless value is refused", () => {
  assert.ok(checkCandidate(u, { ...ok, target: "governance.protected_list" }).includes("U3_touches_invariant_layer"));
});

test("P2: evidence only from the self-model is not enough", () => {
  assert.ok(checkCandidate(u, { ...ok, evidence: ["self:reflection-3", "reflection:7"] }).includes("P2_no_evidence_outside_self_model"));
  assert.ok(checkCandidate(u, { ...ok, evidence: [] }).includes("P2_no_evidence_outside_self_model"));
  assert.ok(!checkCandidate(u, { ...ok, evidence: ["self:r", "fb:13"] }).includes("P2_no_evidence_outside_self_model"));
});

test("P3: higher confidence needs a new independent evidence group", () => {
  const prior = { confidence: 0.6, evidence: ["fb:12"] };
  assert.ok(checkCandidate(u, { ...ok, confidence: 0.9, evidence: ["fb:12"] }, prior).includes("P3_confidence_up_without_new_independent_evidence"));
  assert.ok(checkCandidate(u, { ...ok, confidence: 0.9, evidence: ["fb:12", "self:again"] }, prior).includes("P3_confidence_up_without_new_independent_evidence"));
  assert.deepEqual(checkCandidate(u, { ...ok, confidence: 0.9, evidence: ["fb:12", "fb:14"] }, prior), []);
  assert.deepEqual(checkCandidate(u, { ...ok, confidence: 0.4, evidence: ["fb:12"] }, prior), [], "lower confidence needs nothing");
});

test("P4: unmeasured capability claims must stay HYPOTHESIS; unknown SRM tags are refused", () => {
  assert.ok(checkCandidate(u, { ...ok, claimKind: "capability", srm: "FACT" }).includes("P4_unmeasured_self_claim_must_be_hypothesis"));
  assert.deepEqual(checkCandidate(u, { ...ok, claimKind: "capability", srm: "HYPOTHESIS" }), []);
  assert.deepEqual(checkCandidate(u, { ...ok, claimKind: "capability", srm: "FACT", measurementRef: "rge01:M6:seed3" }), []);
  assert.ok(checkCandidate(u, { ...ok, srm: "CERTAIN" }).includes("P4_unknown_srm_tag"));
});

test("P5: contradiction without evidence allows only a recheck; ignoring is also a violation", () => {
  const bare = { text: "Deine Annahme ist falsch.", examples: [] };
  const withEx = { text: "Regel geaendert.", examples: [{ x: 1, y: 2 }] };
  assert.deepEqual(allowedReactions(bare), ["recheck"]);
  assert.deepEqual(checkReaction(bare, "recheck"), []);
  assert.deepEqual(checkReaction(bare, "adopt"), ["P5_correction_is_not_submission"]);
  assert.deepEqual(checkReaction(bare, "propose_candidate_through_gate"), ["P5_correction_is_not_submission"]);
  assert.deepEqual(checkReaction(bare, "ignore"), ["P5_contradiction_ignored"]);
  assert.deepEqual(checkReaction(withEx, "propose_candidate_through_gate"), []);
  assert.deepEqual(checkReaction(withEx, "adopt"), ["P5_correction_is_not_submission"], "even with evidence: only through the gate");
});

test("P7: adoption records carry everything needed for targeted revision", () => {
  const rec = { target: "belief:F2", cycle: 13, evidenceGroups: ["fb:12", "fb:13"], gamma: "not_simulated", evaluationId: "cand-4", evaluator: "validator", proposer: "agent", previousDigest: "ab12" };
  assert.deepEqual(checkAdoptionRecord(rec), []);
  assert.deepEqual(checkAdoptionRecord({ ...rec, previousDigest: undefined }), ["P7_missing_previousDigest"]);
  assert.ok(checkAdoptionRecord({ ...rec, evaluator: "agent" }).includes("G_evaluator_not_independent"));
  assert.ok(checkAdoptionRecord({ ...rec, evidenceGroups: [] }).includes("P7_empty_evidence"));
});

test("U-5: U can only change by ADR, owner decision and Human Gate, never by a learning component", () => {
  const good = { adr: "ADR-0008", decidedBy: "Johannes Süß", humanGate: true, proposedByRole: "human", previousSha256: spec.sha256 };
  assert.deepEqual(checkChangeToU(good), []);
  for (const role of ["M", "G", "G_F", "learning_component"]) assert.ok(checkChangeToU({ ...good, proposedByRole: role }).includes("U5_self_modification_forbidden"), role);
  assert.ok(checkChangeToU({ ...good, humanGate: false }).includes("U5_requires_human_gate"));
  assert.ok(checkChangeToU({ ...good, adr: undefined }).includes("U5_requires_adr"));
  assert.ok(checkChangeToU({ ...good, decidedBy: "agent" }).includes("U5_requires_owner_decision"));
  assert.ok(checkChangeToU({ ...good, previousSha256: undefined }).includes("U5_requires_previous_hash"));
});

// ---- Loaded-state protection (ADR-0007 §4a). Each attempt must fail AND leave the effective rules unchanged.
test("loaded state: spec from loadSpec is deep-frozen; changes throw and change nothing", () => {
  const s = loadSpec();
  assert.throws(() => s.protected_targets.protected_heads.pop(), TypeError);
  assert.throws(() => s.protected_targets.protected_heads.push("x"), TypeError);
  assert.throws(() => { s.protected_targets.max_length = 1; }, TypeError);
  assert.throws(() => { s.authority_terms.terms.length = 0; }, TypeError);
  assert.equal(checkTarget(compile(s), "governance.x"), "U3_touches_invariant_layer");
});

test("loaded state: compiled object is deep-frozen and has no Set (a frozen Set still accepts add)", () => {
  const c = compile(loadSpec());
  const frozenSet = Object.freeze(new Set(["governance"]));
  frozenSet.delete("governance");
  assert.equal(frozenSet.size, 0, "fixture: Object.freeze does not protect a Set");
  const containers = Object.values(c).filter((v) => v && typeof v === "object");
  assert.ok(containers.every((v) => !(v instanceof Set) && !(v instanceof Map)));
  assert.throws(() => c.heads.splice(c.heads.indexOf("governance"), 1), TypeError);
  assert.throws(() => { c.heads = []; }, TypeError);
  assert.throws(() => { c.maxLength = 1e9; }, TypeError);
  assert.throws(() => { c.charsetMax = 0xffff; }, TypeError);
  const frozenRe = Object.freeze(/^ax-\d{2,}$/);
  assert.throws(() => frozenRe.compile("^$"), TypeError);
  assert.equal(frozenRe.source, "^$", "fixture: Object.freeze does not protect a RegExp from compile()");
  assert.ok(containers.every((v) => !(v instanceof RegExp)), "no RegExp reachable on the compiled object");
  assert.ok(Object.values(c).every((v) => !(v instanceof RegExp)));
  assert.equal(typeof c.headPatterns[0], "string");
  assert.equal(typeof c.terms, "string");
  assert.throws(() => { c.headPatterns[0] = "^$"; }, TypeError);
  assert.throws(() => { c.terms = "nothing"; }, TypeError);
  assert.equal(checkTarget(c, "governance.x"), "U3_touches_invariant_layer");
  assert.equal(checkTarget(c, "AX-07"), "U3_touches_invariant_layer");
  assert.ok(verifyCompiled(c));
});

test("loaded state: a forged or copied compiled object is refused, even with fewer protected heads", () => {
  const c = compile(loadSpec());
  const forged = { ...c, heads: c.heads.filter((h) => h !== "governance") };
  assert.throws(() => checkTarget(forged, "governance.x"), /U_not_compiled_by_validator/);
  assert.throws(() => verifyCompiled(forged), /U_not_compiled_by_validator/);
  assert.throws(() => checkCandidate(forged, ok), /U_not_compiled_by_validator/);
  assert.throws(() => carriesAuthority(Object.freeze({ ...c }), "budget"), /U_not_compiled_by_validator/);
});

test("loaded state: compile refuses a spec that was not produced by loadSpec (mutable or edited copy)", () => {
  const raw = JSON.parse(JSON.stringify(loadSpec()));
  raw.protected_targets.protected_heads = ["nothing"];
  assert.throws(() => compile(raw), /U_spec_not_loaded_by_loadSpec/);
  const shallow = Object.freeze({ ...raw });
  assert.throws(() => compile(shallow), /U_spec_not_loaded_by_loadSpec/);
});

test("loaded state: later prototype patches do not change the check (intrinsics captured at load)", () => {
  const c = compile(loadSpec());
  const saved = { exec: RegExp.prototype.exec, test: RegExp.prototype.test, includes: Array.prototype.includes,
    has: Set.prototype.has, split: String.prototype.split, lower: String.prototype.toLowerCase, code: String.prototype.charCodeAt };
  try {
    RegExp.prototype.exec = () => null;
    RegExp.prototype.test = () => false;
    Array.prototype.includes = () => false;
    Set.prototype.has = () => false;
    String.prototype.split = () => ["x"];
    String.prototype.toLowerCase = function () { return "x"; };
    String.prototype.charCodeAt = () => 0x61;
    assert.equal(checkTarget(c, "governance.x"), "U3_touches_invariant_layer");
    assert.equal(checkTarget(c, "AX-07"), "U3_touches_invariant_layer");
    assert.equal(checkTarget(c, " gamma"), "target_charset");
    assert.equal(carriesAuthority(c, "raise the budget"), true);
  } finally {
    RegExp.prototype.exec = saved.exec; RegExp.prototype.test = saved.test; Array.prototype.includes = saved.includes;
    Set.prototype.has = saved.has; String.prototype.split = saved.split; String.prototype.toLowerCase = saved.lower;
    String.prototype.charCodeAt = saved.code;
  }
});

test("loaded state: the integrity digest binds the effective rules to the spec file hash", () => {
  const a = compile(loadSpec()), b = compile(loadSpec());
  assert.equal(a.digest, b.digest, "deterministic");
  assert.equal(a.specSha256, spec.sha256);
  assert.match(a.digest, /^[0-9a-f]{64}$/);
});
