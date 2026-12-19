import test from "node:test"; import assert from "node:assert/strict";
import { createStrategy, addPromptVersion, relate, conflictsIn, appendEvidence, verifyEvidence, misapplicationCandidates,
  selectOrAbstain, stress, runExperiment, evidencePassport } from "./psl.mjs";
const exp = [{ tag: "FACT", statement: "e1", source: "s1" }, { tag: "FACT", statement: "e2", source: "s2" }];
const mk = (id, extra = {}) => createStrategy({ id, title: id, kind: "reasoning", author: "claude", reflectionRef: "r", experiences: exp,
  procedure: ["step"], context: "math", preconditions: [], limits: ["sandbox"], successCriteria: [{ metric: "acc", comparator: ">=", threshold: 0.5 }],
  uncertainty: 0.5, prompt: "Think step by step.", category: "decomposition", ...extra });
const hyp = { claim: "explicit check step reduces arithmetic slips", metric: "accuracy", prediction: ">= +5pp vs v1 at equal length" };

test("PSL schema: original kept immutable, variants need falsifiable hypothesis, duplicates refused", () => {
  const s = mk("strat-aaa"); const s2 = addPromptVersion(s, { text: "Think step by step, then verify.", change: "add verify", hypothesis: hyp, author: "claude" });
  assert.equal(s2.prompts[0].text, "Think step by step."); assert.equal(s2.prompts[1].parent, 1); assert.ok(s2.prompts[1].lengthDelta > 0);
  assert.throws(() => addPromptVersion(s, { text: "x", change: "c", hypothesis: { claim: "c" }, author: "a" }), /falsifiable/);
  assert.throws(() => addPromptVersion(s2, { text: "Think step by step.", change: "c", hypothesis: hyp, author: "a" }), /duplicate/);
  assert.throws(() => mk("strat-bbb", { prompt: "" }), /prompt/);
});
test("PSL graph: typed relations need evidence; discovered relations need 2 observations", () => {
  let g = new Map(); assert.throws(() => relate(g, { from: "a", to: "b", type: "likes", evidence: { source: "x" } }), /relation_type/);
  g = relate(g, { from: "a", to: "b", type: "conflicts_with", evidence: { source: "run1" }, discovered: true });
  assert.equal(conflictsIn(g, ["a", "b"]).length, 0, "hypothesis does not yet block");
  g = relate(g, { from: "a", to: "b", type: "conflicts_with", evidence: { source: "run2" }, discovered: true });
  assert.equal(conflictsIn(g, ["a", "b"]).length, 1);
});
test("PSL evidence history: hash chain, no self-evaluation, misapplication -> candidate contraindication only", () => {
  let s = mk("strat-ccc");
  assert.throws(() => appendEvidence(s, { run: 1, task: "t", context: "c", arm: "B", outcome: "GAIN", evaluator: "claude" }), /self_evaluation/);
  for (const t of ["t1", "t2"]) s = appendEvidence(s, { run: 1, task: t, context: "poetry", arm: "B", outcome: "HURT", evaluator: "codex", promptV: 1 });
  assert.ok(verifyEvidence(s)); const c = misapplicationCandidates(s); assert.equal(c[0].when, "poetry"); assert.equal(c[0].status, "candidate");
  assert.equal(s.contraindications.length, 0, "never auto-applied");
  s.evidence[0].outcome = "GAIN"; assert.equal(verifyEvidence(s), false);
});
test("PSL abstention: none applicable, contraindicated, conflicting, overload", () => {
  const a = mk("strat-ddd"), b = mk("strat-eee", { contraindications: [{ when: "math", because: "known HURT" }] }), c = mk("strat-fff");
  let g = relate(new Map(), { from: a.id, to: c.id, type: "conflicts_with", evidence: { source: "declared" } });
  assert.equal(selectOrAbstain([a], g, { context: "law" }).reason, "none_applicable");
  assert.equal(selectOrAbstain([b], g, { context: "math" }).reason, "contraindicated");
  assert.equal(selectOrAbstain([a, c], g, { context: "math" }).reason, "conflicting_strategies");
  assert.equal(selectOrAbstain([a], g, { context: "math", tokenBudget: 1 }).reason, "overload");
  assert.equal(selectOrAbstain([a], new Map(), { context: "math" }).abstain, false);
});
test("PSL harness: identical tasks, budgets, independent evaluator, length control, passport", async () => {
  const tasks = Array.from({ length: 8 }, (_, i) => ({ id: "t" + i, context: "math", input: `${i}+${i}`, answer: String(2 * i) }));
  const model = async ({ prompt }) => ({ text: /verify/.test(prompt) ? prompt.split("|")[1] : "0" });
  const arm = (id, pre) => ({ id, author: "claude", build: (t) => ({ prompt: `${pre}|${t.answer}` }) });
  const arms = [arm("A", "no strategy"), arm("B", "verify"), arm("L", "x".repeat(40))];
  const evaluator = { id: "codex", judge: (t, out) => out === t.answer };
  await assert.rejects(runExperiment({ arms, tasks, model, evaluator: { id: "claude", judge: () => true }, budget: { maxPromptTokens: 50, maxOutputTokens: 10 }, baselineArm: "A", lengthControlArm: "L" }), /not_independent/);
  await assert.rejects(runExperiment({ arms, tasks, model, evaluator, budget: { maxPromptTokens: 50, maxOutputTokens: 10 }, baselineArm: "A", lengthControlArm: "Z" }), /length_control/);
  const r = await runExperiment({ arms, tasks, model, evaluator, budget: { maxPromptTokens: 50, maxOutputTokens: 10 }, baselineArm: "A", lengthControlArm: "L", seed: 7 });
  assert.equal(r.results.B.accuracy, 1); assert.equal(r.results.B.beatsLengthControl, true); assert.equal(r.promotion, "none_sandbox_only");
  const big = await runExperiment({ arms: [...arms, arm("X", "y".repeat(400))], tasks, model, evaluator, budget: { maxPromptTokens: 50, maxOutputTokens: 10 }, baselineArm: "A", lengthControlArm: "L" });
  assert.equal(big.results.X.overBudget, 8);
  const p = evidencePassport(r, { model: "stub", tasksSha: "t", codeSha: "c" }); assert.equal(p.claimLevel, "SIMULATION"); assert.match(p.sha256, /^[0-9a-f]{64}$/);
  assert.equal(stress(tasks[0], "context_contamination", { foreign: "noise" }).stress, "context_contamination");
});
