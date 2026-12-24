import test from "node:test"; import assert from "node:assert/strict";
import { verify } from "../loop/store.mjs";
import { selectTargets, dampen, restore, effectiveWeight, activeOverlays, detectFixation, detectContamination, detectOverload, createMetaLearner } from "./regeneration.mjs";
import { governedFreehand } from "./freehand.mjs";
import { propose } from "../rrlp/rrlp.mjs";
const P = { by: "claude", at: "2026-12-08T00:00:00.000Z" };
const items = Array.from({ length: 10 }, (_, i) => ({ id: `m${i}`, weight: (i + 1) / 10, uses: i % 3 })).concat([{ id: "identity_core.name", weight: 1, uses: 9 }]);

test("CRG-U1 20% selection, highest influence, protected never selected", () => {
  const t = selectTargets(items, { fraction: 0.2 }); assert.equal(t.length, 2); assert.ok(!t.includes("identity_core.name"));
  assert.deepEqual(t, ["m8", "m5"]); // influence = weight*(1+uses): m8=2.7, m5=1.8
});
test("CRG-U2 dampening is reversible, context-scoped, time-bounded; base untouched; chain valid", () => {
  let log = dampen([], { ids: ["m9"], factor: 0.5, duration: 3, context: "c1", reason: "fixation", step: 10, ...P });
  assert.equal(effectiveWeight(log, "m9", 1, { step: 11, context: "c1" }), 0.5);
  assert.equal(effectiveWeight(log, "m9", 1, { step: 11, context: "c2" }), 1);
  assert.equal(effectiveWeight(log, "m9", 1, { step: 13, context: "c1" }), 1);
  log = restore(log, { ids: ["m9"], reason: "recovered", step: 12, ...P });
  assert.equal(effectiveWeight(log, "m9", 1, { step: 12, context: "c1" }), 1);
  assert.equal(activeOverlays(log, 12).length, 0); assert.ok(verify(log).ok);
  assert.throws(() => dampen([], { ids: ["identity_core.name"], factor: 0.5, duration: 1, reason: "x", step: 0, ...P }), /protected/);
  assert.throws(() => dampen([], { ids: ["m1"], factor: 0, duration: 1, reason: "x", step: 0, ...P }), /factor_range/);
});
test("CRG-U3 detectors", () => {
  const h = [{ strategy: "s", score: 0.5 }, { strategy: "s", score: 0.5 }, { strategy: "s", score: 0.49 }, { strategy: "s", score: 0.5 }];
  assert.equal(detectFixation(h, {}).fixated, true);
  assert.equal(detectFixation(h.map((x, i) => ({ ...x, score: i })), {}).fixated, false);
  assert.equal(detectContamination([{ context: "a" }, { context: "b" }, { context: "b" }], "a", {}).contaminated, true);
  assert.equal(detectOverload({ activeItems: 70, budgetItems: 64, steps: 1, budgetSteps: 10 }).overloaded, true);
});
test("CRG-U4 meta-learner learns preference; result is only an RRLP L4 candidate needing eval+gamma", () => {
  const ml = createMetaLearner(["d10", "d20", "d40"]);
  for (let i = 0; i < 30; i++) { ml.update("d20", true); ml.update("d40", false); ml.update("d10", i % 2 === 0); }
  assert.equal(ml.choose(0), "d20");
  const log = propose([], ml.toCandidate("crg-pref-1", ["crg-01-run"]), P);
  assert.equal(log[0].body.layer, "L4");
});
test("CRG-U5 governed FreeHand: evidence only, cannot act, memory unchanged, bounded by meter", () => {
  let r = 0; const rng = () => ((r = (r * 9301 + 49297) % 233280) / 233280);
  const out = governedFreehand({ problem: "p", memoryIds: ["a", "b", "c"], rng, budget: { maxSteps: 5 },
    propose: ({ view }, g) => ({ candidate: view[Math.floor(g() * view.length)], drop: [view[0]] }), evaluate: (c) => (c === "c" ? 1 : 0) });
  assert.equal(out.kind, "evidence"); assert.equal(out.tried, 5); assert.deepEqual(out.grants, []);
  assert.throws(() => governedFreehand({ problem: "p", memoryIds: ["a"], rng, propose: () => ({ candidate: "a", tool: "bash" }), evaluate: () => 0 }), /cannot_act/);
});

// Regressions for Codex review m-38f91632 (2026-12-08), part 1 findings 1-5.
test("CRG-R1 freehand: budgets validated before any callback; no evaluation beyond context budget", () => {
  let calls = 0; const propose = () => { calls++; return { candidate: 1 }; };
  assert.throws(() => governedFreehand({ problem: "p", memoryIds: ["a"], propose, evaluate: () => 0, budget: { maxSteps: 0 } }), /budget_range/);
  assert.throws(() => governedFreehand({ problem: "p", memoryIds: ["a", "b", "c"], propose, evaluate: () => 0, budget: { maxContext: 2 } }), /context_over_budget/);
  assert.equal(calls, 0);
  let evals = 0; const r = governedFreehand({ problem: "p", memoryIds: ["a"], propose: () => ({ candidate: 1, keep: ["a"] }), evaluate: () => ++evals, budget: { maxSteps: 3 } });
  assert.equal(r.tried, 3); assert.equal(evals, 3);
});
test("CRG-R2 restore is per id and not retroactive; activeOverlays agrees with effectiveWeight", () => {
  let log = dampen([], { ids: ["A", "B"], factor: 0.5, duration: 10, reason: "t", step: 0, ...P });
  log = restore(log, { ids: ["A"], reason: "r", step: 5, ...P });
  assert.equal(effectiveWeight(log, "A", 1, { step: 3 }), 0.5);   // before the restore: still dampened
  assert.equal(effectiveWeight(log, "A", 1, { step: 6 }), 1);
  assert.equal(effectiveWeight(log, "B", 1, { step: 6 }), 0.5);
  assert.deepEqual(activeOverlays(log, 6).map((o) => o.ids), [["B"]]);
  assert.deepEqual(activeOverlays(log, 3).map((o) => o.ids), [["A", "B"]]);
});
test("CRG-R3 overlay writes validate schema; restore cannot touch protected ids", () => {
  assert.throws(() => restore([], { reason: "r", step: 1, ...P }), /ids_invalid/);
  assert.throws(() => dampen([], { ids: ["x"], factor: 0.5, duration: 2, reason: "t", step: -1, ...P }), /step_invalid/);
  assert.throws(() => restore([], { ids: ["identity_core.self"], reason: "r", step: 1, ...P }), /protected_item_refused/);
});
test("CRG-R4 detector and meta-learner edge cases", () => {
  const h = Array.from({ length: 4 }, () => ({ strategy: "constructor", score: 0 }));
  assert.equal(detectFixation(h).fixated, true);
  assert.equal(detectContamination([{ context: "*" }], "c0").share, 0);
  assert.throws(() => detectOverload({ activeItems: 1, budgetItems: 0, steps: 1, budgetSteps: 1 }), /budget_range/);
  assert.throws(() => createMetaLearner([]), /strategies_required/);
  assert.throws(() => createMetaLearner(["a"]).update("toString", true), /strategy_unknown/);
  const picks = new Set(); let x = 0; const ml = createMetaLearner(["a", "b", "c"], { rng: () => ((x = (x * 9301 + 49297) % 233280) / 233280) });
  for (let i = 0; i < 30; i++) picks.add(ml.choose());
  assert.ok(picks.size > 1, "random tie-break explores");
});

test("CRG-R2 v2.2 isolation: frozen inputs, sync only, finite scores, plain outputs, wall-clock budget", () => {
  const mem = ["a", "b"];
  governedFreehand({ problem: { q: 1 }, memoryIds: mem, budget: { maxSteps: 1 }, evaluate: () => 0,
    propose: (ctx) => { assert.throws(() => { ctx.view.push("x"); }); assert.throws(() => { ctx.problem.q = 2; }); return { candidate: 1 }; } });
  assert.deepEqual(mem, ["a", "b"]);
  assert.throws(() => governedFreehand({ problem: "p", memoryIds: ["a"], propose: async () => ({ candidate: 1 }), evaluate: () => 0 }), /async_refused/);
  assert.throws(() => governedFreehand({ problem: "p", memoryIds: ["a"], propose: () => ({ candidate: 1 }), evaluate: async () => 0 }), /async_refused/);
  assert.throws(() => governedFreehand({ problem: "p", memoryIds: ["a"], propose: () => ({ candidate: 1 }), evaluate: () => NaN }), /score_invalid/);
  assert.throws(() => governedFreehand({ problem: "p", memoryIds: ["a"], propose: () => ({ candidate: () => 1 }), evaluate: () => 0 }), /non_plain/);
  assert.throws(() => governedFreehand({ problem: "p", memoryIds: ["a"], propose: 1, evaluate: () => 0 }), /callbacks_required/);
  let t = 0; const r = governedFreehand({ problem: "p", memoryIds: ["a"], now: () => (t += 600), budget: { maxSteps: 50, maxMs: 2000 },
    propose: () => ({ candidate: 1 }), evaluate: () => 1 });
  assert.equal(r.stop, "time_budget"); assert.ok(r.tried < 50);
});
