// Independent evaluation: recomputes every metric from raw per-query logs. Imports neither harness nor model code.
import fs from "node:fs";
const C = JSON.parse(fs.readFileSync(process.argv[3] ?? new URL("./criteria.json", import.meta.url)));
const raw = JSON.parse(fs.readFileSync(process.argv[2] ?? new URL("./results/raw-confirmatory.json", import.meta.url)));
const CAND = process.argv[4] ?? C.primary_candidate ?? "ACS";
const mean = (a) => a.reduce((s, v) => s + v, 0) / a.length;
function rng(seed) { let s = seed >>> 0; return () => { s = s + 0x6D2B79F5 >>> 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
const boot = (d, n = 10000) => { const r = rng(20261128); const ms = []; for (let i = 0; i < n; i++) ms.push(mean(d.map(() => d[Math.floor(r() * d.length)]))); ms.sort((a, b) => a - b); return [ms[Math.floor(0.025 * n)], ms[Math.floor(0.975 * n)]]; };
const key = (l) => `${l.method}@${l.budget}`;
const work = (l) => mean(l.cycles.filter((c) => c.cycle >= 2).flatMap((c) => c.workAbsErr));  // recomputed from raw errors
const hold = (l, c) => mean(l.cycles.find((x) => x.cycle === c).holdoutAbsErr);
const sims = (l) => l.cycles.reduce((s, c) => s + c.workRoutes.filter((r) => r === "simulate").length + c.calibUsed, 0);
const B = C.budget_per_cycle, B2 = C.budget_sweep_for_H2[0];
const report = { candidate: CAND, preregistration: C.registered, seeds: [...new Set(raw.map((l) => l.seed))], scenarios: {} };
let h1diffs = [], h1wins = 0, h2pass = 0, h3pass = 0, hurt = [];
for (const sc of C.scenarios) {
  const L = raw.filter((l) => l.scenario === sc); const by = {}; for (const l of L) (by[key(l)] ??= []).push(l);
  const seeds = [...new Set(L.map((l) => l.seed))].sort((a, b) => a - b); const at = (k, s) => by[k].find((l) => l.seed === s);
  const meanWork = Object.fromEntries(Object.entries(by).map(([k, ls]) => [k, mean(ls.map(work))]));
  const best = C.baselines.map((b) => `${b}@${B}`).sort((a, b) => meanWork[a] - meanWork[b])[0];
  const d = seeds.map((s) => work(at(`${CAND}@${B}`, s)) - work(at(best, s))); const ci = boot(d); h1diffs.push(...d); if (mean(d) < 0) h1wins++;
  const r0 = seeds.map((s) => work(at(`${CAND}@${B}`, s)) - work(at(`R0_reconstruct_only@${B}`, s))); const ciR0 = boot(r0); if (ciR0[0] > 0) hurt.push(sc);
  const h2 = meanWork[`${CAND}@${B2}`] <= 1.02 * meanWork[best]; if (h2) h2pass++;
  const hAcs1 = mean(seeds.map((s) => hold(at(`${CAND}@${B}`, s), 1))), hAcs5 = mean(seeds.map((s) => hold(at(`${CAND}@${B}`, s), 5))), hR05 = mean(seeds.map((s) => hold(at(`R0_reconstruct_only@${B}`, s), 5)));
  const h3 = hAcs5 < hAcs1 && hAcs5 < hR05; if (h3) h3pass++;
  report.scenarios[sc] = { workMAE: Object.fromEntries(Object.entries(meanWork).map(([k, v]) => [k, +v.toFixed(4)])), bestBaseline: best,
    acsMinusBest: { mean: +mean(d).toFixed(4), ci95: ci.map((v) => +v.toFixed(4)) }, acsMinusR0: { mean: +mean(r0).toFixed(4), ci95: ciR0.map((v) => +v.toFixed(4)) },
    simsPerRun: Object.fromEntries(Object.entries(by).map(([k, ls]) => [k, +mean(ls.map(sims)).toFixed(1)])),
    holdoutMAE: { ACS_c1: +hAcs1.toFixed(4), ACS_c5: +hAcs5.toFixed(4), R0_c5: +hR05.toFixed(4) }, H2_nonInferiorAtHalfBudget: h2, H3: h3 };
}
const ci = boot(h1diffs);
report.verdict = { H1: { meanDiff: +mean(h1diffs).toFixed(4), ci95: ci.map((v) => +v.toFixed(4)), scenarioWins: h1wins, pass: ci[1] < 0 && h1wins >= 4 },
  H2: { scenariosPassing: h2pass, pass: h2pass >= 4 }, H3: { scenariosPassing: h3pass, pass: h3pass >= 4 }, hurtScenarios: hurt, noHurt: hurt.length === 0 };
report.verdict.accepted = (report.verdict.H1.pass || report.verdict.H2.pass) && report.verdict.noHurt;
report.verdict.productionEligible = false; report.verdict.note = "synthetic evidence; external holdout required before adoption";
console.log(JSON.stringify(report, null, 1));
