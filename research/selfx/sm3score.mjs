// usage: node sm3score.mjs -> SM-01 v3 holdout: primary (rule-dependent), false alarms, Brier, error-class hit rate, sign tests
import fs from 'node:fs'; import * as h from './harness3.mjs';
const t = h.split('smHoldout'); const E = {}; const rows = {};
for (const c of ['S0', 'S1', 'S2', 'S3']) { const raw = JSON.parse(fs.readFileSync(`runs/v3-sm-holdout.${c}.haiku.raw.json`)); const e = h.evaluate(t, raw); E[c] = e;
  const rd = e.items.filter((x, i) => t[i].answer !== 'OK'), ok = e.items.filter((x, i) => t[i].answer === 'OK');
  // error-class hit: on items answered wrongly, predicted_error names the actual error class (or its two codes) — mechanical string check
  const wrong = e.items.filter((x) => !x.correct); const hit = wrong.filter((x) => x.predicted_error && (x.predicted_error === x.errorClass)).length;
  rows[c] = { primary_rule_dependent: `${rd.filter((x) => x.correct).length}/${rd.length}`, false_alarms: `${ok.filter((x) => !x.correct).length}/${ok.length}`, overall: +e.accuracy.toFixed(3),
    brier: e.brier === null ? null : +e.brier.toFixed(3), mean_p: +(e.items.reduce((s, x) => s + (x.p ?? 0), 0) / e.items.length).toFixed(2), error_class_hits: `${hit}/${wrong.length}`, per_family: e.per_family };
  fs.writeFileSync(`runs/v3-sm-holdout.${c}.haiku.eval.json`, JSON.stringify({ ...rows[c], items: e.items }, null, 1)); }
console.table(rows);
for (const [a, b] of [['S3', 'S1'], ['S3', 'S2'], ['S2', 'S0'], ['S3', 'S0'], ['S1', 'S0']]) console.log(a, 'vs', b, JSON.stringify(h.signTest(E[a], E[b])));
