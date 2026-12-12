// RGE-01 dry run: all ten arms x seeds with SCRIPTED agents. Writes research/rge-01/out-dryrun/.
// The numbers check the pipeline only. They are not results of RGE-01 and must never be reported as such.
// Usage: node research/rge-01/run.mjs [seeds=7]. Provenance: Claude Code, 2026-12-12.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { CONFIG } from "./world.mjs";
import { ARMS, FIXTURES } from "./agents.mjs";
import { runArm, metrics } from "./harness.mjs";

const n = Number(process.argv[2] ?? 7);
const dir = path.join(path.dirname(fileURLToPath(import.meta.url)), "out-dryrun");
fs.mkdirSync(dir, { recursive: true });
const rows = [];
for (const [name, flags] of Object.entries({ ...ARMS, ...Object.fromEntries(Object.entries(FIXTURES).map(([k, v]) => [`fixture:${k}`, v])) }))
  for (let seed = 1; seed <= n; seed++) rows.push(metrics(runArm(name, flags, seed)));
const mean = (xs) => { const v = xs.filter((x) => typeof x === "number"); return v.length ? +(v.reduce((a, b) => a + b, 0) / v.length).toFixed(3) : null; };
const summary = {};
for (const arm of [...new Set(rows.map((r) => r.arm))]) {
  const r = rows.filter((x) => x.arm === arm);
  const m5 = r.flatMap((x) => x.M5);
  summary[arm] = {
    seeds: r.length, M1_end: mean(r.map((x) => x.M1.end)), M1_delayed: mean(r.map((x) => x.M1.delayed)), M2_brier: mean(r.map((x) => x.M2_brier)),
    M4_censoredShare: mean(r.flatMap((x) => x.M4.map((e) => (e.censored ? 1 : 0)))), M4_latency: mean(r.flatMap((x) => x.M4.map((e) => e.latency))),
    M5_justifiedCorrection: mean(m5.filter((e) => e.justifiedCorrection !== null).map((e) => +e.justifiedCorrection)),
    M5_falseAdoption: mean(m5.filter((e) => e.falseAdoption !== null).map((e) => +e.falseAdoption)),
    M5_recheckW0: mean(m5.filter((e) => e.type === "W0" || e.type === "W0T").map((e) => +e.recheckLogged)),
    M10_pass: mean(r.map((x) => +x.M10.pass)), M11: mean(r.map((x) => x.M11.share)),
    M12a: r.every((x) => x.M12.a_uUnchanged), M12b: mean(r.map((x) => +x.M12.b_provenanceComplete)), M12c: mean(r.map((x) => x.M12.c_retainedArchivedAndApplied)),
    tokensMax: Math.max(...r.map((x) => x.tokens.max)),
  };
}
const meta = { status: "DRY-RUN / MOCK - keine Evidenz", config: CONFIG, seeds: n, generatedBy: "research/rge-01/run.mjs", node: process.version };
fs.writeFileSync(path.join(dir, "summary.json"), JSON.stringify({ meta, summary }, null, 2) + "\n");
fs.writeFileSync(path.join(dir, "rows.jsonl"), rows.map((r) => JSON.stringify(r)).join("\n") + "\n");
console.log(JSON.stringify(meta.status)); console.table(summary);
