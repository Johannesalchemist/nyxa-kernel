import { test } from "node:test"; import assert from "node:assert/strict";
import * as X from "./epistemicObject.mjs"; import * as G from "./evidenceGraph.mjs";
const base = () => X.setFalsificationTest(X.create({ id: "EP-2", claim: "A beeinflusst B", type: "causal_hypothesis", author: "claude", claimHyp: "h1", competing: [{ id: "h1", text: "A→B" }, { id: "h0", text: "keine Beziehung", null: true }] }), { prediction: "p", refutedIf: "r" });
const iv = (o, source, origins, extra = {}) => X.addEvidence(o, { kind: "intervention", direction: "supports", source, origins, excludes: ["h0"], ref: source + "-" + Math.random(), ...extra });
test("zwei Agenten, dieselbe Veröffentlichung → eine unabhängige Evidenz; künstliche Vermehrung zählt nicht", () => {
  let o = base(); o = iv(o, "agent-1", ["pub-X"]); o = iv(o, "agent-2", ["pub-X"]); for (let i = 3; i < 8; i++) o = iv(o, "agent-" + i, ["pub-X"]);
  const a = X.assess(o); assert.equal(a.quantity, 7); assert.equal(a.independentGroups, 1); assert.equal(a.effectiveQuantity, 1); assert.throws(() => X.setEpistemic(o, "SUPPORTED"), /needs_2_independent_groups/);
});
test("abgeleitete Evidenz erbt Ursprung (Zitatkette); Zyklus und unbekannter Verweis sind sicher", () => {
  let o = base(); o = iv(o, "lab", ["pub-X"]); const id = o.evidence[0].id; o = X.addEvidence(o, { kind: "intervention", direction: "supports", source: "review", derivedFrom: [id], excludes: ["h0"], ref: "survey" });
  assert.equal(X.assess(o).independentGroups, 1); assert.throws(() => X.addEvidence(o, { kind: "observation", direction: "supports", source: "x", derivedFrom: ["ev-nope"], ref: "r" }), /derived_from_unknown/);
  const a = { id: "a", derivedFrom: ["b"] }, b = { id: "b", derivedFrom: ["a"] }; assert.ok(G.rootOrigins(a, new Map([["a", a], ["b", b]])).has(G.UNKNOWN_ORIGIN));
});
test("unbekannte Herkunft gilt nie als unabhängig", () => {
  let o = base(); o = iv(o, "s1", null); o = iv(o, "s2", []); o = iv(o, "s3", ["pub-Y"]); const a = X.assess(o); assert.equal(a.independentGroups, 1); assert.equal(a.unknownProvenance, 2);
  assert.throws(() => X.setEpistemic(o, "SUPPORTED"), /unknown_provenance_not_independent/); o = iv(o, "s4", ["pub-Z"]); assert.equal(X.setEpistemic(o, "SUPPORTED").epistemic, "SUPPORTED");
});
const supported = () => { let o = base(); o = iv(o, "a", ["p1"]); o = iv(o, "b", ["p2"]); return X.setEpistemic(o, "SUPPORTED"); };
test("neue Gegenevidenz senkt automatisch (CONFLICTED), Qualifikation und Autorität fallen; Auflösung ist reversibel", () => {
  let o = supported(); o = X.advanceQualification(o, "TESTED"); o = X.grantAuthority(o, { level: "SHADOW", grantRef: "gov-1" });
  o = X.addEvidence(o, { kind: "counterexample", direction: "contradicts", source: "c", origins: ["p9"], ref: "ce" });
  assert.deepEqual([o.epistemic, o.qualification, o.authority], ["CONFLICTED", "TESTED", "SANDBOX"]);   // TESTED bleibt (nur REVIEWED/QUALIFIED werden zurückgesetzt), Autorität fällt
  assert.throws(() => X.setEpistemic(o, "SUPPORTED"), /unresolved_contradiction/); const ce = o.evidence.at(-1).id;
  o = X.retractEvidence(o, { evidenceId: ce, reason: "Messfehler bestätigt", ref: "audit-1" }); assert.equal(o.epistemic, "UNKNOWN"); o = X.setEpistemic(o, "SUPPORTED"); assert.equal(o.epistemic, "SUPPORTED");
  assert.ok(X.verifyChain(o)); assert.equal(o.evidence.length, 3);                                          // append-only: Gegenbeispiel bleibt im Verlauf
});
test("Scope-Split löst Widerspruch nur mit benannten Bedingungen auf", () => {
  let o = supported(); o = X.addEvidence(o, { kind: "counterexample", direction: "contradicts", source: "c", origins: ["p9"], ref: "ce" }); const ce = o.evidence.at(-1).id; assert.equal(o.epistemic, "CONFLICTED");
  assert.throws(() => X.splitScope(o, { evidenceIds: [ce], ref: "r" }), /scope_split_incomplete/); assert.throws(() => X.splitScope(o, { evidenceIds: [o.evidence[0].id], conditions: { c: 1 }, ref: "r" }), /only_for_contradicting/);
  o = X.splitScope(o, { evidenceIds: [ce], conditions: { temperatur: ">40" }, ref: "r" }); o = X.setEpistemic(o, "SUPPORTED"); assert.equal(o.scope.exclusions.length, 1);
});
test("SUPPORTED ist relativ zu den gelisteten Hypothesen; es gibt kein PROVEN", () => {
  const o = supported(); assert.equal(o.claimScope, "relative_to_listed_hypotheses"); assert.equal(o.space, "open"); assert.ok(!X.EPISTEMIC.includes("PROVEN")); assert.equal(X.toProposal(o, { actor: "c", taskId: "t", runId: "r" }).content.claimScope, "relative_to_listed_hypotheses");
});
