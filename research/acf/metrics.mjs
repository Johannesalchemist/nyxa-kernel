import * as H from './harnessACF.mjs';
const agg = {};
for (const s of H.SEEDS) for (const m of H.MAPPINGS) for (const L of H.LOADS) { const c = H.buildCell(s, m, L); const fm = H.focusMetrics(c);
  for (const [k, v] of Object.entries(fm)) (agg[`${L.name}|${k}`] ??= []).push(v); }
const rows = {}; for (const [k, vs] of Object.entries(agg)) { const avg = (f) => +(vs.reduce((a, v) => a + v[f], 0) / vs.length).toFixed(2);
  rows[k] = { recall: avg('evidence_recall'), transfer_recall: avg('transfer_evidence_recall'), foreign: avg('foreign_per_task'), noise: avg('noise_per_task'), stale: avg('stale_admitted'), stale_guarded: avg('stale_guarded'), tokens: avg('tokens_per_task') }; }
if (process.argv[2]) (await import('node:fs')).writeFileSync(process.argv[2], JSON.stringify(rows, null, 1));
console.table(rows);
