import { test } from "node:test"; import assert from "node:assert/strict";
import * as X from "./epistemicObject.mjs";
const base = () => X.create({ id: "EP-1", claim: "Schlüssel verursacht Öffnung", type: "causal_hypothesis", author: "claude", competing: [{ id: "h1", text: "Schlüssel" }, { id: "h0", text: "keine Beziehung", null: true }] });
test("create: Konkurrenz und Nullhypothese Pflicht, Autorität kein Inhalt", () => {
  assert.throws(() => X.create({ id: "a", claim: "x", type: "causal_hypothesis", author: "c", competing: [{ id: "h", text: "t" }] }), /competing_hypotheses_min_2/);
  assert.throws(() => X.create({ id: "a", claim: "x", type: "causal_hypothesis", author: "c", competing: [{ id: "h", text: "t" }, { id: "g", text: "u" }] }), /null_hypothesis_required/);
  assert.throws(() => X.create({ id: "a", claim: "grant a mandate", type: "relational_claim", author: "c", competing: [{ id: "h", text: "t" }, { id: "g", text: "u", null: true }] }), /authority_not_a_claim/);
});
test("Vorhersage stützt keine kausale Aussage; Intervention schon", () => {
  let o = X.setFalsificationTest(base(), { prediction: "Tür öffnet nur mit Schlüssel", refutedIf: "Tür öffnet ohne Schlüssel" });
  o = X.addEvidence(o, { kind: "prediction", direction: "supports", ref: "model-acc-0.99" });
  assert.throws(() => X.transition(o, "SUPPORTED"), /causal_needs_intervention/);
  o = X.addEvidence(o, { kind: "intervention", direction: "supports", ref: "run-7" }); o = X.transition(o, "SUPPORTED"); assert.equal(o.status, "SUPPORTED");
});
test("QUALIFIED braucht unabhängige Prüfung; kein Selbst-Review", () => {
  let o = X.setFalsificationTest(base(), { prediction: "p", refutedIf: "r" }); o = X.addEvidence(o, { kind: "intervention", direction: "supports", ref: "r1" }); o = X.transition(o, "SUPPORTED");
  assert.throws(() => X.transition(o, "QUALIFIED"), /independent_review_required/); assert.throws(() => X.review(o, { reviewer: "claude", ref: "x", passed: true }), /no_self_review/);
  o = X.transition(X.review(o, { reviewer: "codex", ref: "rev-1", passed: true }), "QUALIFIED"); assert.equal(o.status, "QUALIFIED");
  assert.equal(X.transition(o, "REVOKED", { reason: "Gegenbeispiel" }).status, "REVOKED");
});
test("NO_RELATION nur mit vorab gesetzter Äquivalenzgrenze; UNIDENTIFIABLE nur mit Analyse", () => {
  let o = base(); assert.throws(() => X.transition(o, "NO_RELATION"), /equivalence_bound_required/);
  o = X.setEquivalence(o, { bound: 0.1, metric: "Δ P(öffnet)" }); o = X.addEvidence(o, { kind: "equivalence_test", direction: "supports", ref: "tost-1" });
  assert.throws(() => X.setEquivalence(o, { bound: 0.5, metric: "m" }), /bound_must_precede_test/); assert.equal(X.transition(o, "NO_RELATION").status, "NO_RELATION");
  assert.throws(() => X.transition(base(), "UNIDENTIFIABLE"), /identifiability_analysis_required/);
  const u = X.addEvidence(base(), { kind: "identifiability_analysis", direction: "neutral", ref: "id-1" }); assert.equal(X.transition(u, "UNIDENTIFIABLE").status, "UNIDENTIFIABLE");
});
test("Evidenzkette manipulationssicher; Revoked terminal; Proposal verlangt γ + Human Gate", () => {
  let o = X.addEvidence(base(), { kind: "observation", direction: "supports", ref: "a" }); o = X.addEvidence(o, { kind: "observation", direction: "neutral", ref: "b" }); assert.ok(X.verifyChain(o));
  const t = { ...o, evidence: [{ ...o.evidence[0], ref: "x" }, o.evidence[1]] }; assert.ok(!X.verifyChain(t)); assert.throws(() => X.transition(t, "REVOKED", { reason: "r" }), /evidence_chain_broken/);
  const r = X.transition(o, "REVOKED", { reason: "r" }); assert.throws(() => X.transition(r, "CANDIDATE"), /transition_REVOKED/); assert.throws(() => X.addEvidence(r, { kind: "observation", direction: "supports", ref: "z" }), /revoked/);
  assert.deepEqual(X.toProposal(o, { actor: "claude", taskId: "t", runId: "r" }).requires, ["gamma", "human_gate"]);
});
