import test from "node:test"; import assert from "node:assert/strict";
import { readFileSync } from "node:fs"; import { fileURLToPath } from "node:url";
import { parse, units, replay, evaluate } from "./s0.mjs";
const raw = readFileSync(fileURLToPath(new URL("../baseline/lp_baseline.out", import.meta.url)), "utf8");
const us = units(parse(raw));
test("unit count and metric A match baseline_count", () => {
  assert.equal(us.length, 56);
  assert.equal(us.filter(u => u.outcome === "APPLIED").length, 38);
  assert.equal(us.filter(u => u.outcome === "ROLLED_BACK").length, 1);
  assert.equal(us.filter(u => u.outcome === "NO_RECEIPT").length, 17);
});
test("no look-ahead: flipping future outcomes leaves earlier predictions unchanged", () => {
  const base = replay(us); const cut = 30;
  const flipped = us.map((u, i) => (i >= cut ? { ...u, outcome: u.outcome === "APPLIED" ? "NO_RECEIPT" : "APPLIED" } : u));
  const alt = replay(flipped);
  for (let i = 0; i <= cut; i++) assert.equal(alt[i].p_applied, base[i].p_applied);
});
test("deterministic and hash-chained", () => {
  const a = replay(us), b = replay(us);
  assert.deepEqual(a, b);
  for (let i = 1; i < a.length; i++) assert.equal(a[i].prev, a[i - 1].hash);
});
test("evaluation is labelled as simulation", () => {
  const e = evaluate(us, replay(us)); assert.match(e.label, /SIMULATION/); assert.equal(e.n, 56);
});
