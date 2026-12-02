// Theory of Self (functional, ADR-0003 follow-up): the research self-model makes VERIFIABLE predictions.
// Predictions are sealed (hash-committed) in the store BEFORE the outcomes they refer to are appended; scoring refuses
// any outcome that is not later in the chain than its prediction; predictions are never edited (append-only).
// No claims about subjective consciousness. Provenance: Claude Code, 2026-12-02.
import { createHash } from "node:crypto";
import { append, select } from "./store.mjs";
const sha = (o) => createHash("sha256").update(JSON.stringify(o)).digest("hex");

/** Commit a batch of predictions {id, context, strategy, pSuccess} under a model version; returns the sealed batch digest. */
export function commitPredictions(log, { batchId, modelVersion, predictions, by, at }) {
  if (select(log, "prediction", (b) => b.batchId === batchId).length) throw Error("batch_exists");
  for (const p of predictions) if (!(p.pSuccess >= 0 && p.pSuccess <= 1) || !p.id) throw Error("prediction_invalid");
  const seal = sha({ batchId, modelVersion, predictions });
  return { log: append(log, { kind: "prediction", body: { batchId, modelVersion, n: predictions.length, predictions, seal }, provenance: { by, at } }), seal };
}
/** Score a sealed batch against outcomes {id, success} recorded AFTER the batch. Scorer must differ from predictor. */
export function scorePredictions(log, { batchId, scorer, by, at, bins = 5 }) {
  const e = select(log, "prediction", (b) => b.batchId === batchId)[0]; if (!e) throw Error("unknown_batch");
  if (!scorer || scorer === e.provenance.by) throw Error("scorer_must_be_independent");
  const { predictions, seal, modelVersion } = e.body;
  if (sha({ batchId, modelVersion, predictions }) !== seal) throw Error("prediction_tampered");
  const outEntries = select(log, "outcome", (b) => b.batchId === batchId);
  if (outEntries.some((o) => o.seq <= e.seq)) throw Error("outcome_not_after_prediction");
  if (!outEntries.length) throw Error("no_outcomes_recorded");
  const O = new Map(outEntries.flatMap((o) => o.body.items).map((o) => [o.id, o.success]));
  const pairs = predictions.filter((p) => O.has(p.id) && O.get(p.id) !== null).map((p) => [p.pSuccess, O.get(p.id) ? 1 : 0]);
  if (!pairs.length) throw Error("no_scorable_outcomes");
  const brier = pairs.reduce((s, [p, y]) => s + (p - y) ** 2, 0) / pairs.length;
  const base = pairs.reduce((s, [, y]) => s + y, 0) / pairs.length;
  const brierBase = pairs.reduce((s, [, y]) => s + (base - y) ** 2, 0) / pairs.length;
  let ece = 0; const table = [];
  for (let b = 0; b < bins; b++) { const inb = pairs.filter(([p]) => Math.min(bins - 1, Math.floor(p * bins)) === b); if (!inb.length) continue;
    const mp = inb.reduce((s, [p]) => s + p, 0) / inb.length, my = inb.reduce((s, [, y]) => s + y, 0) / inb.length; ece += inb.length / pairs.length * Math.abs(mp - my); table.push({ bin: b, n: inb.length, predicted: +mp.toFixed(3), observed: +my.toFixed(3) }); }
  const result = { batchId, seal, n: pairs.length, unscored: predictions.length - pairs.length, brier: +brier.toFixed(4), brierClimatology: +brierBase.toFixed(4), skill: +(1 - brier / brierBase).toFixed(4), ece: +ece.toFixed(4), calibration: table, scorer };
  return { log: append(log, { kind: "prediction_score", body: result, provenance: { by, at } }), result };
}
/** Outcomes for a batch go into the store as one entry, after the sealed prediction. */
export function recordBatchOutcomes(log, { batchId, items, by, at }) {
  if (!select(log, "prediction", (b) => b.batchId === batchId).length) throw Error("predict_before_outcome");
  return append(log, { kind: "outcome", body: { batchId, items }, provenance: { by, at } });
}
