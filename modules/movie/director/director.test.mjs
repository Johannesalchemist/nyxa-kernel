import test from "node:test"; import assert from "node:assert/strict";
import { checkPlan, checkMedia, correction, RULES } from "./director.mjs";
const reg = { characters: { poimandres: { approved_refs: ["ref/poimandres-v1.png"], states: ["larva","dragon"] } } };
const ok = { id: "s1", new_location: true, shots: [
  { id: "1", size: "WS", side: "A", color_space: "ACEScg", subject: "pantheon" },
  { id: "2", size: "MS", side: "A", color_space: "ACEScg", cut_motivation: "reveal", subject: "poimandres", characters: [{ id: "poimandres", state: "dragon" }], intensity: 1 },
  { id: "3", size: "CU", side: "A", color_space: "ACEScg", cut_motivation: "reaction", subject: "poimandres", characters: [{ id: "poimandres", state: "dragon" }], intensity: 2, performance: ["sucht Aishas Blick"] } ] };
test("rules carry source and scope", () => { for (const r of RULES) { assert.ok(r.source); assert.ok(["general","project","hypothesis"].includes(r.scope)); } });
test("clean plan passes", () => assert.deepEqual(checkPlan(ok, reg).findings, []));
test("axis jump, jump cut, result direction, unknown identity are found", () => {
  const bad = structuredClone(ok);
  bad.shots[2].side = "B"; bad.shots[2].size = "MS"; bad.shots[2].angle = 10; bad.shots[2].performance = ["wirkt traurig"];
  bad.shots[2].characters = [{ id: "aisha" }];
  const r = checkPlan(bad, reg).findings.map(x => x.rule).sort();
  assert.deepEqual(r, ["ACT-VERB","AX-180","ID-REF","SZ-30"].sort());
});
test("intended violation is not flagged", () => {
  const b = structuredClone(ok); b.shots[2].side = "B"; b.shots[2].intended_violation = ["AX-180"];
  assert.equal(checkPlan(b, reg).pass, true);
});
test("media QC", () => {
  const r = checkMedia({ width: 832, height: 480, fps: 16, black: [[0, 0.5]], freeze: [], audio: false }, { width: 1920, height: 1080, fps: 24, audio: true, intended_black: [] });
  assert.equal(r.findings.length, 4);
});
test("corrections are proposals only", () => {
  const c = correction({ by: "johannes", scene: "s1", text: "Kuppel langsamer", cls: "project" });
  assert.equal(c.status, "VORSCHLAG"); assert.equal(c.applied, false);
  assert.throws(() => correction({ by: "x", text: "y", cls: "rule" }));
});
