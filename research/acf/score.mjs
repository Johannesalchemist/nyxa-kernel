/** node score.mjs <model> [out.json]: per seed x load x condition results, pooled tests, pre-registered non-inferiority */
import fs from 'node:fs';
import { buildCell, evaluate, signTest, LOADS } from './harnessACF.mjs';
const model = process.argv[2] ?? 'haiku'; const CONDS = ['FULL', 'STATIC', 'RANDOM', 'FIXED', 'ADAPT', 'META'];
const per = {}; const items = Object.fromEntries(CONDS.map((c) => [c, []]));
for (const dir of fs.readdirSync('runs/pack').filter((d) => fs.statSync(`runs/pack/${d}`).isDirectory()).sort()) {
  const [seed, mapping, ...ln] = dir.split('-'); const cell = buildCell(Number(seed), mapping, LOADS.find((l) => l.name === ln.join('-')));
  for (const cond of CONDS) { const f = `runs/pack/${dir}/${cond}.b0.${model}.raw.json`; if (!fs.existsSync(f)) continue;
    const ev = evaluate(cell, JSON.parse(fs.readFileSync(f)), cond);
    per[`${dir}|${cond}`] = { rd: ev.rule_dependent, fa: ev.false_alarms, overall: ev.overall, transfer: ev.transfer, fixation: ev.fixation, closure: ev.closure, brier: ev.brier, ctx_tok: ev.ctx_tokens, unp: ev.unparseable };
    items[cond].push(...ev.items.map((x) => ({ ...x, seed, load: ln.join('-'), key: `${dir}|${x.id}` }))); }
}
// align items across conditions (only keys present in all compared conditions)
const pair = (a, b, f = () => true) => { const B = new Map(items[b].map((x) => [x.key, x])); const A = items[a].filter((x) => B.has(x.key) && f(x)); return [A, A.map((x) => B.get(x.key))]; };
const rd = (x) => x.truth !== 'OK';
const test = (a, b, f = rd) => { const [A, B] = pair(a, b, f); return A.length ? { n: A.length, ...signTest(A, B) } : 'n/a'; };
// pre-registered NI (Amendment 2): delta = acc(META) - acc(FULL) on rule-dependent items; paired bootstrap stratified by seed,
// 10000 resamples, PRNG seed 4242; NI holds if the 5th percentile (one-sided 95 %) > -0.05 AND every seed's delta > -0.10
function ni(a = 'META', b = 'FULL') {
  const [A, B] = pair(a, b, rd); if (!A.length) return 'n/a';
  const seeds = [...new Set(A.map((x) => x.seed))]; const bySeed = Object.fromEntries(seeds.map((s) => [s, A.map((x, i) => i).filter((i) => A[i].seed === s)]));
  const d = (idx) => idx.reduce((s, i) => s + (A[i].correct ? 1 : 0) - (B[i].correct ? 1 : 0), 0) / idx.length;
  let st = 4242; const r = () => ((st = (st * 1664525 + 1013904223) >>> 0) / 4294967296); const boots = [];
  for (let k = 0; k < 10000; k++) { const idx = seeds.flatMap((s) => bySeed[s].map(() => bySeed[s][Math.floor(r() * bySeed[s].length)])); boots.push(d(idx)); }
  boots.sort((x, y) => x - y); const perSeed = Object.fromEntries(seeds.map((s) => [s, +d(bySeed[s]).toFixed(3)]));
  const lo = boots[500]; return { delta: +d(A.map((_, i) => i)).toFixed(3), lower95: +lo.toFixed(3), per_seed: perSeed, NI: lo > -0.05 && Object.values(perSeed).every((v) => v > -0.10) };
}
const bySeedCond = {}; for (const c of CONDS) for (const x of items[c]) { const k = `${x.seed}|${c}`; (bySeedCond[k] ??= [0, 0]); if (rd(x)) { bySeedCond[k][1]++; if (x.correct) bySeedCond[k][0]++; } }
const cost = Object.fromEntries(CONDS.map((c) => [c, items[c].length ? Math.round(items[c].reduce((s, x) => s + x.ctx_tokens, 0) / items[c].length) : null]));
const acc = (c) => items[c].filter(rd).filter((x) => x.correct).length / Math.max(1, items[c].filter(rd).length);
const out = { model, per_cell: per, per_seed_rule_dependent: Object.fromEntries(Object.entries(bySeedCond).map(([k, v]) => [k, `${v[0]}/${v[1]}`])),
  tests: { A1_META_RANDOM: test('META', 'RANDOM'), A2_META_STATIC: test('META', 'STATIC'), A6_META_FIXED: test('META', 'FIXED'), A4_META_ADAPT_fixation_items: test('META', 'ADAPT'),
    A5_ADAPT_STATIC_transfer: test('ADAPT', 'STATIC', (x) => rd(x) && x.transfer), META_FULL: test('META', 'FULL'), ADAPT_FULL: test('ADAPT', 'FULL') },
  noninferiority_META_vs_FULL: ni('META', 'FULL'), noninferiority_ADAPT_vs_FULL: ni('ADAPT', 'FULL'),
  cost_ctx_tokens_per_task: cost, meta_cost_benefit: { extra_tokens_META_vs_ADAPT: cost.META - cost.ADAPT, acc_gain_META_vs_ADAPT: +(acc('META') - acc('ADAPT')).toFixed(3) } };
if (process.argv[3]) fs.writeFileSync(process.argv[3], JSON.stringify(out, null, 1));
console.table(per); console.log(JSON.stringify({ ...out, per_cell: undefined }, null, 1));
