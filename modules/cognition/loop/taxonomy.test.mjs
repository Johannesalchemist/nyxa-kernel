import test from "node:test"; import assert from "node:assert/strict";
import { CAUSES, attribute, record, reattribute, current, history, learningSignal, fromContinuity, fromACF, fromOrderExperience } from "./taxonomy.mjs";
const P = { at: "2026-12-02T00:00:00Z", by: "test" };
test("multiple causes with weights and per-cause confidence", () => {
  const a = attribute({ subject: "ep1", outcome: "failure", causes: [{ code: "false_analogy", weight: 2, confidence: 0.7 }, { code: "undersupply", weight: 1, confidence: 0.4 }], ...P });
  assert.equal(a.causes.length, 2); assert.equal(a.causes[0].code, "false_analogy"); assert.ok(Math.abs(a.causes[0].weight - 0.6667) < 1e-3);
});
test("successes are first-class", () => {
  const a = attribute({ subject: "ep2", outcome: "success", causes: [{ code: "apt_inhibition", weight: 1, confidence: 0.8 }], ...P });
  assert.deepEqual(learningSignal(a).causes.map((c) => c.code), ["apt_inhibition"]);
  assert.throws(() => attribute({ subject: "x", outcome: "success", causes: [{ code: "fixation", weight: 1, confidence: 1 }], ...P }), /polarity/);
});
test("solution knowledge cannot be evidence", () => {
  assert.throws(() => attribute({ subject: "x", outcome: "failure", causes: [{ code: "fixation", weight: 1, confidence: 1, evidence: { truth: "B" } }], ...P }), /solution_knowledge/);
  assert.throws(() => attribute({ subject: "x", outcome: "failure", causes: [{ code: "fixation", weight: 1, confidence: 1, evidence: { ctx: [{ meta: { gold: 1 } }] } }], ...P }), /solution_knowledge_as_evidence:gold/);
});
test("re-attribution is append-only and keeps history", () => {
  let log = record([], attribute({ subject: "ep3", outcome: "failure", causes: [{ code: "strategy", weight: 1, confidence: 0.3 }], ...P }));
  const first = log[0];
  log = reattribute(log, attribute({ subject: "ep3", outcome: "failure", causes: [{ code: "wrong_source", weight: 1, confidence: 0.8 }], at: "2026-12-03T00:00:00Z", by: "review" }), { reason: "delayed outcome" });
  assert.equal(log.length, 2); assert.deepEqual(log[0], first); assert.equal(current(log, "ep3").supersedes, first.id); assert.equal(history(log, "ep3").length, 2);
  assert.throws(() => record(log, first), /use_reattribute/); assert.throws(() => reattribute(log, first, {}), /reason/);
});
test("governance causes never become learning signal; unknown gives none", () => {
  const g = attribute({ subject: "g", outcome: "failure", causes: [{ code: "authorization", weight: 1, confidence: 1 }], ...P });
  assert.equal(learningSignal(g).learn, false); assert.equal(learningSignal(g).route, "governance_review");
  const u = attribute({ subject: "u", outcome: "unknown", causes: [{ code: "unknown", weight: 1, confidence: 1 }], ...P });
  assert.equal(learningSignal(u).learn, false);
});
test("legacy mappers are total and unambiguous", () => {
  for (const c of ["authorization", "infrastructure", "context", "strategy"]) assert.ok(CAUSES[fromContinuity(c)]);
  for (const m of ["overload", "undersupply", "trap", "srcswap", "fixation", "premature_closure", "response_bias"]) assert.ok(CAUSES[fromACF(m)]);
  assert.throws(() => fromContinuity("nope"));
  assert.equal(fromOrderExperience({ classification: "governance_hold_not_a_technical_error", governance: { gamma: "ESCALATE" } }).outcome, "unknown");
  assert.equal(fromOrderExperience({ classification: "success", verdict: "PASS" }).causes[0].code, "sound_strategy");
  assert.equal(fromOrderExperience({ classification: "failure", failedStages: ["governance", "execution"], execution: {} }).causes.length, 2);
});
