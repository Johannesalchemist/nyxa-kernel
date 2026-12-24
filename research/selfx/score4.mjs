// usage: node score4.mjs C1 C2 ... -> XMT-02 holdout scores per condition (+ eval files) and pre-registered sign tests
import fs from 'node:fs'; import * as h from './harness4.mjs';
const t = h.holdout(); const E = {}; const rows = {};
for (const c of process.argv.slice(2)) { const e = h.evaluate(t, JSON.parse(fs.readFileSync(`runs/x2-holdout.${c}.haiku.raw.json`))); E[c] = e; const { items, per_family, ...s } = e; rows[c] = s;
  fs.writeFileSync(`runs/x2-holdout.${c}.haiku.eval.json`, JSON.stringify(e, null, 1)); }
console.table(rows); for (const c in E) console.log(c, JSON.stringify(E[c].per_family));
const rd = (x) => x.want !== 'OK';
for (const [a, b] of [['R1', 'C'], ['R1', 'R0'], ['R1', 'E'], ['R2', 'R1'], ['R0', 'C'], ['C', 'A0'], ['B', 'A0'], ['E', 'C'], ['N', 'A0'], ['R0', 'A0']]) if (E[a] && E[b])
  console.log(`${a} vs ${b}`, 'rule-dep', JSON.stringify(h.signTest(E[a], E[b], rd)), 'all', JSON.stringify(h.signTest(E[a], E[b])), 'transfer-rd', JSON.stringify(h.signTest(E[a], E[b], (x) => rd(x) && x.transfer)));
