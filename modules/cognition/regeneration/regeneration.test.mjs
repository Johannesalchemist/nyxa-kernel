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
  assert.equal(ml.choose("*", 0), "d20");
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
