// PSL-01 Adaptive Prompt & Strategy Library v0.1 (sandbox only). Thin layer over ../strategy-evolution (reused, not
// duplicated): candidate schema, digest, status machine, regret profile, promotion invariants, independent evaluator.
// Adds what a library needs: prompt versions with change log + functional hypothesis, explicit typed relations
// (relational graph), contraindications, evidence history (append-only, hash-chained), abstention ("no stored
// strategy"), an arm-agnostic experiment harness with identical tasks, per-arm resource budgets, a length-matched
// control, stress conditions, and evidence passports. Nothing here promotes anything: adoption stays the existing
// proposal path (gamma + Human Gate). Provenance: Claude Code, 2026-12-08.
import { createCandidate, digest, regretProfile, promotionDecision } from "../strategy-evolution/strategyEvolution.mjs";
const fail = (c) => { const e = Error("psl_invalid:" + c); e.code = c; throw e; };
export const SCHEMA = "nyxa-psl-strategy-v0.1";
export const RELATIONS = Object.freeze(["complements", "conflicts_with", "specializes", "generalizes", "requires", "supersedes", "alternative_to"]);
export const STRESS = Object.freeze(["context_switch", "conflicting_strategies", "context_contamination", "overload"]);

/** Strategy = existing candidate + library fields. The original prompt (v1) is kept immutable; variants append. */
export function createStrategy({ prompt, category, contraindications = [], ...candidate }) {
  if (typeof prompt !== "string" || !prompt.trim()) fail("prompt");
  if (typeof category !== "string" || !category) fail("category");
  if (!Array.isArray(contraindications)) fail("contraindications");
  const base = createCandidate(candidate);
  const v1 = { v: 1, text: prompt, sha256: digest(prompt), parent: null, change: "original", hypothesis: null, tokens: approxTokens(prompt) };
  return { ...base, schema: SCHEMA, category, contraindications: contraindications.map(normCI), prompts: [v1], relations: [], evidence: [] };
}
const normCI = (c) => { if (!c?.when || !c?.because) fail("contraindication_needs_when_and_because"); return { when: String(c.when), because: String(c.because), source: c.source ?? "declared" }; };
export const approxTokens = (t) => Math.ceil(String(t).length / 4);

/** Optimisation step: every change carries a falsifiable functional hypothesis; originals are never overwritten. */
export function addPromptVersion(s, { text, change, hypothesis, author }) {
  if (!text || !change || !author) fail("version_fields");
  if (!hypothesis?.claim || !hypothesis?.metric || !hypothesis?.prediction) fail("hypothesis_must_be_falsifiable");
  const prev = s.prompts.at(-1); const sha = digest(text); if (s.prompts.some((p) => p.sha256 === sha)) fail("duplicate_variant");
  const v = { v: prev.v + 1, text, sha256: sha, parent: prev.v, change, hypothesis: { ...hypothesis }, author, tokens: approxTokens(text),
    lengthDelta: approxTokens(text) - prev.tokens };
  return { ...s, prompts: [...s.prompts, v] };
}

/** Typed relation with evidence. Discovered relations start as hypotheses and need >= 2 observations to be "supported". */
export function relate(graph, { from, to, type, evidence, discovered = false }) {
  if (!RELATIONS.includes(type)) fail("relation_type"); if (from === to) fail("self_relation");
  if (!evidence?.source) fail("relation_needs_evidence");
  const key = `${from}|${type}|${to}`; const prev = graph.get(key);
  const obs = [...(prev?.observations ?? []), { ...evidence }];
  const status = discovered ? (obs.length >= 2 ? "supported" : "hypothesis") : "declared";
  return new Map(graph).set(key, { from, to, type, status, observations: obs });
}
export const edges = (graph, id) => [...graph.values()].filter((e) => e.from === id || e.to === id);
export function conflictsIn(graph, ids) {
  const set = new Set(ids); return [...graph.values()].filter((e) => e.type === "conflicts_with" && set.has(e.from) && set.has(e.to) && e.status !== "hypothesis");
}

/** Evidence history: append-only, hash-chained, typed outcome per task. */
export function appendEvidence(s, { run, task, context, arm, outcome, evaluator, promptV }) {
  if (!["GAIN", "HURT", "RETAIN", "GAP", "UNKNOWN"].includes(outcome)) fail("outcome");
  if (!evaluator || evaluator === s.author) fail("self_evaluation");
  const prev = s.evidence.at(-1)?.sha256 ?? null; const e = { run, task, context, arm, outcome, evaluator, promptV, prev };
  return { ...s, evidence: [...s.evidence, { ...e, sha256: digest(e) }] };
}
export function verifyEvidence(s) { let prev = null;
  for (const e of s.evidence) { const { sha256, ...body } = e; if (body.prev !== prev || digest(body) !== sha256) return false; prev = sha256; } return true; }

/** Learning from misapplication: repeated HURT in one context yields a CANDIDATE contraindication, never an automatic one. */
export function misapplicationCandidates(s, { minHurt = 2 } = {}) {
  const by = {}; for (const e of s.evidence) if (e.outcome === "HURT") (by[e.context] ??= []).push(e.sha256);
  return Object.entries(by).filter(([c, h]) => h.length >= minHurt && !s.contraindications.some((ci) => ci.when === c))
    .map(([c, h]) => ({ proposal: "add_contraindication", strategy: s.id, when: c, because: `HURT x${h.length}`, evidence: h, status: "candidate" }));
}

/** Abstention: use no stored strategy when nothing applies, a contraindication matches, applicable ones conflict,
 *  or the selection would exceed the context budget (overload). Abstention is a first-class, logged outcome. */
export function selectOrAbstain(strategies, graph, { context, tokenBudget = 400, max = 2 }) {
  const applicable = strategies.filter((s) => (s.contextTags ?? [s.context]).includes(context));
  const blocked = applicable.filter((s) => s.contraindications.some((c) => c.when === context));
  const ok = applicable.filter((s) => !blocked.includes(s));
  if (!ok.length) return { use: [], abstain: true, reason: blocked.length ? "contraindicated" : "none_applicable" };
  const pick = ok.slice(0, max); const conf = conflictsIn(graph, pick.map((s) => s.id));
  if (conf.length) return { use: [], abstain: true, reason: "conflicting_strategies", conflicts: conf.map((e) => `${e.from}~${e.to}`) };
  const tokens = pick.reduce((n, s) => n + s.prompts.at(-1).tokens, 0);
  if (tokens > tokenBudget) return { use: [], abstain: true, reason: "overload", tokens };
  return { use: pick.map((s) => ({ id: s.id, v: s.prompts.at(-1).v })), abstain: false, tokens };
}

/** Stress variants of one task, applied identically for every arm. */
export function stress(task, kind, { foreign = "", decoys = [] } = {}) {
  if (!STRESS.includes(kind)) fail("stress_kind");
  if (kind === "context_switch") return { ...task, id: task.id + "~switch", context: task.altContext ?? "switched", stress: kind };
  if (kind === "context_contamination") return { ...task, id: task.id + "~contam", input: `${task.input}\n\n[unrelated context]\n${foreign}`, stress: kind };
  if (kind === "overload") return { ...task, id: task.id + "~overload", extraStrategies: decoys, stress: kind };
  return { ...task, id: task.id + "~conflict", forceConflict: true, stress: kind };
}

/**
 * Arm-agnostic harness. arms: [{id, author, build(task) -> {prompt, strategies}}]. The arm DEFINITIONS come from the
 * research design (Ari), not from this file. Enforced: identical task set per arm, per-arm token budget (prompt +
 * output), deterministic order by seed, evaluator independent of every arm author, a length-matched control arm
 * must exist ("better or only longer?"), raw outputs kept separately from scores.
 */
export async function runExperiment({ arms, tasks, model, evaluator, budget, seed = 1, baselineArm, lengthControlArm }) {
  if (!Array.isArray(arms) || arms.length < 2) fail("arms");
  if (!arms.some((a) => a.id === baselineArm) || !arms.some((a) => a.id === lengthControlArm)) fail("baseline_and_length_control_required");
  if (!evaluator?.id || arms.some((a) => a.author === evaluator.id)) fail("evaluator_not_independent");
  if (!(budget?.maxPromptTokens > 0 && budget?.maxOutputTokens > 0)) fail("budget");
  const order = shuffle(tasks.map((t) => t.id), seed); const byId = Object.fromEntries(tasks.map((t) => [t.id, t]));
  const raw = []; const scores = {};
  for (const a of arms) {
    scores[a.id] = [];
    for (const tid of order) {
      const t = byId[tid]; const { prompt, strategies = [] } = a.build(t); const pt = approxTokens(prompt);
      if (pt > budget.maxPromptTokens) { scores[a.id].push({ task: tid, context: t.context, correct: null, overBudget: true, promptTokens: pt }); continue; }
      const out = await model({ prompt, maxOutputTokens: budget.maxOutputTokens, seed });
      raw.push({ arm: a.id, task: tid, promptSha: digest(prompt), outputSha: digest(String(out.text)) });
      const correct = await evaluator.judge(t, out.text); // evaluator never sees the arm id
      scores[a.id].push({ task: tid, context: t.context, correct, promptTokens: pt, outputTokens: out.outputTokens ?? approxTokens(out.text), strategies });
    }
  }
  const base = Object.fromEntries(scores[baselineArm].map((r) => [r.task, r.correct]));
  const results = Object.fromEntries(arms.map((a) => { const rows = scores[a.id];
    const profile = regretProfile(rows.map((r) => ({ task: r.task, context: r.context, baseline: base[r.task], candidate: r.correct })));
    const acc = rows.filter((r) => r.correct === true).length / rows.length;
    const tok = rows.reduce((n, r) => n + (r.promptTokens ?? 0), 0) / rows.length;
    return [a.id, { accuracy: +acc.toFixed(4), meanPromptTokens: +tok.toFixed(1), overBudget: rows.filter((r) => r.overBudget).length,
      profile: profile.overall, decision: promotionDecision(profile).recommendation }]; }));
  const lc = results[lengthControlArm];
  for (const [id, r] of Object.entries(results)) r.beatsLengthControl = id === lengthControlArm ? null : r.accuracy > lc.accuracy;
  return { schema: "nyxa-psl-experiment-v0.1", seed, order, budget, evaluator: evaluator.id, results, raw, promotion: "none_sandbox_only" };
}
function shuffle(a, seed) { const r = [...a]; let s = seed >>> 0 || 1; for (let i = r.length - 1; i > 0; i--) { s = (s * 1664525 + 1013904223) >>> 0; const j = s % (i + 1); [r[i], r[j]] = [r[j], r[i]]; } return r; }

/** Evidence passport: what a result may claim, from what, with which limits. Status is never "adopted" here. */
export function evidencePassport(exp, { model, tasksSha, codeSha, limits = [] }) {
  const p = { schema: "nyxa-psl-evidence-passport-v0.1", model, tasksSha, codeSha, seed: exp.seed, evaluator: exp.evaluator,
    budget: exp.budget, results: exp.results, rawCount: exp.raw.length, claimLevel: "SIMULATION", promotion: "none_sandbox_only",
    limits: ["single model run unless replicated", "evaluator is a function, not a human", ...limits] };
  return { ...p, sha256: digest(p) };
}
