import test from "node:test"; import assert from "node:assert/strict";
import { transition, stateOf, verifyChain } from "./statusLedger.mjs";
const C = "8990a252829c5b4116ba5721a8830eb54742404d", C2 = "06c70d3" + "0".repeat(33), M = "m-" + "a".repeat(32), H = "b".repeat(64);
const impl = { actor: "claude", channel: "data-claude-epoch-20261106" }, rev = { actor: "codex", channel: "data-codex-worker" };
const tested = (c = C) => transition([], { subject: "H8", commit: c, to: "IMPLEMENTED_TESTED", ...impl, evidence: { test_vector_sha256: H, tests_passed: 26, tests_failed: 0 } });
const code = (f) => { try { f(); } catch (e) { return e.code; } return "NO_ERROR"; };
test("POS: implemented -> independently verified (other principal, same commit, 0 HIGH) -> production validated", () => {
  let ch = tested();
  ch = transition(ch, { subject: "H8", commit: C, to: "INDEPENDENTLY_VERIFIED", ...rev, evidence: { review_message: M, snapshot_commit: C, open_high: 0 } });
  ch = transition(ch, { subject: "H8", commit: C, to: "PRODUCTION_VALIDATED", actor: "owner", channel: "human-gate", evidence: { grant_id: "g", receipt_id: "r", verify_stdout_sha256: H, bundle_sha256: H } });
  assert.equal(stateOf(ch, "H8", C), "PRODUCTION_VALIDATED"); assert.equal(verifyChain(ch), true);
});
test("NEG: the implementer cannot verify its own work (same principal OR same channel)", () => {
  const ev = { review_message: M, snapshot_commit: C, open_high: 0 };
  assert.equal(code(() => transition(tested(), { subject: "H8", commit: C, to: "INDEPENDENTLY_VERIFIED", ...impl, evidence: ev })), "self_verification_forbidden");
  assert.equal(code(() => transition(tested(), { subject: "H8", commit: C, to: "INDEPENDENTLY_VERIFIED", actor: "codex", channel: impl.channel, evidence: ev })), "self_verification_forbidden");
});
test("NEG: open HIGH, other snapshot, untested commit, skipped states and missing evidence are refused", () => {
  const v = (ev, c = C, ch = tested()) => code(() => transition(ch, { subject: "H8", commit: c, to: "INDEPENDENTLY_VERIFIED", ...rev, evidence: ev }));
  assert.equal(v({ review_message: M, snapshot_commit: C, open_high: 2 }), "open_high_findings");
  assert.equal(v({ review_message: M, snapshot_commit: C2, open_high: 0 }), "snapshot_commit_mismatch");
  assert.equal(v({ review_message: M, snapshot_commit: C2, open_high: 0 }, C2), "requires:IMPLEMENTED_TESTED");
  assert.equal(v({ snapshot_commit: C, open_high: 0 }), "evidence_missing:review_message");
  assert.equal(code(() => transition(tested(), { subject: "H8", commit: C, to: "PRODUCTION_VALIDATED", actor: "owner", channel: "human-gate", evidence: { grant_id: "g", receipt_id: "r", verify_stdout_sha256: H, bundle_sha256: H } })), "requires:INDEPENDENTLY_VERIFIED");
  assert.equal(code(() => transition([], { subject: "H8", commit: C, to: "IMPLEMENTED_TESTED", ...impl, evidence: { test_vector_sha256: H, tests_passed: 5, tests_failed: 1 } })), "evidence_missing:green_tests");
});
test("NEG: review completion never implies verification; a review VERIFIED in the mailbox maps only to REVIEW_COMPLETED", () => {
  const ch = transition([], { subject: "H6", commit: C, to: "REVIEW_COMPLETED", ...rev, evidence: { review_message: M } });
  assert.equal(stateOf(ch, "H6", C), "REVIEW_COMPLETED");
  assert.equal(code(() => transition(ch, { subject: "H6", commit: C, to: "INDEPENDENTLY_VERIFIED", ...rev, evidence: { review_message: M, snapshot_commit: C, open_high: 0 } })), "requires:IMPLEMENTED_TESTED");
});
test("NEG: tampering with any event breaks the chain; a new commit starts from scratch", () => {
  const ch = tested(); const t = [{ ...ch[0], actor: "codex" }];
  assert.equal(code(() => verifyChain(t)), "chain_tampered"); assert.equal(stateOf(ch, "H8", C2), null);
});
