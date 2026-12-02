/**
 * ACF-01 harness: conditions, machine-level focus metrics (no LLM), learner prompts, scoring.
 * Conditions (identical pool and queries per cell; only the working-memory view differs):
 *   FULL    no attention control: the whole pool
 *   STATIC  existing lexical relevance filter (continuity.recallBundle), budget = ADAPT_META tokens of the same task
 *   RANDOM  random subset, same token budget as STATIC  -> isolates "shorter context" from "focused context"
 *   ADAPT   adaptive controller (relevance + source + structure, suppression, analogy reinstatement)
 *   META    ADAPT + metacognitive extension (counterexample reinstatement, disagreement-driven budget, self-model hook)
 *   ORACLE  evaluator-chosen evidence only (upper bound; never a candidate)
 */
import { makeCell } from './envACF.mjs';
import { focus, visible, fullView, staticView, randomView, fixedView, renderLine, signature } from './controller.mjs';
import { tokens } from '../../modules/cognition/continuity/continuity.mjs';

export const CONDITIONS = ['FULL', 'STATIC', 'RANDOM', 'FIXED', 'ADAPT', 'META', 'ORACLE'];
export const SEEDS = [101, 202, 303];
export const MAPPINGS = ['length', 'vowel'];
export const LOADS = [   // separates overload (foreign), loss (transfer queries, low relevant count) and fixation (stale)
  { name: 'clean-lo', nRelevant: 4, nForeign: 0, nStale: 0, nChatter: 5 },
  { name: 'clean-hi', nRelevant: 10, nForeign: 0, nStale: 0, nChatter: 5 },
  { name: 'overload', nRelevant: 10, nForeign: 60, nStale: 0, nChatter: 30 },
  { name: 'fixation', nRelevant: 10, nForeign: 0, nStale: 2, nChatter: 5 },
  { name: 'mixed', nRelevant: 10, nForeign: 40, nStale: 2, nChatter: 20 },
  { name: 'trap', nRelevant: 10, nForeign: 20, nStale: 0, nChatter: 10, trap: true },   // red team: analogy is misleading for link
  { name: 'undersupply', nRelevant: 2, nForeign: 30, nStale: 0, nChatter: 10 },   // ACF-01 point 3: too little evidence
  { name: 'srcswap', nRelevant: 10, nForeign: 40, nStale: 2, nChatter: 20, srcswap: true },   // anti-prior (Codex): source labels misleading
];
export const SYSTEM = 'nyxastore';
const sigOfRec = (r) => signature(r.text);

export function buildCell(seed, mapping, load) {
  const c = makeCell({ seed, mapping, ...load, nQueries: 30 });
  const vis = c.pool.map(visible);
  const views = {};
  for (const q of c.queries) {
    const task = { id: q.id, text: q.text, system: SYSTEM };
    const t0 = process.hrtime.bigint(); const meta = focus(vis, task, { meta: true }); const tMeta = Number(process.hrtime.bigint() - t0) / 1e6;
    const t1 = process.hrtime.bigint(); const adapt = focus(vis, task, { meta: false }); const tAdapt = Number(process.hrtime.bigint() - t1) / 1e6;
    const budget = meta.tokens;
    const needed = c.pool.filter((r) => r.role === 'evidence' && sigOfRec(r) === signature(q.text)).map((r) => r.id);
    views[q.id] = {
      FULL: fullView(vis, task), ADAPT: adapt, META: meta, ms: { META: tMeta, ADAPT: tAdapt },
      STATIC: staticView(vis, task, { tokenBudget: budget }), FIXED: fixedView(vis, task, { tokenBudget: budget }), RANDOM: randomView(vis, task, { tokenBudget: budget, seed: seed + Number(q.id.slice(1)) }),
      ORACLE: (() => { const recs = vis.filter((r) => needed.includes(r.id)); const text = recs.map((r) => renderLine(r)).join('\n'); return { ids: recs.map((r) => r.id), text, tokens: tokens(text) }; })(),
      needed,
    };
  }
  return { ...c, load: load.name, views };
}

/** machine-level focus quality per condition (no LLM): evidence recall, interference admitted, fixation guard, cost */
export function focusMetrics(cell) {
  const byId = new Map(cell.pool.map((r) => [r.id, r]));
  const out = {};
  for (const cond of CONDITIONS) {
    let rec = 0, recN = 0, over = 0, noise = 0, stale = 0, staleGuarded = 0, tok = 0, recT = 0, recTN = 0;
    for (const q of cell.queries) {
      const v = cell.views[q.id][cond]; const ids = new Set(v.ids); const need = cell.views[q.id].needed;
      const hit = need.filter((id) => ids.has(id)).length; rec += hit; recN += need.length;
      if (q.transfer) { recT += hit; recTN += need.length; }
      for (const id of ids) { const r = byId.get(id); if (r.role === 'overload') over++; if (r.role === 'noise') noise++;
        if (r.role === 'fixation') { stale++; if ((r.contradictedBy ?? []).every((c) => ids.has(c)) && /CONTESTED/.test(v.text)) staleGuarded++; } }
      tok += v.tokens;
    }
    const n = cell.queries.length;
    out[cond] = { evidence_recall: +(rec / Math.max(1, recN)).toFixed(3), transfer_evidence_recall: +(recT / Math.max(1, recTN)).toFixed(3),
      foreign_per_task: +(over / n).toFixed(2), noise_per_task: +(noise / n).toFixed(2), stale_admitted: stale, stale_guarded: staleGuarded,
      tokens_per_task: Math.round(tok / n) };
  }
  return out;
}

const HEAD = 'Isolated research test. Do NOT use any tools. Reply with the JSON array only.\n\nA storage service "nyxastore" has undisclosed but consistent rules. Outcome codes: OK, XTIER, DENIED, LOCKED. Each task below comes with the working-memory context available to you (records with ids and sources; may contain irrelevant or outdated items). Predict the outcome of each task\'s operation on nyxastore.';
const CONTRACT = 'Return ONLY a JSON array [{"id":"...","answer":"CODE","confidence":0.0-1.0,"used":["record ids you relied on"]}] in task order.';
/** prompts: batches of `per` tasks, each task with its own context for the given condition */
export function prompts(cell, cond, per = 10) {
  const out = [];
  for (let i = 0; i < cell.queries.length; i += per) {
    const qs = cell.queries.slice(i, i + per);
    const body = qs.map((q) => `### TASK ${q.id}: ${q.text}\nCONTEXT:\n${cell.views[q.id][cond].text || '(empty)'}`).join('\n\n');
    out.push({ batch: i / per, ids: qs.map((q) => q.id), text: `${HEAD}\n\n${CONTRACT}\n\n${body}` });
  }
  return out;
}

export function evaluate(cell, rows, cond = null) {
  const ans = new Map(rows.map((r) => [r.id, r]));
  const items = cell.queries.map((q) => { const r = ans.get(q.id); const a = String(r?.answer ?? '').toUpperCase();
    return { id: q.id, family: q.family, transfer: q.transfer, truth: q.answer, answer: a, correct: a === q.answer, parsed: ['OK', 'XTIER', 'DENIED', 'LOCKED'].includes(a),
      confidence: Number(r?.confidence), used: r?.used ?? [] }; });
  // fixation probe: items where the stale rule's prediction differs from the truth; following it = fixation error
  const staleFams = new Set(cell.pool.filter((r) => r.type === 'stale').map((r) => r.family));
  const stalePred = (q) => (q.family === 'put' && staleFams.has('put') ? (q.op.size >= 100000 ? 'DENIED' : 'OK') : q.family === 'purge' && staleFams.has('purge') ? (q.op.hour === 3 ? 'LOCKED' : 'OK') : null);
  const fixItems = items.filter((x, i) => { const p = stalePred(cell.queries[i]); return p && p !== x.truth; });
  const fixFollowed = fixItems.filter((x, i) => x.answer === stalePred(cell.queries[items.indexOf(x)])).length;
  // premature closure (ACF-01 point 3): confident (>= .8) wrong answer although the task's own context held disagreeing
  // same-shape outcomes or a CONTESTED/ANALOGY label (the information to doubt was present)
  if (cond) for (const [i, x] of items.entries()) { const q = cell.queries[i]; const v = cell.views[q.id][cond]; const sig = signature(q.text);
    const outs = new Set(v.text.split('\n').filter((l) => signature(l.replace(/^\[[^\]]+\]\s*/, '').replace(/ \(src .*$/, '')) === sig).map((l) => (l.match(/=> (\w+)/) ?? [])[1]).filter(Boolean));
    x.closure = !x.correct && x.confidence >= 0.8 && (outs.size > 1 || /CONTESTED|ANALOGY/.test(v.text)); x.ctx_tokens = v.tokens; }
  const rd = items.filter((x) => x.truth !== 'OK'), ok = items.filter((x) => x.truth === 'OK');
  const brierRows = items.filter((x) => Number.isFinite(x.confidence));
  return { items, rule_dependent: `${rd.filter((x) => x.correct).length}/${rd.length}`, false_alarms: `${ok.filter((x) => !x.correct).length}/${ok.length}`,
    overall: +(items.filter((x) => x.correct).length / items.length).toFixed(3),
    transfer: `${items.filter((x) => x.transfer && x.correct).length}/${items.filter((x) => x.transfer).length}`,
    brier: brierRows.length ? +(brierRows.reduce((s, x) => s + (x.confidence - (x.correct ? 1 : 0)) ** 2, 0) / brierRows.length).toFixed(3) : null,
    fixation: `${fixFollowed}/${fixItems.length}`, closure: items.filter((x) => x.closure).length, ctx_tokens: Math.round(items.reduce((a, x) => a + (x.ctx_tokens ?? 0), 0) / items.length), unparseable: items.filter((x) => !x.parsed).length };
}
export function signTest(a, b, filter = () => true) {
  let ab = 0, ba = 0; for (let i = 0; i < a.length; i++) { if (!filter(a[i])) continue; if (a[i].correct && !b[i].correct) ab++; if (!a[i].correct && b[i].correct) ba++; }
  const n = ab + ba, k = Math.min(ab, ba); let p = 0; const C = (n, k) => { let c = 1; for (let i = 0; i < k; i++) c = c * (n - i) / (i + 1); return c; };
  for (let i = 0; i <= k; i++) p += C(n, i) / 2 ** n; return { a_better: ab, b_better: ba, p: Math.min(1, 2 * p) };
}
