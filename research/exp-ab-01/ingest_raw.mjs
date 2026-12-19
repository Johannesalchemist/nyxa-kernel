// Builds results-raw.json for evaluate.mjs from exported exp-ab-01-raw-v1 records (one JSON object per line or candidate content).
// usage: node ingest_raw.mjs <export.jsonl> <gamma-map.json>  -> results-raw.json + integrity report on stdout
import fs from "node:fs"; import { createHash } from "node:crypto";
const sha = (s) => createHash("sha256").update(s).digest("hex");
const RUNS = ["A-1", "A-2", "B-1", "B-2", "C-1", "C-2"], PARTS = ["openai", "kimi", "qwen"];
const recs = [];
for (const line of fs.readFileSync(process.argv[2], "utf8").split("\n").filter(Boolean)) {
  let o; try { o = JSON.parse(line); } catch { continue; }
  if (typeof o.content === "string") { try { o = JSON.parse(o.content); } catch { continue; } }
  if (o?.schema === "exp-ab-01-raw-v1") recs.push(o);
}
const gamma = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
const report = { records: recs.length, expected: 18, missing: [], duplicates: [], hash_mismatch: [], truncated: [] };
const byKey = new Map();
for (const r of recs) { const k = `${r.run}/${r.participant}`; if (byKey.has(k)) report.duplicates.push(k); byKey.set(k, r);
  if (r.output === "<TRUNCATED>") report.truncated.push(k); else if (sha(String(r.output)) !== r.output_sha256) report.hash_mismatch.push(k); }
for (const run of RUNS) for (const p of PARTS) if (!byKey.has(`${run}/${p}`)) report.missing.push(`${run}/${p}`);
const results = RUNS.map((run) => ({ arm: run[0], rep: Number(run[2]),
  newsroom: { contributions: PARTS.filter((p) => byKey.has(`${run}/${p}`)).map((p) => byKey.get(`${run}/${p}`)) }, gamma }));
fs.writeFileSync("results-raw.json", JSON.stringify(results, null, 1));
console.log(JSON.stringify(report, null, 1));
