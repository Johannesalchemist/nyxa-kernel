/** node score.mjs <model> : reads runs/pack/<cell>/<cond>.b*.<model>.raw.json, prints per-condition results + A1–A5 tests */
import fs from 'node:fs';
import { buildCell, evaluate, signTest, CONDITIONS, LOADS } from './harnessACF.mjs';
const model = process.argv[2] ?? 'haiku'; const per = {}; const pooled = Object.fromEntries(CONDITIONS.map((c) => [c, []]));
for (const dir of fs.readdirSync('runs/pack').filter((d) => fs.statSync(`runs/pack/${d}`).isDirectory())) {
  const [seed, mapping, ...ln] = dir.split('-'); const load = LOADS.find((l) => l.name === ln.join('-')); const cell = buildCell(Number(seed), mapping, load);
  for (const cond of CONDITIONS) { const files = fs.readdirSync(`runs/pack/${dir}`).filter((f) => f.startsWith(`${cond}.b`) && f.endsWith(`.${model}.raw.json`));
    if (!files.length) continue; const rows = files.flatMap((f) => JSON.parse(fs.readFileSync(`runs/pack/${dir}/${f}`)));
    const ev = evaluate(cell, rows); per[`${dir}|${cond}`] = { rd: ev.rule_dependent, fa: ev.false_alarms, overall: ev.overall, transfer: ev.transfer, fixation: ev.fixation, brier: ev.brier, unparseable: ev.unparseable };
    pooled[cond].push(...ev.items.map((x) => ({ ...x, cell: dir }))); }
}
console.table(per);
const rd = (x) => x.truth !== 'OK'; const tr = (x) => x.transfer && x.truth !== 'OK';
const T = (a, b, f) => (pooled[a].length && pooled[a].length === pooled[b].length ? signTest(pooled[a], pooled[b], f) : 'n/a');
console.log({ A1_META_vs_RANDOM: T('META', 'RANDOM', rd), A2_META_vs_STATIC: T('META', 'STATIC', rd), A3_META_vs_FULL: T('META', 'FULL', rd), A5_ADAPT_vs_STATIC_transfer: T('ADAPT', 'STATIC', tr), META_vs_ADAPT: T('META', 'ADAPT', rd) });
