import test from "node:test"; import assert from "node:assert/strict";
import { commitPredictions, recordBatchOutcomes, scorePredictions, calibrationCorrection, applyCalibration } from "./prediction.mjs";
import { select, verify } from "./store.mjs";
const P = Array.from({ length: 40 }, (_, i) => ({ id: `t${i}`, pSuccess: i % 2 ? 0.7 : 0.3 }));
const O = P.map((p, i) => ({ id: p.id, success: i % 2 ? i % 4 !== 1 : i % 8 === 0 }));
const base = () => { const { log } = commitPredictions([], { batchId: "b1", modelVersion: "sm1", predictions: P, by: "self", at: "t0" }); return log; };
test("outcome before prediction is refused", () => assert.throws(() => recordBatchOutcomes([], { batchId: "b1", items: O, by: "env", at: "t" }), /predict_before_outcome/));
test("predictor cannot score itself", () => { const l = recordBatchOutcomes(base(), { batchId: "b1", items: O, by: "env", at: "t1" });
  assert.throws(() => scorePredictions(l, { batchId: "b1", scorer: "self", by: "self", at: "t2" }), /independent/); });
test("tampered prediction is detected", () => { const l = recordBatchOutcomes(base(), { batchId: "b1", items: O, by: "env", at: "t1" });
  l[0].body.predictions[0].pSuccess = 0.99; assert.ok(!verify(l).ok); assert.throws(() => scorePredictions(l, { batchId: "b1", scorer: "ev", by: "ev", at: "t2" }), /tampered/); });
test("batch cannot be re-committed (no retroactive change)", () => assert.throws(() => commitPredictions(base(), { batchId: "b1", modelVersion: "sm2", predictions: P, by: "self", at: "t3" }), /batch_exists/));
test("score -> traceable calibration correction; originals unchanged", () => {
  let l = recordBatchOutcomes(base(), { batchId: "b1", items: O, by: "env", at: "t1" });
  const r = scorePredictions(l, { batchId: "b1", scorer: "ev", by: "ev", at: "t2" }); l = r.log;
  l = calibrationCorrection(l, { batchId: "b1", by: "self", at: "t3" }); assert.ok(verify(l).ok);
  const cal = select(l, "self_model").at(-1).body; assert.equal(cal.scoreSeal, r.result.seal); assert.equal(cal.version, 1);
  assert.deepEqual(select(l, "prediction")[0].body.predictions, P);
  assert.ok(Math.abs(applyCalibration(0.7, cal) - 0.6) < 1e-9); });
test("duplicate/unknown outcomes and second outcome entry are refused", () => {
  assert.throws(() => recordBatchOutcomes(base(), { batchId: "b1", items: [O[0], O[0]], by: "env", at: "t" }), /duplicate/);
  assert.throws(() => recordBatchOutcomes(base(), { batchId: "b1", items: [{ id: "zz", success: true }], by: "env", at: "t" }), /unknown_id/);
  const l = recordBatchOutcomes(base(), { batchId: "b1", items: O, by: "env", at: "t" });
  assert.throws(() => recordBatchOutcomes(l, { batchId: "b1", items: O, by: "env", at: "t" }), /batch_closed/); });
test("skill against pre-fixed climatology reported; degenerate base gives null", () => {
  const l = recordBatchOutcomes(base(), { batchId: "b1", items: O, by: "env", at: "t" });
  const r = scorePredictions(l, { batchId: "b1", scorer: "ev", by: "ev", at: "t2", climatologyFixed: 0.5 }).result; assert.equal(r.brierFixed, 0.25);
  const l2 = recordBatchOutcomes(base(), { batchId: "b1", items: O.map((o) => ({ ...o, success: true })), by: "env", at: "t" });
  assert.equal(scorePredictions(l2, { batchId: "b1", scorer: "ev", by: "ev", at: "t2" }).result.skill, null); });
test("non-boolean outcome is refused (no truthiness scoring)", () => assert.throws(() => recordBatchOutcomes(base(), { batchId: "b1", items: [{ id: "t0", success: "yes" }], by: "env", at: "t" }), /not_boolean/));
