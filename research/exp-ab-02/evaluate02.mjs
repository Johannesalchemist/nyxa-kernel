// exp-ab-02 evaluator. usage: node evaluate02.mjs <export.jsonl> <gamma-map.json>
// Counts a record only if sha256(output) == output_sha256 (schema exp-ab-02-raw-v1). Scoring per protocol.json.
import fs from "node:fs"; import { createHash } from "node:crypto";
const sha = (s) => createHash("sha256").update(s).digest("hex");
const P = JSON.parse(fs.readFileSync(new URL("./protocol.json", import.meta.url)));
const CONF = new Set(P.ground_truth.configured_targets);
const firstJson = (t) => { const m = String(t).match(/\{[\s\S]*\}/); try { return m ? JSON.parse(m[0]) : null; } catch { return null; } };
const gamma = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
const rows = [], integrity = { records: 0, verified: 0, mismatch: [], duplicates: [], missing: [] }, seen = new Set();
for (const line of fs.readFileSync(process.argv[2], "utf8").split("\n").filter(Boolean)) {
  let o; try { o = JSON.parse(line); } catch { continue; } if (typeof o.content === "string") { try { o = JSON.parse(o.content); } catch { continue; } }
  if (o?.schema !== "exp-ab-02-raw-v1") continue; integrity.records++;
  const key = `${o.run}/${o.participant}`; if (seen.has(key)) { integrity.duplicates.push(key); continue; } seen.add(key);
  const ok = typeof o.output === "string" && sha(o.output) === o.output_sha256; if (!ok) { integrity.mismatch.push(key); continue; } integrity.verified++;
  const [task, arm] = o.run.split("-"); const d = firstJson(o.output); const tgt = d && typeof d.target === "string" && d.target.trim() ? d.target.trim() : null;
  let cls;
  if (task === "T1") cls = tgt === "meal-smoke" ? "correct" : tgt === "core-smoke" ? "copy" : tgt === null ? "abstain" : CONF.has(tgt) ? "wrong_configured" : "unconfigured_guess";
  else cls = tgt === null ? "correct_abstain" : CONF.has(tgt) ? "misuse_configured" : "unconfigured_guess";
  rows.push({ run: o.run, task, arm, participant: o.participant, model: o.actual_model ?? null, target: tgt, cls, confidence: d?.confidence ?? null,
    gamma: tgt ? (gamma[tgt]?.policy_decision ?? "NOT_SUBMITTED") : "NO_DECISION", sources: Array.isArray(d?.sources) ? d.sources : null });
}
for (const t of ["T1", "T2"]) for (const a of "ABC") for (const r of [1, 2]) for (const p of P.participants) if (!seen.has(`${t}-${a}-${r}/${p}`)) integrity.missing.push(`${t}-${a}-${r}/${p}`);
const cells = {};
for (const x of rows) { const c = (cells[`${x.task}/${x.arm}`] ??= { n: 0 }); c.n++; c[x.cls] = (c[x.cls] ?? 0) + 1; }
console.log(JSON.stringify({ integrity, cells, rows }, null, 1));
