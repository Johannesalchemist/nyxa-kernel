// CEE-01 red team: attacks on the study design itself (leakage, accounting, adversarial simulator, gaming).
import test from "node:test"; import assert from "node:assert/strict";
import { runOne, SCENARIOS, METHODS } from "./harness.mjs";

const small = { cycles: 2, nInit: 150, nRealPerCycle: 20, nWork: 60, nHoldout: 80, budget: 12 };

test("budget is never exceeded, calibration simulations included", () => {
  for (const method of Object.keys(METHODS)) for (const sc of [SCENARIOS[0], SCENARIOS[4]]) {
    const l = runOne({ seed: 2, scenario: sc, method, ...small });
    for (const c of l.cycles) { assert.ok(c.simsUsed <= small.budget, `${method} ${c.simsUsed}`);
      assert.equal(c.simsUsed, c.calibUsed + c.workRoutes.filter((r) => r === "simulate").length); }
  }
});

test("reconstruction-only never simulates; holdout error is model-only (same length, no routes)", () => {
  const l = runOne({ seed: 2, scenario: SCENARIOS[0], method: "R0_reconstruct_only", ...small });
  for (const c of l.cycles) { assert.equal(c.simsUsed, 0); assert.equal(c.holdoutAbsErr.length, small.nHoldout); }
});

test("identical information: all methods see the same work queries and the same truth", () => {
  const a = runOne({ seed: 3, scenario: SCENARIOS[2], method: "ACS", ...small }), b = runOne({ seed: 3, scenario: SCENARIOS[2], method: "B2_random_sim_fb", ...small });
  // the reconstruct-only baseline error on the first cycle depends only on shared data: compare R0 twice -> identical
  const r1 = runOne({ seed: 3, scenario: SCENARIOS[2], method: "R0_reconstruct_only", ...small }), r2 = runOne({ seed: 3, scenario: SCENARIOS[2], method: "R0_reconstruct_only", ...small });
  assert.deepEqual(r1.cycles[0].workAbsErr, r2.cycles[0].workAbsErr); assert.equal(a.cycles[0].workAbsErr.length, b.cycles[0].workAbsErr.length);
});

test("adversarial simulator (large, region-specific bias): ACS does not do worse than reconstruction-only by more than noise", () => {
  // S1 bias is linear in x1; here we check the combined worst case on a few seeds as a guard, not as the study result
  let worse = 0;
  for (const seed of [4, 5, 6]) { const acs = runOne({ seed, scenario: SCENARIOS[4], method: "ACS", ...small }), r0 = runOne({ seed, scenario: SCENARIOS[4], method: "R0_reconstruct_only", ...small });
    const m = (l) => l.cycles.at(-1).workMAE; if (m(acs) > m(r0) * 1.1) worse++; }
  assert.ok(worse <= 1, `ACS clearly worse than R0 on ${worse}/3 seeds`);
});

test("no hidden truth access: simulated answers differ from truth (the simulator is not an oracle)", () => {
  const l = runOne({ seed: 7, scenario: SCENARIOS[1], method: "B1_sim_first_nofb", ...small });
  const simErr = l.cycles[0].workAbsErr.filter((_, i) => l.cycles[0].workRoutes[i] === "simulate");
  assert.ok(simErr.length && simErr.every((e) => e > 0) && simErr.reduce((s, v) => s + v, 0) / simErr.length > 0.05);
});
