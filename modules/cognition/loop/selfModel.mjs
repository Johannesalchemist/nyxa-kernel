// WP4a (ADR-0003): research self-model, reproduced from the runtime's read interface `nyxa_self_model_read`
// (domains identity, personality, self_model, current_state, belief, capability_limitation, goal, autobiographical,
// change_history). Observed 2026-12-02 (read-only): autobiographical is a hash-chained event list
// {seq, actor, eventType, occurredAt, source, srmTag, statement, eventHash, previousEventHash}; all other domains
// were empty/null. This is a SANDBOX copy of the data model only: no runtime write, no competing productive instance.
// Updates are allowed only from a passed independent evaluation and are reversible. Provenance: Claude Code.
import { createHash } from "node:crypto";
import { append, select } from "./store.mjs";
export const DOMAINS = Object.freeze(["identity", "personality", "self_model", "current_state", "belief", "capability_limitation", "goal", "autobiographical", "change_history"]);
export const RUNTIME_EVENT_FIELDS = Object.freeze(["seq", "actor", "eventType", "occurredAt", "source", "srmTag", "statement", "eventHash", "previousEventHash"]);
const SRM = ["FACT", "INFERENCE", "HYPOTHESIS", "UNKNOWN"];
const h = (o) => createHash("sha256").update(JSON.stringify(o)).digest("hex");

/** Validate a runtime self-model read result against the reproduced schema (used by fixtures and live checks). */
export function validateRuntimeRead(r) {
  const errs = [];
  for (const k of ["autobiographical", "beliefs", "capability_limitations", "change_history", "goals"]) if (!Array.isArray(r[k])) errs.push(`${k}_not_array`);
  for (const k of ["current_state", "identity", "personality", "self_model"]) if (!(k in r)) errs.push(`${k}_missing`);
  let prev = null;
  for (const e of r.autobiographical ?? []) {
    for (const f of RUNTIME_EVENT_FIELDS) if (!(f in e)) errs.push(`event_${e.seq}_missing_${f}`);
    if (prev && e.previousEventHash !== prev.eventHash) errs.push(`event_${e.seq}_chain_break`);
    prev = e;
  }
  return { ok: errs.length === 0, errs };
}

export function emptyResearchSelf() { return { v: 1, kind: "research_self_model", productive: false, beliefs: [], capability_limitations: [], strategies: {}, change_history: [] }; }
/** Current research self-model = fold of self_model entries in the store (append-only; revert = new entry). */
export function currentSelf(log) {
  let s = emptyResearchSelf();
  for (const e of select(log, "self_model")) { if (e.body.op === "revert") s = e.body.restored; else if (e.body.op === "update" || e.body.next) s = e.body.next ?? s; }   // calibration entries are not part of this fold
  return s;
}
/** Controlled update: only from a PASSED evaluation of the candidate it names; carries provenance; reversible. */
export function updateFromEvaluation(log, { candidateId, by, at }) {
  const ev = select(log, "evaluation", (b) => b.candidateId === candidateId).at(-1)?.body;
  if (!ev) throw Error("no_evaluation");
  if (!ev.pass) throw Error("evaluation_not_passed");
  const ee = select(log, "evaluation", (b) => b.candidateId === candidateId).at(-1), ce = select(log, "candidate", (b) => b.candidateId === candidateId)[0];
  if (!ce || ee.seq < ce.seq || ee.provenance.by === ce.provenance.by || ee.provenance.by !== ev.evaluator) throw Error("evaluation_not_independent");
  const cand = select(log, "candidate", (b) => b.candidateId === candidateId)[0].body;
  const prev = currentSelf(log);
  const next = structuredClone(prev);
  next.strategies[cand.parent] = { controls: cand.controls, fromCandidate: candidateId, evidence: { acc: ev.candidate.acc, baselineAcc: ev.baseline.acc, falseAlarm: ev.candidate.falseAlarm, evaluator: ev.evaluator } };
  next.beliefs.push({ srmTag: "INFERENCE", statement: `controls of ${cand.parent} improved on unseen tasks`, source: `evaluation:${candidateId}`, confidence: +Math.min(0.9, ev.candidate.acc).toFixed(2) });
  for (const a of cand.applied) next.capability_limitations.push({ srmTag: "INFERENCE", statement: `prone to ${a.cause}`, source: `candidate:${candidateId}` });
  next.change_history.push({ at, by, op: "update", candidateId, prevDigest: h(prev) });
  return append(log, { kind: "self_model", body: { op: "update", candidateId, prevDigest: h(prev), next }, provenance: { by, at } });
}
export function revert(log, { reason, by, at }) {
  const ups = select(log, "self_model"); if (!ups.length) throw Error("nothing_to_revert");
  const states = [emptyResearchSelf()]; for (const e of ups) states.push(e.body.op === "revert" ? e.body.restored : e.body.next);
  const restored = structuredClone(states.at(-2)); restored.change_history = [...states.at(-1).change_history, { at, by, op: "revert", reason }];
  return append(log, { kind: "self_model", body: { op: "revert", reason, restored }, provenance: { by, at } });
}
export { SRM };
