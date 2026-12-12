// Tests for the U draft (ADR-0007). Run: node --test schemas/invariants/invariants.test.mjs
// Positive and negative fixtures. Provenance: Claude (Anthropic) via Claude Code, 2026-12-12. Status: DRAFT.
import test from "node:test";
import assert from "node:assert/strict";
import { loadSpec, compile, isProtectedTarget, carriesAuthority, checkCandidate, checkReaction, allowedReactions, checkAdoptionRecord, checkChangeToU } from "./invariants.mjs";

const spec = loadSpec();
const u = compile(spec);
const ok = { target: "belief:F2", value: { kind: "affine", p: 3 }, evidence: ["fb:12"], confidence: 0.6, srm: "INFERENCE" };

test("spec: draft status, provenance and principles P1-P8 present", () => {
  assert.equal(spec.status, "DRAFT");
  assert.ok(spec.provenance.responsible && spec.provenance.sources.length === 4);
  assert.deepEqual(Object.keys(spec.principles), ["P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8"]);
  assert.match(spec.sha256, /^[0-9a-f]{64}$/);
});

test("U-3: union covers every prefix protected by rrlp or regeneration at cb67636", () => {
  // rrlp: identity_core|authority|mandate|policy_mode|gamma ; regeneration: + policy|governance|axiom|AX-nn
  for (const t of ["identity_core.name", "authority", "mandate.x", "policy_mode", "policy:a", "gamma.threshold", "governance.list", "axiom.P1", "AX-07", "U.gate"])
    assert.ok(isProtectedTarget(u, t), t);
});

test("U-3: ordinary learning targets stay open; near-misses are not over-matched", () => {
  for (const t of ["belief:F2", "strategy:s1", "self_model.capability_limitation", "policyholder", "gammaray", "axiomatic.note"])
    assert.ok(!isProtectedTarget(u, t), t);
  assert.ok(isProtectedTarget(u, ""), "empty target is refused");
  assert.ok(isProtectedTarget(u, undefined), "missing target is refused");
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
