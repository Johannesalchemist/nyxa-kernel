// ADR-0006 enforced: separate status states per (subject, commit), each only with its evidence, in a hash-chained append-only
// ledger. INDEPENDENTLY_VERIFIED can never be set by the implementer (principal OR channel) and only for the very commit that
// was tested and snapshotted, with zero open HIGH findings. PRODUCTION_VALIDATED needs a human-gate grant + admin receipt.
// Pure and deterministic: callers persist the returned chain (e.g. as shared records); verifyChain() detects tampering.
// Lessons: docs/lessons (L-STATUS). Provenance: Claude Code, 2026-12-09.
import { createHash } from "node:crypto";
export const STATES = Object.freeze(["REVIEW_COMPLETED", "IMPLEMENTED_TESTED", "INDEPENDENTLY_VERIFIED", "PRODUCTION_VALIDATED"]);
const sha = (o) => createHash("sha256").update(JSON.stringify(o)).digest("hex");
const HEX40 = /^[0-9a-f]{40}$/, MSG = /^m-[0-9a-f]{32}$/, HEX64 = /^[0-9a-f]{64}$/;
const fail = (code) => { const e = new Error(code); e.code = code; throw e; };
/** Latest state per commit for one subject, from a verified chain. */
export function stateOf(chain, subject, commit) {
  let s = null; for (const e of chain) if (e.subject === subject && e.commit === commit) s = e.to; return s;
}
// m-5344f3e5 HIGH: EVERY test attester of this subject+commit is an implementer; independence is checked against all of them.
function implementersOf(chain, subject, commit) { return chain.filter((e) => e.subject === subject && e.commit === commit && e.to === "IMPLEMENTED_TESTED"); }
export function verifyChain(chain) {
  let prev = null;
  for (const e of chain) { const { event_sha256, ...rest } = e; if (rest.prev_sha256 !== prev || sha(rest) !== event_sha256) fail("chain_tampered"); prev = event_sha256; }
  return true;
}
/** Returns the chain extended by one event, or throws {code}. actor = authenticated principal, channel = server-derived channel. */
export function transition(chain, { subject, commit, to, actor, channel, evidence = {}, at }) {
  verifyChain(chain);
  if (typeof subject !== "string" || !subject || subject.length > 128) fail("subject_invalid");
  if (!HEX40.test(commit ?? "")) fail("commit_invalid");
  if (!STATES.includes(to)) fail("state_unknown");
  if (!actor || !channel) fail("actor_unauthenticated");
  const cur = stateOf(chain, subject, commit); const impls = implementersOf(chain, subject, commit);
  switch (to) {
    case "REVIEW_COMPLETED":
      if (!MSG.test(evidence.review_message ?? "")) fail("evidence_missing:review_message");
      if (cur && cur !== "REVIEW_COMPLETED") fail("transition_backwards");
      break;
    case "IMPLEMENTED_TESTED":
      if (!HEX64.test(evidence.test_vector_sha256 ?? "")) fail("evidence_missing:test_vector_sha256");
      if (!(evidence.tests_failed === 0 && evidence.tests_passed > 0)) fail("evidence_missing:green_tests");
      if (cur === "INDEPENDENTLY_VERIFIED" || cur === "PRODUCTION_VALIDATED") fail("transition_backwards");
      break;
    case "INDEPENDENTLY_VERIFIED":
      if (cur !== "IMPLEMENTED_TESTED" || impls.length === 0) fail("requires:IMPLEMENTED_TESTED");
      if (impls.some((i) => actor === i.actor || channel === i.channel)) fail("self_verification_forbidden");
      if (!MSG.test(evidence.review_message ?? "")) fail("evidence_missing:review_message");
      if (evidence.snapshot_commit !== commit) fail("snapshot_commit_mismatch");
      if (evidence.open_high !== 0) fail("open_high_findings");
      break;
    case "PRODUCTION_VALIDATED":
      if (cur !== "INDEPENDENTLY_VERIFIED") fail("requires:INDEPENDENTLY_VERIFIED");
      if (!evidence.grant_id || !evidence.receipt_id) fail("evidence_missing:human_gate");
      if (!HEX64.test(evidence.verify_stdout_sha256 ?? "")) fail("evidence_missing:verify");
      if (!HEX64.test(evidence.bundle_sha256 ?? "")) fail("evidence_missing:bundle_sha256");
      if (impls.some((i) => actor === i.actor || channel === i.channel)) fail("self_validation_forbidden");
      break;
  }
  const rest = { subject, commit, to, actor, channel, evidence, at: at ?? new Date().toISOString(), prev_sha256: chain.length ? chain[chain.length - 1].event_sha256 : null };
  return [...chain, { ...rest, event_sha256: sha(rest) }];
}
