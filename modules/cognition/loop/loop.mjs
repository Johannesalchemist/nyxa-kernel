// WP3/WP5 (ADR-0003): cognitive loop core, shadow only.
// decision(+expectation) → outcome(s, incl. delayed) → attribution (taxonomy) → strategy correction candidate
// → independent evaluation on unseen tasks → controlled research self-model update. Pure functions over the store.
// No runtime write, no memory promotion, no mandate. Provenance: Claude Code, 2026-12-02.
import { append, select } from "./store.mjs";
import { attribute, learningSignal , validateAttribution } from "./taxonomy.mjs";
import { assertGovernanceUnchanged } from "../strategy-evolution/strategyEvolution.mjs";

export const CONTROLS = Object.freeze({ budget: 200, threshold: 0.5, analogy: 0.5, directEvidence: 1.0, sourceGate: "lax", restart: false, counterCheck: false, abstain: false });
// Cause → bounded control adjustment (the learnable direction, not content). Success causes reinforce.
const ADJUST = {
  overload: (c) => ({ budget: Math.max(60, Math.round(c.budget * 0.75)) }),
  undersupply: (c) => ({ budget: Math.min(600, Math.round(c.budget * 1.25)), abstain: true }),
  false_analogy: (c) => ({ analogy: +Math.max(0, c.analogy - 0.25).toFixed(2) }),
  wrong_source: () => ({ sourceGate: "strict" }),
  wrong_focus: () => ({ restart: true }),
  fixation: () => ({ restart: true }),
  premature_closure: () => ({ counterCheck: true }),
  response_bias: (c) => ({ threshold: +Math.min(0.9, c.threshold + 0.1).toFixed(2) }),
  context_gap: (c) => ({ budget: Math.min(600, Math.round(c.budget * 1.1)) }),
  strategy: () => ({}),
};

export function recordDecision(log, { decisionId, episodeId, strategyId, controls, expectation, by, at }) {
  if (!expectation || !["prediction", "confidence"].every((k) => k in expectation)) throw Error("expectation_required");
  if (!(expectation.confidence >= 0 && expectation.confidence <= 1)) throw Error("expectation_confidence_invalid");
  if (select(log, "decision", (b) => b.decisionId === decisionId).length) throw Error("decision_exists");
  return append(log, { kind: "decision", body: { decisionId, episodeId, strategyId, controls: { ...CONTROLS, ...controls }, expectation }, provenance: { by, at } });
}
/** Outcomes may arrive later and repeatedly (delayed effects); each is a new linked entry, nothing is edited. */
export function recordOutcome(log, { decisionId, result, correct, delayed = false, cost = null, by, at }) {
  if (!select(log, "decision", (b) => b.decisionId === decisionId).length) throw Error("unknown_decision");
  if (![true, false, null].includes(correct)) throw Error("correct_must_be_bool_or_null");
  return append(log, { kind: "outcome", body: { decisionId, result, correct, delayed, cost }, provenance: { by, at } });
}
/** Linked view: expectation vs. final (latest) outcome; signal only once an outcome exists. */
export function linked(log, decisionId) {
  const d = select(log, "decision", (b) => b.decisionId === decisionId)[0]?.body; if (!d) throw Error("unknown_decision");
  const outs = select(log, "outcome", (b) => b.decisionId === decisionId).map((e) => e.body);
  const final = outs.at(-1) ?? null;
  const surprise = final && final.correct !== null ? +(Number(final.correct) - d.expectation.confidence).toFixed(3) : null;
  return { decision: d, outcomes: outs, final, ready: !!final && final.correct !== null, surprise };
}
/** Canonical attribution path. First attribution = version 1; every later one MUST go through reattribute (reason required). */
export function recordAttribution(log, att, { by, at, solutionValues = [] }) {
  if (latestAttribution(log, att.subject)) throw Error("use_reattribute");
  att = validateAttribution(att, { solutionValues });
  return append(log, { kind: "attribution", body: { ...att, version: 1, supersedes: null, reason: "initial" }, provenance: { by, at } });
}
export function reattribute(log, att, { reason, by, at, solutionValues = [] }) {
  if (!reason) throw Error("reason_required");
  const prior = latestAttribution(log, att.subject); if (!prior) throw Error("nothing_to_reattribute");
  att = validateAttribution(att, { solutionValues });
  return append(log, { kind: "attribution", body: { ...att, version: prior.body.version + 1, supersedes: prior.body.id, reason }, provenance: { by, at } });
}
export function latestAttribution(log, subject) { return select(log, "attribution", (b) => b.subject === subject).at(-1) ?? null; }
export function attributionHistory(log, subject) { return select(log, "attribution", (b) => b.subject === subject).map((e) => e.body); }

/** Strategy correction: aggregate weighted learning signals (failures AND successes) of one strategy into a control delta. */
export function proposeCorrection(log, { strategyId, minEvidence = 2, by, at }) {
  assertGovernanceUnchanged();
  const decs = select(log, "decision", (b) => b.strategyId === strategyId);
  const fail = {}, succ = {}; let base = CONTROLS, n = 0;
  for (const e of decs) {
    const d = e.body; const l = linked(log, d.decisionId); if (!l.ready) continue;
    const a = latestAttribution(log, d.decisionId)?.body; if (!a) continue;
    const s = learningSignal(a); if (!s.learn) continue;
    base = d.controls; n++;
    for (const c of s.causes) (a.outcome === "success" ? succ : fail)[c.code] = ((a.outcome === "success" ? succ : fail)[c.code] ?? 0) + c.w;
  }
  const ranked = Object.entries(fail).filter(([, w]) => w > 0).sort((x, y) => y[1] - x[1]);
  if (n < minEvidence || !ranked.length) return { log, candidate: null, why: n < minEvidence ? "insufficient_evidence" : "no_failure_cause" };
  for (const k of Object.keys(base)) if (!(k in CONTROLS)) throw Error(`control_not_learnable:${k}`);   // learning may only touch declared cognitive controls, never governance
  let controls = { ...base }; const applied = [];
  for (const [code, w] of ranked) { if (w < 0.5 * ranked[0][1]) break; const f = ADJUST[code]; if (!f) continue; const delta = f(controls); if (Object.keys(delta).length) { controls = { ...controls, ...delta }; applied.push({ cause: code, delta, weight: +w.toFixed(3) }); } }
  const candidate = { candidateId: `cand-${strategyId}-${log.length}`, parent: strategyId, controls, applied, keptBecauseSuccessful: Object.keys(succ), evidenceDecisions: n, status: "shadow_candidate" };
  return { log: append(log, { kind: "candidate", body: candidate, provenance: { by, at } }), candidate };
}

/** Independent evaluation on unseen tasks. Evaluator identity must differ from proposer; tasks must be disjoint from training. */
export function evaluate(log, { candidateId, tasks, trainTaskIds = [], run, evaluator, proposer, falseAlarmMargin = 0.05, by, at }) {
  const ce = select(log, "candidate", (b) => b.candidateId === candidateId)[0]; if (!ce) throw Error("unknown_candidate"); const cand = ce.body;
  // identities from the STORE, not from the caller (Codex cip-review-full-1 BLOCKER): proposer = candidate author, writer = evaluator
  const storedProposer = ce.provenance.by;
  if (!evaluator || evaluator === storedProposer || evaluator === proposer || by !== evaluator) throw Error("evaluator_must_be_independent");
  // unseen = disjoint from caller-declared AND from every episode the store has decisions for
  const train = new Set([...trainTaskIds, ...select(log, "decision").map((e) => e.body.episodeId), ...select(log, "decision").map((e) => e.body.decisionId), ...select(log, "episode").flatMap((e) => [e.body.subject, e.body.eventHash].filter(Boolean))]);
  const leak = tasks.filter((t) => train.has(t.id)); if (leak.length) throw Error("test_tasks_not_unseen");
  const parent = select(log, "decision", (b) => b.strategyId === cand.parent).at(-1)?.body.controls ?? CONTROLS;
  const score = (controls) => { let ok = 0, fa = 0, neg = 0, unk = 0; for (const t of tasks) { const r = run(t, controls); if (r.correct === null) unk++; else if (r.correct) ok++; if (!t.positive) { neg++; if (r.alarm) fa++; } } return { acc: ok / tasks.length, falseAlarm: neg ? fa / neg : 0, unknownShare: unk / tasks.length }; };
  const b = score(parent), c = score(cand.controls);
  const pass = c.acc > b.acc && c.falseAlarm <= b.falseAlarm + falseAlarmMargin && c.unknownShare <= 0.2;
  const body = { candidateId, evaluator, proposer: storedProposer, n: tasks.length, baseline: b, candidate: c, pass, regression: c.acc < b.acc };
  return { log: append(log, { kind: "evaluation", body, provenance: { by, at } }), result: body };
}
