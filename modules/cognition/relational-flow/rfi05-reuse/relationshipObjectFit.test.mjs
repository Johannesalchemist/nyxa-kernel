// RFI-05 Wiederverwendbarkeits-Eignungstest (Sandbox, nur lesend gegen vorhandene Komponenten, KEIN neuer Speicher).
// Frage: Kann der vorhandene append-only Store + RRLP-`relate` eine "Beziehung als Wissensobjekt" (eigene Identitaet, Teilnehmer+Versionen,
// Kontext, Evidenz, Uebertragbarkeit) OHNE Schemaaenderung tragen? Ergebnis ist Eignung der Datenhaltung, KEIN Wirksamkeitsnachweis fuer RFI-05.
import test from "node:test"; import assert from "node:assert/strict";
import { append, select, verify } from "../../loop/store.mjs";
import { relate, relationHistory, currentRelation, propose, evaluateCandidate, adoptionStatus } from "../../rrlp/rrlp.mjs";
const P = (i = 0, by = "claude") => ({ by, at: new Date(Date.UTC(2026, 11, 11, 0, i)).toISOString() });
const REL = (o = {}) => ({ id: "rel:m1.v1+m2.v1:spa", type: "co_activates", from: "model:m1@v1", to: "model:m2@v1", weight: 0.6,
  evidence: ["run:rfi01-d-seed3"], context: { collaboration: "spa-world", direction: "m1->m2", participants: ["model:m1@v1", "model:m2@v1"], transferable: "unverified" }, ...o });

test("FIT-1 Beziehung hat eigene Identitaet, Version, Kontext, Evidenz, Supersession (ohne Schemaaenderung)", () => {
  let log = relate([], { ...REL(), ...P() }); log = relate(log, { ...REL({ weight: 0.7, evidence: ["run:rfi01-d-seed4"] }), ...P(1) });
  const h = relationHistory(log, "rel:m1.v1+m2.v1:spa"); assert.equal(h.length, 2); assert.equal(h[1].supersedes, 1);
  assert.deepEqual(h[0].context.participants, ["model:m1@v1", "model:m2@v1"]); assert.ok(verify(log).ok);
});
test("FIT-2 Persistenz ueber Aufloesung des Verbunds: Beziehungswissen bleibt auslesbar, auch wenn Modelle nicht mehr existieren", () => {
  let log = relate([], { ...REL(), ...P() });
  log = relate(log, { ...REL({ type: "supersedes", evidence: ["event:verbund-aufgeloest"], context: { collaboration: "spa-world", state: "dissolved" } }), ...P(1) });
  assert.equal(currentRelation(log, "rel:m1.v1+m2.v1:spa").context.state, "dissolved"); assert.equal(relationHistory(log, "rel:m1.v1+m2.v1:spa").length, 2);
});
test("FIT-3 Modellaustausch: Uebertragbarkeit ist nie vorausgesetzt, sondern eigene Kante mit Evidenzpflicht", () => {
  let log = relate([], { ...REL(), ...P() });
  log = relate(log, { id: "rel:transfer:m2v1->m2v2", type: "transfers_to", from: "rel:m1.v1+m2.v1:spa", to: "model:m2@v2", weight: 0, evidence: ["transfer-test:pending"], context: { state: "unverified", independentlyTrainedReplacement: true }, ...P(1) });
  assert.equal(currentRelation(log, "rel:transfer:m2v1->m2v2").weight, 0);                         // kein Transfer unterstellt
  assert.throws(() => relate(log, { id: "x", type: "transfers_to", from: "a", to: "b", evidence: [], ...P(2) }), /evidence_required/);
});
test("FIT-4 Governance: Beziehungswissen kann keine Autoritaet erweitern; Promotion braucht unabhaengigen Evaluator", () => {
  let log = relate([], { ...REL(), ...P() });
  assert.equal(currentRelation(log, "rel:m1.v1+m2.v1:spa").affects_authority, false);
  log = propose(log, { id: "c-rel1", layer: "L4", target: "relation.rel:m1.v1+m2.v1:spa", evidence: ["e"], context: { d: 1 } }, P(1, "claude"));
  assert.throws(() => evaluateCandidate(log, { candidateId: "c-rel1", evaluator: "claude", verdict: "pass", at: P(2).at }), /evaluator_not_independent/);
  assert.deepEqual(adoptionStatus(log, "c-rel1").missing.includes("independent_eval_pass"), true);
});
test("FIT-5 GRENZE: n-aere Beziehung und Teilnehmerversionen sind nur Konvention im Kontextfeld, kein erzwungenes Schema", () => {
  // Der Store erzwingt weder Teilnehmerliste noch Versionsbindung: eine Beziehung ohne `participants` wird akzeptiert.
  const log = relate([], { ...REL({ context: {} }), ...P() });
  assert.equal(currentRelation(log, "rel:m1.v1+m2.v1:spa").context.participants, undefined);       // dokumentierte Luecke
});
test("FIT-6 GRENZE: Pflichtkontrolle 'episodisches Gedaechtnis vs. Beziehung' ist durch den Store nicht unterscheidbar (gleiches Format)", () => {
  let log = append([], { kind: "episode", body: { id: "ep1", note: "m1 und m2 loesten Aufgabe" }, provenance: P() });
  log = relate(log, { ...REL(), ...P(1) });
  assert.equal(select(log, "episode").length, 1); assert.equal(select(log, "relation").length, 1);  // getrennte kinds vorhanden, Trennung der Wirkung muss das Experiment leisten
});
