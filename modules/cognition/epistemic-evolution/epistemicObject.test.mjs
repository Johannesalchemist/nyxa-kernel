import { test } from "node:test"; import assert from "node:assert/strict";
import * as X from "./epistemicObject.mjs";
const base = (type = "causal_hypothesis") => X.create({ id: "EP-1", claim: "Schlüssel verursacht Öffnung", type, author: "claude", claimHyp: "h1",
  competing: [{ id: "h1", text: "Schlüssel" }, { id: "h2", text: "Karte" }, { id: "h0", text: "keine Beziehung", null: true }] });
const ev = (o, over = {}) => X.addEvidence(o, { kind: "intervention", direction: "supports", source: "lab-a", origins: ["g1"], quality: 0.9, excludes: ["h2", "h0"], ref: "r" + Math.random(), ...over });
const supported = () => { let o = X.setFalsificationTest(base(), { prediction: "nur mit Schlüssel", refutedIf: "ohne Schlüssel offen" }); o = ev(o); o = ev(o, { source: "lab-b", origins: ["g2"] }); return X.setEpistemic(o, "SUPPORTED"); };
test("create: Konkurrenz, Nullhypothese, Anspruchshypothese Pflicht; Autorität kein Inhalt", () => {
  const mk = (c, claim = "x", ch = "a") => () => X.create({ id: "a", claim, type: "causal_hypothesis", author: "c", claimHyp: ch, competing: c });
  assert.throws(mk([{ id: "a", text: "t" }]), /competing_hypotheses_min_2/); assert.throws(mk([{ id: "a", text: "t" }, { id: "b", text: "u" }]), /null_hypothesis_required/);
  assert.throws(mk([{ id: "a", text: "t" }, { id: "b", text: "u", null: true }], "grant a mandate"), /authority_not_a_claim/); assert.throws(mk([{ id: "a", text: "t" }, { id: "b", text: "u", null: true }], "x", "zz"), /claim_hypothesis_not_in/);
});
test("Menge ≠ Qualität: Duplikate und gleiche Gruppe reichen nicht für SUPPORTED", () => {
  let o = X.setFalsificationTest(base(), { prediction: "p", refutedIf: "r" }); o = ev(o, { ref: "same" }); assert.throws(() => ev(o, { ref: "same" }), /duplicate_evidence/);
  o = ev(o, { ref: "second-obs", source: "lab-a2" }); assert.equal(X.assess(o).quantity, 2); assert.equal(X.assess(o).independentGroups, 1); assert.throws(() => X.setEpistemic(o, "SUPPORTED"), /needs_2_independent_groups/);
});
test("SUPPORTED verlangt Diskriminationskraft, Intervention (kausal), Falsifikationstest, keine offene Widerlegung", () => {
  let o = X.setFalsificationTest(base(), { prediction: "p", refutedIf: "r" }); o = ev(o, { excludes: ["h0"] }); o = ev(o, { source: "b", origins: ["g2"], excludes: ["h0"] }); assert.throws(() => X.setEpistemic(o, "SUPPORTED"), /must_exclude_all/);
  let p = X.setFalsificationTest(base(), { prediction: "p", refutedIf: "r" }); p = ev(p, { kind: "prediction" }); p = ev(p, { kind: "prediction", source: "b", origins: ["g2"] }); assert.throws(() => X.setEpistemic(p, "SUPPORTED"), /causal_needs_intervention/);
  assert.equal(supported().epistemic, "SUPPORTED"); const c = X.addEvidence(supported(), { kind: "counterexample", direction: "contradicts", source: "c", origins: ["g3"], ref: "x" }); assert.throws(() => X.setEpistemic({ ...c, epistemic: "UNKNOWN" }, "SUPPORTED"), /unresolved_contradiction/);
});
test("Drei Dimensionen unabhängig: SUPPORTED erzeugt weder Qualifikation noch Berechtigung", () => {
  const o = supported(); assert.deepEqual([o.epistemic, o.qualification, o.authority], ["SUPPORTED", "CANDIDATE", "SANDBOX"]);
  assert.throws(() => X.grantAuthority(o, { level: "SHADOW", grantRef: "g" }), /shadow_needs_tested/); assert.throws(() => X.grantAuthority(o, { level: "SHADOW" }), /governance_grant_required/);
  const u = base(); assert.equal(u.epistemic, "UNKNOWN"); assert.equal(u.authority, "SANDBOX");          // ungeklärte Hypothese darf im Sandbox-Experiment sein
});
test("Qualifikationspfad und stufenweise Berechtigung inkl. Human Gate", () => {
  let o = supported(); o = X.advanceQualification(o, "TESTED"); assert.throws(() => X.advanceQualification(o, "QUALIFIED"), /qualification_step/); assert.throws(() => X.review(o, { reviewer: "claude", ref: "x", passed: true }), /no_self_review/);
  assert.throws(() => X.review(o, { reviewer: "lab-a", ref: "x", passed: true }), /reviewer_not_independent/); o = X.advanceQualification(X.review(o, { reviewer: "codex", ref: "rev", passed: true }), "REVIEWED");
  const single = X.advanceQualification(X.review(X.advanceQualification(X.setFalsificationTest(X.addEvidence(base(), { kind: "intervention", direction: "supports", source: "q", origins: ["g1"], excludes: ["h2", "h0"], ref: "q1" }), { prediction: "p", refutedIf: "r" }), "TESTED"), { reviewer: "codex", ref: "r", passed: true }), "REVIEWED"); assert.throws(() => X.advanceQualification({ ...single, epistemic: "SUPPORTED" }, "QUALIFIED"), /reproducibility/); o = X.advanceQualification(o, "QUALIFIED");
  o = X.grantAuthority(o, { level: "SHADOW", grantRef: "gov-1" }); assert.throws(() => X.grantAuthority(o, { level: "PRODUCTION", grantRef: "g", humanGate: true }), /no_level_skipping/);
  o = X.grantAuthority(o, { level: "PILOT", grantRef: "gov-2" }); assert.throws(() => X.grantAuthority(o, { level: "PRODUCTION", grantRef: "g" }), /production_needs_human_gate/);
  o = X.grantAuthority(o, { level: "PRODUCTION", grantRef: "gov-3", humanGate: true }); assert.equal(o.authority, "PRODUCTION");
  const d = X.addEvidence(o, { kind: "counterexample", direction: "contradicts", source: "z", origins: ["g9"], ref: "ce" }); const w = X.setEpistemic(d, "CONTRADICTED");
  assert.deepEqual([w.epistemic, w.qualification, w.authority], ["CONTRADICTED", "CANDIDATE", "SANDBOX"]);                       // Widerlegung senkt Qualifikation und Berechtigung automatisch
  const r = X.revoke(o, "Fehler"); assert.deepEqual([r.qualification, r.authority], ["REVOKED", "SANDBOX"]); assert.throws(() => X.grantAuthority(r, { level: "SHADOW", grantRef: "g" }), /revoked/);
});
test("NO_RELATION nur mit vorab gesetzter Grenze und 2 unabhängigen Äquivalenztests; UNIDENTIFIABLE nur mit Analyse", () => {
  let o = base(); assert.throws(() => X.setEpistemic(o, "NO_RELATION"), /equivalence_bound_required/); o = X.setEquivalence(o, { bound: 0.1, metric: "Δ" });
  o = X.addEvidence(o, { kind: "equivalence_test", direction: "supports", source: "a", origins: ["g1"], ref: "t1" }); assert.throws(() => X.setEpistemic(o, "NO_RELATION"), /2_groups/);
  o = X.addEvidence(o, { kind: "equivalence_test", direction: "supports", source: "b", origins: ["g2"], ref: "t2" }); assert.equal(X.setEpistemic(o, "NO_RELATION").epistemic, "NO_RELATION"); assert.throws(() => X.setEquivalence(o, { bound: 0.5, metric: "m" }), /bound_must_precede/);
  assert.throws(() => X.setEpistemic(base(), "UNIDENTIFIABLE"), /identifiability_analysis_required/);
  assert.equal(X.setEpistemic(X.addEvidence(base(), { kind: "identifiability_analysis", direction: "neutral", source: "a", origins: ["g1"], ref: "i" }), "UNIDENTIFIABLE").epistemic, "UNIDENTIFIABLE");
});
test("Evidenzkette manipulationssicher; Proposal verlangt γ + Human Gate", () => {
  const o = supported(); assert.ok(X.verifyChain(o)); const t = { ...o, evidence: [{ ...o.evidence[0], quality: 0.1 }, o.evidence[1]] }; assert.ok(!X.verifyChain(t)); assert.throws(() => X.setEpistemic(t, "UNKNOWN"), /evidence_chain_broken/);
  const p = X.toProposal(o, { actor: "claude", taskId: "t", runId: "r" }); assert.deepEqual(p.requires, ["gamma", "human_gate"]); assert.equal(p.content.assessment.independentGroups, 2);
});
