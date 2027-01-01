import test from "node:test"; import assert from "node:assert/strict";
import { ridge, fitModel, fitSimCorrection, calibrateReconstruction, decideRoutes, evidencePassport, rng, gauss } from "./cee.mjs";

const K = 3;
function data(n, seed, { confounded = true } = {}) {
  const r = rng(seed); return Array.from({ length: n }, () => { const x = [gauss(r), gauss(r)];
    const a = confounded ? (x[0] > 0.3 ? (r() < 0.85 ? 1 : 0) : (r() < 0.2 ? 1 : (r() < 0.5 ? 2 : 0))) : Math.floor(r() * K);
    const y = x[0] + (a === 1 ? 1 + 0.8 * x[0] : a === 2 ? -0.5 : 0) + 0.1 * gauss(r); return { x, a, y, source: "real" }; });
}
const truth = (x, a) => x[0] + (a === 1 ? 1 + 0.8 * x[0] : a === 2 ? -0.5 : 0);
const cfMAE = (m, seed) => { const r = rng(seed); let s = 0; for (let i = 0; i < 300; i++) { const x = [gauss(r), gauss(r)], a = Math.floor(r() * K); s += Math.abs(m.predict(x, a) - truth(x, a)); } return s / 300; };

test("ridge recovers exact linear coefficients", () => {
  const X = [[1, 0], [1, 1], [1, 2], [1, 3]], y = [1, 3, 5, 7]; const b = ridge(X, y, null, 1e-9);
  assert.ok(Math.abs(b[0] - 1) < 1e-6 && Math.abs(b[1] - 2) < 1e-6);
});

test("weighted model beats additive on counterfactuals under confounding with action-specific effects", () => {
  const rows = data(600, 7); const add = fitModel("additive", rows, { K }), wtd = fitModel("weighted", rows, { K });
  assert.ok(cfMAE(wtd, 9) < cfMAE(add, 9) * 0.6, `${cfMAE(wtd, 9)} vs ${cfMAE(add, 9)}`);
});

test("simulator correction learns a linear bias from overlap points", () => {
  const r = rng(3); const ov = Array.from({ length: 60 }, () => { const x = [gauss(r), gauss(r)], a = Math.floor(r() * K); const y = truth(x, a);
    return { x, a, y, sim: y - (0.5 * x[1] + 0.3) }; });
  const c = fitSimCorrection(ov, { K }); const x = [0.2, 1.5]; assert.ok(Math.abs(c.correct(truth(x, 1) - (0.5 * 1.5 + 0.3), x, 1) - truth(x, 1)) < 0.05); assert.ok(c.sd < 0.05);
});

test("ACS leaves budget unspent when simulation is not expected to help, and spends it where it does", () => {
  const qs = Array.from({ length: 20 }, (_, i) => ({ x: [i, 0], a: 0 }));
  const predict = (x) => ({ mu: 0, sd: x[0] < 10 ? 0.01 : 1 }); const expectedRecErr = (sd) => 0.05 + sd;
  const good = decideRoutes(qs, { predict, expectedRecErr, simSd: 0.06, budget: 100 }); // certain half: gain 0.012 < minGain
  assert.equal(good.filter((r) => r.route === "simulate").length, 10); // only the uncertain half
  const bad = decideRoutes(qs, { predict, expectedRecErr, simSd: 5, budget: 100 });
  assert.equal(bad.filter((r) => r.route === "simulate").length, 0);  // unreliable simulator -> no simulation
  assert.equal(decideRoutes(qs, { predict, expectedRecErr, simSd: 0.05, budget: 3 }).filter((r) => r.route === "simulate").length, 3);
});

test("calibration is monotone and non-negative", () => {
  const f = calibrateReconstruction(Array.from({ length: 20 }, (_, i) => ({ sd: i / 20, err: 0.1 + i / 40 })));
  assert.ok(f(0) >= 0 && f(1) > f(0.1));
  const flat = calibrateReconstruction(Array.from({ length: 20 }, (_, i) => ({ sd: i / 20, err: 1 - i / 20 }))); assert.ok(flat(1) >= flat(0) - 1e-9);
});

test("Evidence Passport: complete, multi-seed, independent, synthetic never production-eligible", () => {
  const ok = { claim: "c", metric: "workMAE", effect: -0.01, ci: [-0.02, -0.005], seeds: [1, 2, 3], scenarios: ["S0"], dataProvenance: "synthetic",
    preregistrationSha256: "a".repeat(64), codeSha256: "b".repeat(64), evaluator: "evaluate.mjs", author: "claude", limits: ["synthetic"], uncertainty: 0.5 };
  assert.equal(evidencePassport(ok).productionEligible, false);
  assert.throws(() => evidencePassport({ ...ok, evaluator: "claude" }), /self_evaluation/);
  assert.throws(() => evidencePassport({ ...ok, seeds: [1] }), /multiple_seeds/);
  assert.throws(() => evidencePassport({ ...ok, preregistrationSha256: "x" }), /digests/);
});
