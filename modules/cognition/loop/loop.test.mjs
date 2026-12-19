import test from "node:test"; import assert from "node:assert/strict";
import { append, verify, importLegacy, save, load, GENESIS } from "./store.mjs";
import { attribute } from "./taxonomy.mjs";
import { recordDecision, recordOutcome, linked, recordAttribution, reattribute, attributionHistory, proposeCorrection, evaluate, CONTROLS } from "./loop.mjs";
import { validateRuntimeRead, currentSelf, updateFromEvaluation, revert } from "./selfModel.mjs";
import { digest } from "../strategy-evolution/strategyEvolution.mjs";
import fs from "node:fs"; import os from "node:os"; import path from "node:path";
const P = (i = 0) => ({ by: "claude", at: new Date(Date.UTC(2026, 11, 2, 0, i)).toISOString() });

test("store: append-only hash chain detects tampering; sensitive content refused", () => {
  let log = append([], { kind: "note", body: { x: 1 }, provenance: P() }); log = append(log, { kind: "note", body: { x: 2 }, provenance: P(1) });
  assert.equal(log[0].prev, GENESIS); assert.ok(verify(log).ok);
  const bad = log.map((e) => ({ ...e })); bad[0].body = { x: 9 }; assert.equal(verify(bad).why, "hash");
  assert.throws(() => append(log, { kind: "note", body: { m: "a@b.example" }, provenance: P() }), /sensitive/);
  const f = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "loop-")), "s.jsonl"); save(f, log); assert.deepEqual(load(f), log);
});
test("store: legacy import keeps original digests and refuses mismatches", () => {
  const rec = { id: "strat-x", body: "b" }; rec.digest = digest({ id: rec.id, body: rec.body });
  const log = importLegacy([], [rec], { source: "strategy-evolution", digestField: "digest", recompute: (r) => digest({ id: r.id, body: r.body }), ...P() });
  assert.equal(log[0].body.origin.digest, rec.digest); assert.ok(log[0].body.origin.verified); assert.ok(verify(log).ok);
  assert.throws(() => importLegacy([], [{ ...rec, body: "tampered" }], { source: "s", digestField: "digest", recompute: (r) => digest({ id: r.id, body: r.body }), ...P() }), /mismatch/);
});
test("decisions need expectations; delayed outcomes link without editing", () => {
  assert.throws(() => recordDecision([], { decisionId: "d", episodeId: "e", strategyId: "s", ...P() }), /expectation/);
  let log = recordDecision([], { decisionId: "d1", episodeId: "e1", strategyId: "s", expectation: { prediction: "OK", confidence: 0.8 }, ...P() });
  log = recordOutcome(log, { decisionId: "d1", result: "OK", correct: null, ...P(1) }); assert.equal(linked(log, "d1").ready, false);
  log = recordOutcome(log, { decisionId: "d1", result: "OK", correct: false, delayed: true, ...P(2) });
  const l = linked(log, "d1"); assert.ok(l.ready); assert.equal(l.outcomes.length, 2); assert.equal(l.surprise, -0.8);
});
test("runtime self-model read schema reproduced (fixture shaped like the 2026-12-02 live read)", () => {
  const ev = (seq, prev) => ({ actor: "self", eventHash: `h${seq}`, eventType: "session_start", occurredAt: "2026-12-02T00:00:00Z", previousEventHash: prev, seq, source: "server_boot", srmTag: "FACT", statement: "process started" });
  const r = { autobiographical: [ev(1, "h0"), ev(2, "h1")], beliefs: [], capability_limitations: [], change_history: [], current_state: null, goals: [], identity: null, personality: null, self_model: null };
  assert.ok(validateRuntimeRead(r).ok); r.autobiographical[1].previousEventHash = "zz"; assert.ok(!validateRuntimeRead(r).ok);
});

// ---------- WP6a: end-to-end in a synthetic sandbox environment ----------
// Hidden mechanism (unknown to the loop): trap tasks fail when analogy weight > 0.3 (false alarm on negatives);
// sparse tasks need budget >= 220. The analyser only sees ledger features (analogy used, evidence count), never `positive`.
const mk = (id, trap, sparse, positive) => ({ id, trap, sparse, positive });
const run = (t, c) => { const okTrap = !t.trap || c.analogy <= 0.3; const okSparse = !t.sparse || c.budget >= 220; return { correct: okTrap && okSparse, alarm: !t.positive && t.trap && c.analogy > 0.3 }; };
const analyse = (t, c, correct) => correct
  ? [{ code: "sound_strategy", weight: 1, confidence: 0.5, evidence: { analogyUsed: c.analogy > 0 } }]
  : [...(t.trap && c.analogy > 0.3 ? [{ code: "false_analogy", weight: 2, confidence: 0.7, evidence: { analogyUsed: true } }] : []),
     ...(t.sparse && c.budget < 220 ? [{ code: "undersupply", weight: 1, confidence: 0.6, evidence: { evidenceItems: "low" } }] : []),
     ...(!t.trap && !t.sparse ? [{ code: "strategy", weight: 1, confidence: 0.2 }] : [])];
test("E2E: experience → cause analysis → strategy correction → independent evaluation → research self-model update", () => {
  const train = Array.from({ length: 24 }, (_, i) => mk(`tr${i}`, i % 3 === 0, i % 4 === 0, i % 2 === 0));
  const unseen = Array.from({ length: 30 }, (_, i) => mk(`te${i}`, i % 3 === 1, i % 5 === 0, i % 2 === 1));
  let log = []; let i = 0;
  for (const t of train) {
    const c = { ...CONTROLS, analogy: 0.5, budget: 200 };
    log = recordDecision(log, { decisionId: t.id, episodeId: "ep-train", strategyId: "acf-meta", controls: c, expectation: { prediction: "correct", confidence: 0.7 }, ...P(i++) });
    const r = run(t, c);
    log = recordOutcome(log, { decisionId: t.id, result: r.alarm ? "ALARM" : "OK", correct: r.correct, delayed: t.sparse, ...P(i++) });
    log = recordAttribution(log, attribute({ subject: t.id, outcome: r.correct ? "success" : "failure", causes: analyse(t, c, r.correct), ...P(i) }), P(i++));
  }
  const { log: l2, candidate } = proposeCorrection(log, { strategyId: "acf-meta", ...P(i++) });
  assert.ok(candidate); assert.ok(candidate.controls.analogy <= 0.3, "analogy weight corrected"); assert.ok(candidate.keptBecauseSuccessful.includes("sound_strategy"));
  assert.throws(() => evaluate(l2, { candidateId: candidate.candidateId, tasks: unseen, trainTaskIds: train.map((t) => t.id), run, evaluator: "claude", proposer: "claude", ...P() }), /independent/);
  assert.throws(() => evaluate(l2, { candidateId: candidate.candidateId, tasks: train, trainTaskIds: train.map((t) => t.id), run, evaluator: "codex", proposer: "claude", ...P(), by: "codex" }), /unseen/);
  const { log: l3, result } = evaluate(l2, { candidateId: candidate.candidateId, tasks: unseen, trainTaskIds: train.map((t) => t.id), run, evaluator: "independent-evaluator", proposer: "claude", ...P(i++), by: "independent-evaluator" });
  assert.ok(result.pass, JSON.stringify(result)); assert.ok(result.candidate.falseAlarm <= result.baseline.falseAlarm);
  const l4 = updateFromEvaluation(l3, { candidateId: candidate.candidateId, ...P(i++) });
  const self = currentSelf(l4); assert.equal(self.productive, false); assert.equal(self.strategies["acf-meta"].fromCandidate, candidate.candidateId);
  assert.ok(self.capability_limitations.some((c) => /false_analogy/.test(c.statement)));
  const l5 = revert(l4, { reason: "test rollback", ...P(i++) }); assert.deepEqual(currentSelf(l5).strategies, {}); assert.ok(verify(l5).ok);
});
test("E2E guard: a failed evaluation cannot update the self-model", () => {
  let log = []; const c = { ...CONTROLS };
  for (const [k, id] of ["a", "b"].entries()) { log = recordDecision(log, { decisionId: id, episodeId: "e", strategyId: "s", controls: c, expectation: { prediction: "x", confidence: 0.5 }, ...P(k) });
    log = recordOutcome(log, { decisionId: id, result: "x", correct: false, ...P(k) });
    log = recordAttribution(log, attribute({ subject: id, outcome: "failure", causes: [{ code: "overload", weight: 1, confidence: 0.9 }], ...P(k) }), P(k)); }
  const { log: l2, candidate } = proposeCorrection(log, { strategyId: "s", ...P(9) });
  const { log: l3, result } = evaluate(l2, { candidateId: candidate.candidateId, tasks: [mk("u1", false, true, true)], trainTaskIds: ["a", "b"], run, evaluator: "ev", proposer: "claude", ...P(10), by: "ev" });
  assert.equal(result.pass, false); assert.throws(() => updateFromEvaluation(l3, { candidateId: candidate.candidateId, ...P(11) }), /not_passed/);
});

test("canonical re-attribution: append-only, versioned, reason required, history kept", () => {
  const a1 = attribute({ subject: "s1", outcome: "failure", causes: [{ code: "strategy", weight: 1, confidence: 0.3 }], ...P() });
  let log = recordAttribution([], a1, P()); assert.throws(() => recordAttribution(log, a1, P()), /use_reattribute/);
  const a2 = attribute({ subject: "s1", outcome: "failure", causes: [{ code: "wrong_source", weight: 1, confidence: 0.8 }], ...P(1) });
  assert.throws(() => reattribute(log, a2, P(1)), /reason/);
  log = reattribute(log, a2, { reason: "delayed outcome", ...P(1) });
  const h = attributionHistory(log, "s1"); assert.equal(h.length, 2); assert.equal(h[1].version, 2); assert.equal(h[1].supersedes, a1.id); assert.equal(h[0].causes[0].code, "strategy");
});
test("guards from Codex cip-review-full-1: no taxonomy bypass, store-derived identities, governance blocks learning", async () => {
  const { recordAttribution } = await import("./loop.mjs"); const { learningSignal } = await import("./taxonomy.mjs");
  const { currentSelf, updateFromEvaluation } = await import("./selfModel.mjs"); const { append } = await import("./store.mjs");
  // raw attribution with unknown cause / NaN weight is refused on the canonical path
  assert.throws(() => recordAttribution([], { subject: "s", outcome: "failure", causes: [{ code: "made_up", weight: 1, confidence: 1 }], at: "t", by: "c" }, P()), /cause_unknown/);
  assert.throws(() => recordAttribution([], { subject: "s", outcome: "failure", causes: [{ code: "undersupply", weight: NaN, confidence: 1 }], at: "t", by: "c" }, P()), /weight_invalid/);
  // governance co-cause blocks learning even with a confident cognitive cause
  assert.equal(learningSignal({ outcome: "failure", causes: [{ code: "x", family: "cognition", weight: 0.9, confidence: 0.9 }, { code: "y", family: "governance", weight: 0.1, confidence: 0.9 }] }).learn, false);
  // forged pass evaluation written directly by the proposer cannot update the self-model
  let l = append([], { kind: "candidate", body: { candidateId: "c1", parent: "S", controls: {}, applied: [] }, provenance: P() });
  l = append(l, { kind: "evaluation", body: { candidateId: "c1", evaluator: "ev", pass: true, baseline: { acc: 0 }, candidate: { acc: 1, falseAlarm: 0 } }, provenance: P() });
  assert.throws(() => updateFromEvaluation(l, { candidateId: "c1", ...P() }), /not_independent/);
  // calibration entries do not corrupt the self-model fold
  l = append(l, { kind: "self_model", body: { kind: "calibration", version: 1, map: [] }, provenance: P() });
  assert.equal(currentSelf(l).kind, "research_self_model");
});
