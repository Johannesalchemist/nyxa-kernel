import test from "node:test"; import assert from "node:assert/strict";
import { governedFreehandIsolated as iso } from "./freehandIsolated.mjs";
const base = { problem: "p", memoryIds: ["a", "b"], evaluateSrc: "(c) => c", budget: { maxSteps: 3 } };
const fast = { hardMs: 1500 };
test("CRG-R3 isolated: normal run returns evidence only", async () => {
  const r = await iso({ ...base, proposeSrc: "(ctx, rng) => ({ candidate: rng() })", limits: fast });
  assert.equal(r.ok, true); assert.equal(r.out.kind, "evidence"); assert.equal(r.out.tried, 3); assert.deepEqual(r.out.grants, []);
});
test("CRG-R3 isolated: synchronous endless loop is preempted", async () => {
  const t0 = Date.now(); const r = await iso({ ...base, proposeSrc: "() => { for(;;){} }", limits: fast });
  assert.equal(r.ok, false); assert.equal(r.error, "hard_deadline_preempted"); assert.ok(Date.now() - t0 < 4000);
});
test("CRG-R3 isolated: no process/require/import/fetch/globalThis escape, no eval/Function", async () => {
  for (const src of ["() => ({ candidate: process.pid })", "() => ({ candidate: require('fs') })", "() => ({ candidate: fetch })",
    "() => ({ candidate: eval('1') })", "() => ({ candidate: Function('return process')() })",
    "() => ({ candidate: (()=>{}).constructor('return process')() })", "() => ({ candidate: import('fs') })"]) {
    const r = await iso({ ...base, proposeSrc: src, limits: fast });
    assert.equal(r.ok, false, src);
  }
});
test("CRG-R3 isolated: closures refused, oversized input refused, heap bounded, thenable refused", async () => {
  assert.equal((await iso({ ...base, proposeSrc: () => ({}) })).error, "callbacks_must_be_source");
  assert.equal((await iso({ ...base, memoryIds: Array(20000).fill("xxxx"), proposeSrc: "()=>({candidate:1})" })).error, "input_over_budget");
  const h = await iso({ ...base, proposeSrc: "() => { const a=[]; for(;;) a.push(new Array(1e5).fill(1)); }", limits: { hardMs: 2500 } });
  assert.equal(h.ok, false);
  const p = await iso({ ...base, proposeSrc: "() => ({ then(){} })", limits: fast });
  assert.equal(p.ok, false); assert.match(p.error, /async_refused/);
});
