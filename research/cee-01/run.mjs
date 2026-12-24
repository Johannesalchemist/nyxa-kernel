// Confirmatory run (seeds and budgets from criteria.json). Writes raw per-query logs only; no verdicts here.
import fs from "node:fs"; import { runOne, SCENARIOS, METHODS } from "./harness.mjs";
const CF = process.argv[3] ?? "criteria.json"; const C = JSON.parse(fs.readFileSync(new URL("./" + CF, import.meta.url)));
const seeds = process.argv[2] === "dev" ? C.dev_seeds_used_for_debugging : C.confirmatory_seeds; const out = [];
for (const scenario of SCENARIOS) for (const seed of seeds) {
  for (const method of Object.keys(METHODS)) out.push(runOne({ seed, scenario, method, budget: C.budget_per_cycle, cycles: C.cycles }));
  for (const m of [C.primary_candidate ?? "ACS", C.secondary_candidate].filter(Boolean)) out.push(runOne({ seed, scenario, method: m, budget: C.budget_sweep_for_H2[0], cycles: C.cycles }));
  process.stderr.write(`${scenario.id} seed ${seed} done\n`);
}
fs.mkdirSync(new URL("./results/", import.meta.url), { recursive: true });
fs.writeFileSync(new URL(`./results/raw-${process.argv[2] === "dev" ? "dev" : "confirmatory"}${CF === "criteria.json" ? "" : "-" + CF.replace(/^criteria-|\.json$/g, "")}.json`, import.meta.url), JSON.stringify(out));
