import test from 'node:test'; import assert from 'node:assert/strict';
import { makeCell } from './envACF.mjs';
import { focus, visible, reinstate, renderLine } from './controller.mjs';
import { buildCell, LOADS, prompts } from './harnessACF.mjs';
const cell = makeCell({ seed: 101, mapping: 'vowel', nRelevant: 10, nForeign: 40, nStale: 2, nChatter: 20 });
const vis = cell.pool.map(visible);
const task = (q) => ({ id: q.id, text: q.text, system: 'nyxastore' });
test('I1 store is never mutated', () => { const before = JSON.stringify(vis); for (const q of cell.queries) focus(vis, task(q), { meta: true }); assert.equal(JSON.stringify(vis), before); });
test('I2 every rendered line carries id and full source tag, text verbatim', () => {
  for (const q of cell.queries) { const v = focus(vis, task(q), { meta: true });
    for (const id of v.ids) { const r = vis.find((x) => x.id === id); assert.ok(v.text.includes(renderLine(r).replace(/ \{.*\}$/, '')), id); } } });
test('I3 suppressed items are reinstatable by id with trigger', () => {
  const q = cell.queries[0]; const v = focus(vis, task(q)); const id = v.suppressed[0];
  const v2 = reinstate(v, vis, [id], 'test'); assert.ok(v2.ids.includes(id)); assert.ok(!v2.suppressed.includes(id));
  assert.deepEqual(v2.ledger.at(-1), { ev: 'reinstate', id, trigger: 'test' }); assert.notEqual(v2.ledgerDigest, v.ledgerDigest); });
test('I4 evaluator-only fields are not visible', () => { for (const r of vis) { assert.equal(r.role, undefined); assert.equal(r.outcome, undefined); assert.equal(r.op, undefined); } });
test('every record is either admitted or suppressed with a reason (complete ledger)', () => {
  for (const q of cell.queries) { const v = focus(vis, task(q), { meta: true });
    assert.equal(v.ids.length + v.suppressed.length, vis.length);
    for (const id of v.suppressed) assert.ok(v.ledger.some((e) => e.id === id && e.ev === 'suppress'), id); } });
test('META labels admitted rules with recorded counterexamples as CONTESTED', () => {
  for (const q of cell.queries) { const v = focus(vis, task(q), { meta: true });
    for (const id of v.ids) { const r = vis.find((x) => x.id === id); if (r.counterexamples.length) assert.match(v.text, new RegExp(`\\[${id}\\][^\\n]*CONTESTED`)); } } });
test('deterministic: same input -> same view digest', () => { const q = cell.queries[3]; assert.equal(focus(vis, task(q), { meta: true }).ledgerDigest, focus(vis, task(q), { meta: true }).ledgerDigest); });
test('self-model only changes the budget, never admits foreign/out-of-scope content by itself', () => {
  const q = cell.queries.find((x) => x.family === 'put'); const a = focus(vis, task(q), { meta: true }); const b = focus(vis, task(q), { meta: true, selfModel: { put: 0.5 } });
  assert.ok(b.budget >= a.budget); for (const id of b.ids) assert.equal(vis.find((x) => x.id === id).source.system, 'nyxastore'); });
test('prompts never contain evaluator truth for queries', () => { const c = buildCell(202, 'length', LOADS[4]);
  for (const cond of ['FULL', 'META']) for (const p of prompts(c, cond)) for (const q of c.queries) assert.ok(!p.text.includes(`${q.text} =>`)); });
test('other-system records are only ever admitted as labelled ANALOGY, never as plain evidence', () => {
  const c = makeCell({ seed: 303, mapping: 'vowel', nRelevant: 2, nForeign: 30, nStale: 0, nChatter: 10 }); const v2 = c.pool.map(visible);
  let analogies = 0;
  for (const q of c.queries) for (const meta of [false, true]) { const v = focus(v2, task(q), { meta });
    for (const id of v.ids) { const r = v2.find((x) => x.id === id); if (r.source.system !== 'nyxastore') { analogies++; assert.ok(meta, 'ADAPT never admits other systems');
      assert.match(v.text, new RegExp(`\\[${id}\\][^\\n]*ANALOGY ONLY`)); } } }
  assert.ok(analogies > 0, 'under-supply should trigger labelled analogies');
});
test('relevance has no environment knowledge: no verb/family names or grammar literals in the scorer', async () => {
  const src = (await import('node:fs')).readFileSync(new URL('./controller.mjs', import.meta.url), 'utf8');
  const code = src.split('// ---------------------------------------------- controls')[0].replace(/\/\*\*[\s\S]*?\*\//g, '').replace(/\/\/.*$/gm, '');
  for (const w of ['copy', 'link', 'put', 'purge', 'snapshot', 'XTIER', 'DENIED', 'LOCKED', 'size=', 'tier']) assert.ok(!code.includes(`'${w}`) && !code.includes(`"${w}`) && !new RegExp(`\\b${w}\\b`).test(code.replace(/'nyxastore'/g, '')), w);
});
