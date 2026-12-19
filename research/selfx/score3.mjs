// usage: node score3.mjs <split> <raw.json> -> prints primary (rule-dependent) accuracy, false-alarm rate, overall, per family
import fs from 'node:fs'; import * as h from './harness3.mjs';
const [split, file] = process.argv.slice(2); const t = h.split(split); const e = h.evaluate(t, JSON.parse(fs.readFileSync(file)));
const rd = e.items.filter((x, i) => t[i].answer !== 'OK'), ok = e.items.filter((x, i) => t[i].answer === 'OK');
const fa = ok.filter((x) => !x.correct).length; const k = rd.filter((x) => x.correct).length;
const out = { file, primary_rule_dependent: `${k}/${rd.length}`, primary_ci95: h.wilson(k, rd.length).map((v) => +v.toFixed(2)), false_alarms: `${fa}/${ok.length}`, overall: +e.accuracy.toFixed(3), per_family: e.per_family, errors: e.error_classes };
fs.writeFileSync(file.replace('.raw.json', '.eval.json'), JSON.stringify({ ...out, items: e.items }, null, 1)); console.log(JSON.stringify(out));
