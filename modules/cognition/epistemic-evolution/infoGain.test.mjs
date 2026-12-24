import { test } from "node:test"; import assert from "node:assert/strict"; import { readFileSync } from "node:fs";
import * as I from "./infoGain.mjs";
const fx = JSON.parse(readFileSync(new URL("./infoGain.fixtures.json", import.meta.url)));
const toObs = (o) => (o[0] === "S" ? ["S", o[1]] : o);
test("Hypothesenreihenfolge identisch mit Python", () => { assert.deepEqual(I.HYP, fx.hyp_order); });
test("loglik/posterior/eig numerisch gleichwertig mit Python (|Δ| < 1e-9) auf 40 Fixtures", () => {
  let maxd = 0; for (const c of fx.cases) { const obs = c.obs.map(toObs);
    I.HYP.forEach((S, i) => { maxd = Math.max(maxd, Math.abs(I.loglik(S, obs) - c.ll[i])); }); I.posterior(obs).forEach((p, i) => { maxd = Math.max(maxd, Math.abs(p - c.post[i])); });
    for (const [k, v] of Object.entries(c.eig)) maxd = Math.max(maxd, Math.abs(I.eig(obs, JSON.parse(k)) - v)); }
  assert.ok(maxd < 1e-9, "max |Δ| = " + maxd); console.log("max |Δ| =", maxd);
});
test("riskAdjusted: irreversible/riskante/zu teure Experimente werden ausgeschlossen, Wert = EIG − λ·Kosten", () => {
  const c = [{ id: "a", query: ["J", 1, 1], reversible: true, cost: 1 }, { id: "b", query: ["J", 0, 0], reversible: false, cost: 0 }, { id: "c", query: ["J", 1, 0], reversible: true, risk: 2, cost: 0 }, { id: "d", query: ["J", 0, 1], reversible: true, cost: 100 }];
  const r = I.riskAdjusted([], c, { lambda: 0.01, maxRisk: 1, budget: 10 }); assert.equal(r.chosen.id, "a"); assert.deepEqual(r.excluded.map((e) => [e.id, e.reason]), [["b", "irreversible"], ["c", "risk"], ["d", "budget"]]);
  assert.ok(Math.abs(r.chosen.value - (r.chosen.eig - 0.01)) < 1e-12);
  assert.equal(I.eig([], ["J", 1, 1]) >= 0, true);
});
