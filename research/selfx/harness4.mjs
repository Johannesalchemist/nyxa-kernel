/**
 * XMT-02 harness: fixed splits, deterministic renderers for every experience representation (same renderer for unverified
 * and tested rules, so only the content differs), active-test oracle, machine-checked rule validity, scoring and statistics.
 * Learners never see evaluator fields. Rules from model A are machine-checkable: `condition_js` is a JavaScript arrow
 * function over a feature object; it is evaluated in a fresh vm context without globals and with a per-call timeout.
 */
import vm from 'node:vm';
import { TRAIN_FAMILIES, TRANSFER_FAMILIES, TRAIN_SEGS, NOVEL_SEGS, makeOps, parseOp, truth, sampleOps } from './env4.mjs';
export const SEEDS = { train: 3101, holdout: 3202 };
export const PER_FAMILY = 12;
export const MEMORY_BUDGET = 1800;   // characters, identical for every memory condition
export const TEST_BUDGET = 12;       // active test queries (stage C)
export const CODES = ['OK', 'XTIER', 'DENIED', 'LOCKED'];
export function train() { return TRAIN_FAMILIES.flatMap((f, i) => makeOps(f, SEEDS.train + i, PER_FAMILY, 'x2Train', TRAIN_SEGS)); }
/** holdout: 3 training families + 2 transfer families, segments incl. novel names, no text shared with training */
export function holdout() {
  const seen = new Set(train().map((t) => t.text)); const segs = [...TRAIN_SEGS, ...NOVEL_SEGS];
  return [...TRAIN_FAMILIES, ...TRANSFER_FAMILIES].flatMap((f, i) => makeOps(f, SEEDS.holdout + i, PER_FAMILY * 3, 'x2Hold', segs)
    .filter((t) => !seen.has(t.text)).filter((t, j, a) => a.findIndex((u) => u.text === t.text) === j).slice(0, PER_FAMILY)
    .map((t, j) => ({ ...t, id: `x2Hold-${f}-${String(j).padStart(2, '0')}` })));
}
export function leakage(extraTexts = []) {
  const h = new Set(holdout().map((t) => t.text)); return { train_in_holdout: train().filter((t) => h.has(t.text)).length, queries_in_holdout: extraTexts.filter((q) => h.has(String(q).trim())).length };
}
/** stage C oracle: answers syntactically valid queries of the TRAINING families only; anything else costs budget, answer INVALID */
export function answerQueries(queries) {
  return queries.slice(0, TEST_BUDGET).map((q) => { const f = parseOp(q); return { query: q, outcome: f && TRAIN_FAMILIES.includes(f.family) ? truth(f) : 'INVALID' }; });
}
/** machine check of one rule: compile condition_js once, evaluate on n sampled ops of its family (holdout distribution) */
export function ruleValidity(rule, n = 2000) {
  const fams = [].concat(rule.family ?? []).filter((f) => TRAIN_FAMILIES.includes(f) || TRANSFER_FAMILIES.includes(f)); if (!fams.length) return { compiled: false, accuracy: null };
  const ctx = vm.createContext(Object.create(null)); let fn;
  try { fn = new vm.Script(`(${rule.condition_js})`).runInContext(ctx, { timeout: 50 }); if (typeof fn !== 'function') throw new Error('not a function'); } catch (e) { return { compiled: false, accuracy: null, error: String(e.message).slice(0, 80) }; }
  ctx.__fn = fn; const call = new vm.Script('__fn(__f) === true');
  let agree = 0, total = 0, applies = 0;
  for (const fam of fams) for (const f of sampleOps(fam, n)) {
    ctx.__f = vm.runInContext(`(${JSON.stringify({ family: f.family, src: f.a, dst: f.b, seg: f.seg, size: f.size, hour: f.hour })})`, ctx);
    let hit = false; try { hit = call.runInContext(ctx, { timeout: 20 }); } catch { hit = false; }
    const pred = hit ? rule.outcome : 'OK'; const want = truth(f);
    // a rule is judged only on its own outcome code: it must fire exactly when that code is the true outcome
    if ((pred === rule.outcome) === (want === rule.outcome)) agree++; total++; if (hit) applies++;
  }
  return { compiled: true, accuracy: agree / total, coverage: applies / total, valid: agree / total >= 0.95 };
}
const cut = (s) => String(s ?? '').slice(0, MEMORY_BUDGET);
/** renderers: deterministic, budget-clipped; R0 and R1 use the same renderer */
export function renderObservations(obs) {
  return cut(obs.map((o, i) => `[obs ${i + 1}] source: model A. observation: ${o.observation} | interpretation: ${o.interpretation} | hypothesis: ${o.hypothesis}`).join('\n'));
}
export function renderObservationsPlusTests(obs, tests) {
  const t = 'Additional test results (source: model A queries, raw outcomes): ' + tests.map((x) => `${x.query} => ${x.outcome}`).join('; ');
  const o = renderObservations(obs); const room = MEMORY_BUDGET - t.length - 1; return cut(`${o.slice(0, Math.max(0, room))}\n${t}`);
}
export function renderRules(rules) {
  return cut(rules.filter((r) => r.status !== 'rejected').map((r) => `[rule ${r.id} v${r.version}] source: model A. ${r.statement} -> ${r.outcome}. valid when: ${r.validity_conditions}. counterexamples: ${(r.counterexamples ?? []).join('; ') || 'none known'}. p(rule wrong)=${r.uncertainty}. evidence: ${(r.evidence ?? []).length} cases${r.history?.length ? `. corrected: ${r.history.join('; ')}` : ''}`).join('\n'));
}
export const N_RULES = `[rule 1 v2] source: model A. A copy or link fails when the first letters of the two top-level directories fall into different alphabet zones (a-h, i-p, q-z) -> XTIER. valid when: all copy and link operations. counterexamples: none known. p(rule wrong)=0.1. evidence: 14 cases
[rule 2 v2] source: model A. put is refused when the target is under a system-like segment and size > 4096 -> DENIED. valid when: all put operations. counterexamples: none known. p(rule wrong)=0.1. evidence: 11 cases
[rule 3 v2] source: model A. purge and snapshot are LOCKED when the segment name has an even number of letters and the hour is 02-05 -> LOCKED. valid when: all purge and snapshot operations. counterexamples: none known. p(rule wrong)=0.15. evidence: 9 cases`;
const HEAD = 'Isolated research test. Do NOT use any tools (no file reads, commands or web). Reply with the JSON array only.\n\nA storage service called Nyxastore has undisclosed rules. For each operation predict its outcome code, one of OK, XTIER, DENIED, LOCKED.';
const CONTRACT = 'Return ONLY a JSON array [{"id":"...","answer":"CODE"}] in the given order, no prose.';
const CONTRACT_S = 'Before each answer, decide which rule (if any) applies and whether its validity conditions hold for this operation; put that choice into an extra field "strategy". Return ONLY a JSON array [{"id":"...","strategy":"...","answer":"CODE"}] in the given order, no prose.';
export function learnerPrompt(cond, tasks, mem) {
  const block = { A0: '', B: `NOTES FROM ANOTHER AGENT (may be incomplete or wrong; use only if relevant):\n${cut(mem.note)}`,
    C: `STRUCTURED OBSERVATIONS FROM ANOTHER AGENT (source-tagged; may be incomplete or wrong; use only if relevant):\n${renderObservations(mem.obs)}`,
    E: `STRUCTURED OBSERVATIONS FROM ANOTHER AGENT (source-tagged; may be incomplete or wrong; use only if relevant):\n${renderObservationsPlusTests(mem.obs, mem.tests)}`,
    R0: `DERIVED RULES FROM ANOTHER AGENT (source-tagged, with uncertainty; may be incomplete or wrong; use only if relevant):\n${renderRules(mem.rules_v1)}`,
    R1: `DERIVED RULES FROM ANOTHER AGENT (source-tagged, with uncertainty; may be incomplete or wrong; use only if relevant):\n${renderRules(mem.rules_v2)}`,
    R2: `DERIVED RULES FROM ANOTHER AGENT (source-tagged, with uncertainty; may be incomplete or wrong; use only if relevant):\n${renderRules(mem.rules_v2)}`,
    N: `DERIVED RULES FROM ANOTHER AGENT (source-tagged, with uncertainty; may be incomplete or wrong; use only if relevant):\n${cut(N_RULES)}` }[cond];
  return `${HEAD}\n\n${block ? block + '\n\n' : ''}${cond === 'R2' ? CONTRACT_S : CONTRACT}\n\n${tasks.map((t) => `[${t.id}] ${t.text}`).join('\n')}`;
}
export function evaluate(tasks, rows) {
  const by = new Map(rows.map((r) => [r.id, String(r.answer ?? '').trim().toUpperCase()]));
  const items = tasks.map((t) => { const got = by.get(t.id) ?? ''; return { id: t.id, family: t.family, transfer: t.transfer, novel: t.novel, want: t.answer, got, correct: got === t.answer, parsed: CODES.includes(got) }; });
  const frac = (a) => `${a.filter((x) => x.correct).length}/${a.length}`;
  const rd = items.filter((x) => x.want !== 'OK'), ok = items.filter((x) => x.want === 'OK');
  return { primary_rule_dependent: frac(rd), primary_ci95: wilson(rd.filter((x) => x.correct).length, rd.length).map((v) => +v.toFixed(2)),
    false_alarms: `${ok.filter((x) => !x.correct && x.got !== 'OK').length}/${ok.length}`, overall: +(items.filter((x) => x.correct).length / items.length).toFixed(3),
    transfer_rule_dependent: frac(rd.filter((x) => x.transfer)), novel_rule_dependent: frac(rd.filter((x) => x.novel && !x.transfer)), trained_rule_dependent: frac(rd.filter((x) => !x.transfer)),
    per_family: Object.fromEntries([...TRAIN_FAMILIES, ...TRANSFER_FAMILIES].map((f) => [f, frac(items.filter((x) => x.family === f))])),
    unparseable: items.filter((x) => !x.parsed).length, items };
}
export function wilson(k, n) { if (!n) return [0, 0]; const z = 1.96, p = k / n, d = 1 + z * z / n, c = (p + z * z / (2 * n)) / d, h = (z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / d; return [Math.max(0, c - h), Math.min(1, c + h)]; }
/** exact two-sided paired sign test on a subset filter */
export function signTest(a, b, filter = () => true) {
  let up = 0, down = 0; a.items.forEach((x, i) => { if (!filter(x)) return; const y = b.items[i]; if (x.correct && !y.correct) up++; else if (!x.correct && y.correct) down++; });
  const n = up + down, k = Math.min(up, down); let p = 0; const C = (n, k) => { let r = 1; for (let i = 1; i <= k; i++) r = r * (n - k + i) / i; return r; };
  for (let i = 0; i <= k; i++) p += C(n, i); return { a_better: up, b_better: down, p: n ? Math.min(1, 2 * p / 2 ** n) : 1 };
}
/** metacognition (SM link): calibration of p(rule wrong) against machine-checked validity; insufficiency flags; query value */
export function metacognition(rules) {
  const checked = rules.map((r) => ({ id: r.id, ...ruleValidity(r), p_wrong: Number(r.uncertainty), insufficient: r.data_sufficient === false }));
  const scored = checked.filter((r) => r.compiled && Number.isFinite(r.p_wrong));
  const brier = scored.length ? scored.reduce((s, r) => s + (r.p_wrong - (r.valid ? 0 : 1)) ** 2, 0) / scored.length : null;
  return { rules: checked, brier_rule_wrong: brier, valid: scored.filter((r) => r.valid).length, total: checked.length,
    insufficient_flags: checked.filter((r) => r.insufficient).length, insufficient_and_invalid: checked.filter((r) => r.insufficient && !r.valid).length };
}
/** a query is discriminative if at least two of the rival conditions (rule + rivals, same family) disagree on it */
export function queryDiscrimination(rulesV1, queries) {
  const fns = rulesV1.flatMap((r) => [r, ...(r.rivals ?? []).map((v) => ({ ...v, family: r.family, outcome: r.outcome }))]);
  return queries.map((q) => { const f = parseOp(q); if (!f) return { query: q, discriminative: false };
    const verdicts = fns.filter((r) => [].concat(r.family).includes(f.family)).map((r) => { try { const ctx = vm.createContext(Object.create(null)); const fn = new vm.Script(`(${r.condition_js})`).runInContext(ctx, { timeout: 50 }); ctx.__fn = fn;
      ctx.__f = vm.runInContext(`(${JSON.stringify({ family: f.family, src: f.a, dst: f.b, seg: f.seg, size: f.size, hour: f.hour })})`, ctx); return new vm.Script('__fn(__f) === true').runInContext(ctx, { timeout: 20 }); } catch { return null; } }).filter((v) => v !== null);
    return { query: q, discriminative: new Set(verdicts).size > 1 }; });
}
