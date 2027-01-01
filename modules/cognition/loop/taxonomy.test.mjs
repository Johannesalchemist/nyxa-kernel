import test from "node:test"; import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { CAUSES, attribute, validateAttribution, learningSignal, fromContinuity, fromACF, fromOrderExperience } from "./taxonomy.mjs";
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
test("Codex recheck: stored attributions validate as-is; overflow and underflow are handled", () => {
  const mk = (w1, w2) => attribute({ subject: "e", outcome: "failure", causes: [{ code: "false_analogy", weight: w1, confidence: 0.5 }, { code: "undersupply", weight: w2, confidence: 0.5 }], ...P });
  for (const a of [mk(2, 1), mk(1, 3), mk(1, 7)]) assert.equal(validateAttribution(a).id, a.id);
  const big = mk(1e308, 1e308); assert.ok(big.causes.every((c) => c.weight === 0.5)); assert.equal(validateAttribution(big).id, big.id);
  assert.throws(() => mk(1, 100000), /weight_underflow/);
  const forged = { ...mk(2, 1) }; forged.causes = forged.causes.map((c) => ({ ...c, weight: 0.5 }));
  assert.throws(() => validateAttribution(forged), /attribution_not_canonical/);
});
test("Codex recheck 2: many equal causes round-trip (rounding tolerance scales with n)", () => {
  const causes = Array.from({ length: 1002 }, () => ({ code: "undersupply", weight: 1, confidence: 0.5 }));
  const a = attribute({ subject: "e", outcome: "failure", causes, ...P }); assert.equal(validateAttribution(a).id, a.id);
});
test("Codex recheck 3: stored form must be canonical (order, 4 decimals)", () => {
  const a = attribute({ subject: "e", outcome: "failure", causes: [{ code: "false_analogy", weight: 2, confidence: 0.5 }, { code: "undersupply", weight: 1, confidence: 0.5 }], ...P });
  const { id, ...b } = a; const dig = (o) => "att-" + createHash("sha256").update(JSON.stringify(o)).digest("hex").slice(0, 24);
  const rev = { ...b, causes: [...b.causes].reverse() }; assert.throws(() => validateAttribution({ ...rev, id: dig(rev) }), /not_canonical/);
  const fine = { ...b, causes: b.causes.map((c, i) => ({ ...c, weight: i ? 0.33333 : 0.66667 })) }; assert.throws(() => validateAttribution({ ...fine, id: dig(fine) }), /not_canonical/);
});
test("value-based leakage: known solution values are rejected under any key", () => {
  const mk = (evidence, solutionValues) => attribute({ subject: "e", outcome: "failure", causes: [{ code: "undersupply", weight: 1, confidence: 0.5, evidence }], ...P, solutionValues });
  assert.throws(() => mk({ note: "the answer is Paris" }, ["paris"]), /solution_knowledge_as_evidence:value/);
  assert.throws(() => mk({ hint: [{ x: 42 }] }, [42]), /value/);
  assert.throws(() => mk({ s: "  PARIS " }, ["Paris"]), /value/);
  assert.ok(mk({ note: "missing source" }, ["paris", 42]));
  assert.ok(mk({ n: 420 }, [42]));               // numbers: exact only
  assert.ok(mk({ note: "paris" }, []));           // no solution set given: key check only
  assert.throws(() => mk({}, "paris"), /solution_values_invalid/);
});
