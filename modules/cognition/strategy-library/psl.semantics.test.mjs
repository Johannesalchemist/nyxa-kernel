// Charakterisierungstest (EA-02-Vorarbeit): dokumentiert die TATSÄCHLICHE Semantik von relate() zur Laufzeit. psl.mjs bleibt unverändert.
import { test } from "node:test"; import assert from "node:assert/strict";
import * as P from "./psl.mjs";
test("relate: 'supported' hängt nur an der Anzahl der Beobachtungen, nicht an deren Unabhängigkeit", () => {
  let g = new Map(); const ev = { source: "run-1", note: "gleiche Quelle, gleicher Lauf" };
  g = P.relate(g, { from: "A", to: "B", type: "complements", evidence: ev, discovered: true }); assert.equal([...g.values()][0].status, "hypothesis");
  g = P.relate(g, { from: "A", to: "B", type: "complements", evidence: { ...ev }, discovered: true });          // identische Beobachtung dupliziert
  assert.equal([...g.values()][0].status, "supported");                                                          // BELEG: Duplikat derselben Quelle genügt
  assert.equal([...g.values()][0].observations.length, 2);
});
test("relate: keine Prüfung auf Quelle, Gegenbeispiel oder Diskriminationskraft", () => {
  let g = new Map(); g = P.relate(g, { from: "A", to: "B", type: "complements", evidence: { source: "s" }, discovered: true });
  g = P.relate(g, { from: "A", to: "B", type: "complements", evidence: { source: "s", contradicts: true }, discovered: true });
  assert.equal([...g.values()][0].status, "supported");                                                          // BELEG: widersprechende Beobachtung zählt mit
});
test("relate: 'declared' wird nie 'supported' (deklarierte Relationen bleiben deklariert)", () => {
  let g = new Map(); for (let i = 0; i < 3; i++) g = P.relate(g, { from: "A", to: "B", type: "requires", evidence: { source: "s" + i } });
  assert.equal([...g.values()][0].status, "declared");
});
