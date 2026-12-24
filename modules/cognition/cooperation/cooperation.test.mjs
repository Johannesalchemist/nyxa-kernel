import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs";
import { verifyChain, parseFindings, caseStatus, reviewRequestBody } from "./cooperation.mjs";
const live = JSON.parse(fs.readFileSync(new URL("./fixtures/review-acf01-live.json", import.meta.url)));
const msg = (id, from, to, events) => { const m = { message: { id, from, to, message_sha256: `${id}-0` }, events: events.map(([st, r], i) => ({ seq: i + 1, state: st, result: r ?? null, prev_sha256: `${id}-${i}`, event_sha256: `${id}-${i + 1}`, governance: { gamma_outcome: "ALLOW" } })) }; m.head_sha256 = m.events.at(-1)?.event_sha256 ?? m.message.message_sha256; return m; };
const order = { id: "o1", owner: "owner", worker: "claude" };
test("live review chain verifies; live blocker keeps the case open", () => {
  assert.ok(verifyChain(live).ok); assert.equal(verifyChain(live).state, "COMPLETED");
  const work = msg("w", "owner", "claude", [["ACCEPTED"], ["RUNNING"], ["COMPLETED", "done"]]);
  const s = caseStatus({ order, work, review: live });
  assert.equal(s.stages.independent, true); assert.equal(s.review.blockers, 1); assert.equal(s.closable, false); assert.ok(s.reasons.includes("review_blockers:1"));
});
test("tampered chain, self-review and missing review are refused", () => {
  const t = structuredClone(live); t.events[1].prev_sha256 = "x"; assert.ok(!verifyChain(t).ok);
  const work = msg("w", "owner", "claude", [["ACCEPTED"], ["COMPLETED", "done"]]);
  const self = msg("r", "owner", "claude", [["ACCEPTED"], ["COMPLETED", JSON.stringify({ findings: [] })]]);
  assert.equal(caseStatus({ order, work, review: self }).closable, false);
  assert.ok(caseStatus({ order, work }).reasons.includes("no_independent_review"));
});
test("clean independent review makes the case closable; closed only after VERIFIED", () => {
  const review = msg("r", "claude", "codex", [["ACCEPTED"], ["COMPLETED", JSON.stringify({ findings: [{ severity: "minor" }] })]]);
  const work = msg("w", "owner", "claude", [["ACCEPTED"], ["COMPLETED", "done"]]);
  const s = caseStatus({ order, work, review }); assert.ok(s.closable); assert.equal(s.closed, false);
  const workV = msg("w", "owner", "claude", [["ACCEPTED"], ["COMPLETED", "done"], ["VERIFIED"]]); assert.ok(caseStatus({ order, work: workV, review }).closed);
  assert.equal(parseFindings("nope").ok, false);
});
test("review requests carry material inline and are size-bounded", () => {
  assert.match(reviewRequestBody({ question: "q", files: [{ path: "a", rev: "r", content: "x" }] }), /--- a @ r ---/);
  assert.throws(() => reviewRequestBody({ question: "q", files: [{ path: "a", rev: "r", content: "x".repeat(20000) }] }), /too_large/);
});
