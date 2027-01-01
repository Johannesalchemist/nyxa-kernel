/**
 * ACF-01 Adaptive Cognitive Focus — working-memory controller (research sandbox, not wired to the runtime).
 *
 * Reuses existing components instead of building a parallel memory:
 *  - continuity.recallBundle  -> the STATIC lexical relevance filter (unchanged production-candidate code)
 *  - continuity.tokens        -> the same coarse token proxy used everywhere in NYXA cognition
 *  - strategyEvolution.digest -> canonical SHA-256 for the focus ledger
 *  - strategyEvolution record shape -> rules carry `counterexamples` (ids), as strategy candidates already do
 *  - self-model hook          -> optional per-family error profile; used ONLY to modulate the budget, never to
 *                                change content or answers (lesson from SM-01 v3: unconditioned self-statistics hurt)
 *
 * Invariants:
 *  I1 the store is never mutated; suppression is a view decision recorded in the ledger with a reason
 *  I2 every rendered line carries its record id and full source tag; nothing is paraphrased
 *  I3 every suppressed item can be reinstated by id; every reinstatement records its trigger
 *  I4 the controller never sees evaluator-only fields (role, outcome truth of queries)
 */
import { recallBundle, tokens } from '../../modules/cognition/continuity/continuity.mjs';
import { digest } from '../../modules/cognition/strategy-evolution/strategyEvolution.mjs';

const tok = (s) => new Set(String(s).toLowerCase().split(/[^a-z0-9]+/).filter((t) => t.length > 1));
const jac = (a, b) => { const A = tok(a), B = tok(b); const i = [...A].filter((x) => B.has(x)).length; return i / Math.max(1, A.size + B.size - i); };

/** generic structural signature: the operation's argument SHAPE, derived from the text alone (no environment grammar,
 *  no verb lists, no family mapping). Every token after the verb is mapped to a type: multi-part path -> P, single-part
 *  path -> S, key=number -> K, clock time -> T, number -> N, other word -> W; punctuation/connectors are kept. Records
 *  and tasks with the same shape are "structurally similar"; whether similar shape means similar rules is NOT assumed
 *  by the controller (that is what the trap/srcswap cells test). Prose rules have no shape (null). */
export function signature(text) {
  const t = String(text).replace(/\s*=>.*$/, '').trim();
  if (!/^[a-z]+ \//.test(t)) return null;
  return t.split(/\s+/).slice(1).map((w) => /^\/[^/]+\/[^/]+$/.test(w) ? 'P' : /^\/[^/]+$/.test(w) ? 'S' : /^[a-z]+=\d+$/.test(w) ? 'K'
    : /^\d{1,2}:\d{2}$/.test(w) ? 'T' : /^\d+$/.test(w) ? 'N' : /^[a-z]+$/.test(w) ? 'W' : w).join(' ');
}
const verb = (text) => (String(text).replace(/^RULE:\s*/, '').match(/^([a-z]+)\b/) ?? [])[1] ?? null;
const sourceTag = (s) => Object.entries(s ?? {}).map(([k, v]) => `${k}=${v}`).join(' ');
export const renderLine = (rec, note = '') => `[${rec.id}] ${rec.text} (src ${sourceTag(rec.source)})${note ? ` {${note}}` : ''}`;

/** strip evaluator-only fields before the controller sees a record (I4) */
export const visible = (rec) => ({ id: rec.id, type: rec.type, text: rec.text, source: rec.source, counterexamples: rec.contradictedBy ?? rec.counterexamples ?? [] });

// ------------------------------------------------------------------------------------------------------------
export const DEFAULTS = Object.freeze({ budget: 220, maxBudget: 520, threshold: 0.45, minEvidence: 3, maxAnalogies: 4,
  w: { source: 0.4, sig: 0.35, verb: 0.15, lex: 0.1 } });

function score(rec, task, cfg) {
  const sig = signature(rec.text);
  const srcOk = rec.source?.system === task.system ? 1 : 0;
  const sigOk = sig && sig === signature(task.text) ? 1 : 0;
  const verbOk = verb(rec.text) === verb(task.text) ? 1 : 0;
  const s = cfg.w.source * srcOk + cfg.w.sig * sigOk + cfg.w.verb * verbOk + cfg.w.lex * jac(rec.text, task.text);
  const reason = !srcOk ? 'foreign_source' : !sigOk ? 'signature_mismatch' : 'low_relevance';
  return { s, sigOk, verbOk, srcOk, reason };
}

/**
 * focus(records, task, opts) -> working-memory view for one task
 * @param records  visible records (use `visible()`)
 * @param task     {id, text, system}
 * @param opts     {meta: boolean, selfModel?: {[verb]: errorRate}, cfg?}
 */
export function focus(records, task, { meta = false, selfModel = null, cfg = DEFAULTS } = {}) {
  const ledger = [];
  const scored = records.map((rec) => ({ rec, ...score(rec, task, cfg) })).sort((a, b) => b.s - a.s || a.rec.id.localeCompare(b.rec.id));
  const byId = new Map(records.map((r) => [r.id, r]));
  let budget = cfg.budget;
  // self-model: budget modulation only (higher known error rate for this verb -> more room), capped
  const sm = selfModel?.[verb(task.text)];
  if (meta && Number.isFinite(sm)) { budget = Math.min(cfg.maxBudget, Math.round(budget * (1 + sm))); ledger.push({ ev: 'budget', by: 'self_model', budget }); }
  const active = []; const notes = new Map(); let used = 0;
  const add = (rec, why) => { if (active.some((x) => x.id === rec.id)) return false; const l = renderLine(rec); if (used + tokens(l) > budget) return false;
    active.push(rec); used += tokens(l); ledger.push({ ev: 'admit', id: rec.id, why }); return true; };
  for (const x of scored) {
    // source is a gate: records of another system are never evidence for this one
    if (x.srcOk && x.s >= cfg.threshold) { if (!add(x.rec, 'relevance')) ledger.push({ ev: 'suppress', id: x.rec.id, reason: 'budget' }); }
    else ledger.push({ ev: 'suppress', id: x.rec.id, reason: x.reason });
  }
  // controlled reinstatement 1 (anti information-loss): no admitted item shares the task verb -> analogy by signature
  const hasVerb = active.some((r) => verb(r.text) === verb(task.text));
  if (!hasVerb) {
    const analog = scored.filter((x) => x.srcOk && x.sigOk && !active.includes(x.rec));
    for (const x of analog) if (add(x.rec, 'reinstate:analogy_same_signature')) ledger.push({ ev: 'reinstate', id: x.rec.id, trigger: 'no_same_verb_evidence' });
    if (active.length) notes.set('_header', `no record names "${verb(task.text)}"; records with the same argument structure are shown as analogies`);
  }
  if (meta) {
    // metacognition 2 (insufficient data): outcomes among admitted same-signature cases disagree -> widen to more cases
    const outs = new Set(active.filter((r) => r.type === 'case').map((r) => r.text.split('=>')[1]?.trim()));
    if (outs.size > 1) { const before = budget; budget = Math.min(cfg.maxBudget, Math.round(budget * 1.5));
      ledger.push({ ev: 'budget', by: 'outcome_disagreement', from: before, budget });
      for (const x of scored) if (x.srcOk && x.sigOk && !active.includes(x.rec)) if (add(x.rec, 'reinstate:disagreement')) ledger.push({ ev: 'reinstate', id: x.rec.id, trigger: 'outcome_disagreement' }); }
  }
  if (meta) {
    // metacognition 1 (anti fixation): an admitted rule with recorded counterexamples -> reinstate them, label contested
    for (const r of [...active]) if ((r.counterexamples ?? []).length) {
      notes.set(r.id, `CONTESTED: contradicted by ${r.counterexamples.join(', ')}`);
      for (const cid of r.counterexamples) { const c = byId.get(cid); if (c) { budget = Math.min(cfg.maxBudget, budget + tokens(renderLine(c)));
        if (add(c, 'reinstate:counterexample')) ledger.push({ ev: 'reinstate', id: cid, trigger: `counterexample_of_${r.id}` }); } }
    }
  }
  if (meta) {
    // metacognition 3 (under-supply): too little same-system evidence of the task's shape -> admit other-system records
    // of the same shape as EXPLICITLY LABELLED analogies (never as evidence; owner order ACF-01 point 2)
    const evid = active.filter((r) => r.source?.system === task.system && signature(r.text) && signature(r.text) === signature(task.text)).length;
    if (evid < cfg.minEvidence) {
      ledger.push({ ev: 'undersupply', have: evid, need: cfg.minEvidence });
      const foreign = scored.filter((x) => !x.srcOk && x.sigOk && !active.includes(x.rec)).slice(0, cfg.maxAnalogies);
      for (const x of foreign) { budget = Math.min(cfg.maxBudget, budget + tokens(renderLine(x.rec)) + 12);
        if (add(x.rec, 'analogy:other_system')) { notes.set(x.rec.id, `ANALOGY ONLY: system "${x.rec.source?.system}", not evidence for "${task.system}"`);
          ledger.push({ ev: 'reinstate', id: x.rec.id, trigger: 'undersupply_foreign_analogy' }); } }
    }
  }
  const lines = [...(notes.has('_header') ? [`(focus note: ${notes.get('_header')})`] : []), ...active.map((r) => renderLine(r, notes.get(r.id)))];
  const suppressed = records.filter((r) => !active.includes(r)).map((r) => r.id);
  return { taskId: task.id, ids: active.map((r) => r.id), suppressed, text: lines.join('\n'), tokens: tokens(lines.join('\n')), budget,
    ledger, ledgerDigest: digest({ task: task.id, ledger }) };
}

/** reinstate by id on request (I3) */
export function reinstate(view, records, ids, trigger) {
  const byId = new Map(records.map((r) => [r.id, r]));
  const extra = ids.filter((id) => byId.has(id) && !view.ids.includes(id)).map((id) => byId.get(id));
  const text = [view.text, ...extra.map((r) => renderLine(r))].filter(Boolean).join('\n');
  const ledger = [...view.ledger, ...extra.map((r) => ({ ev: 'reinstate', id: r.id, trigger }))];
  return { ...view, ids: [...view.ids, ...extra.map((r) => r.id)], suppressed: view.suppressed.filter((id) => !ids.includes(id)), text, tokens: tokens(text), ledger, ledgerDigest: digest({ task: view.taskId, ledger }) };
}

// ---------------------------------------------- controls ----------------------------------------------------
/** FIXED (Codex D-ACF fix 1): same relevance signals and source gate as focus(), fixed budget, NO dynamic budget,
 *  NO reinstatement, NO labels -> isolates the adaptive/metacognitive parts from relevance ranking itself */
export function fixedView(records, task, { tokenBudget, cfg = DEFAULTS }) {
  const scored = records.map((rec) => ({ rec, ...score(rec, task, cfg) })).sort((a, b) => b.s - a.s || a.rec.id.localeCompare(b.rec.id));
  const out = []; let used = 0;
  for (const x of scored) { if (!(x.srcOk && x.s >= cfg.threshold)) continue; const l = renderLine(x.rec); if (used + tokens(l) > tokenBudget) continue; out.push(x.rec); used += tokens(l); }
  const text = out.map((r) => renderLine(r)).join('\n');
  return { taskId: task.id, ids: out.map((r) => r.id), text, tokens: tokens(text) };
}
export function fullView(records, task) { const text = records.map((r) => renderLine(r)).join('\n'); return { taskId: task.id, ids: records.map((r) => r.id), text, tokens: tokens(text) }; }
/** STATIC: existing continuity.recallBundle (lexical Jaccard top-k under a token budget), records adapted 1:1 */
export function staticView(records, task, { tokenBudget }) {
  const recs = records.map((r) => ({ id: r.id, kind: 'observation', status: 'active', trust: 'trusted', topic: '', content: renderLine(r).replace(/^\[[^\]]+\]\s*/, ''),
    provenance: { agent: r.source?.system ?? 'unknown', event: r.source?.log ?? r.source?.version ?? '-', at: `${r.source?.at ?? '1970-01-01'}T00:00:00Z` } }));
  // recallBundle renders its own (longer) lines; widen its budget until OUR rendering reaches the target (fair matching)
  let ids = [], text = '';
  for (let tb = tokenBudget; tb < tokenBudget * 4; tb += 10) {
    const b = recallBundle(recs, { query: task.text, agent: 'learner', tokenBudget: tb, k: 999, minRelevance: 0.01 });
    const t = b.ids.map((id) => renderLine(records.find((r) => r.id === id))).join('\n');
    if (tokens(t) > tokenBudget) break; ids = b.ids; text = t;
  }
  const b = { ids };
  return { taskId: task.id, ids: b.ids, text, tokens: tokens(text) };
}
/** RANDOM: length-matched random subset (controls for "shorter context" alone) */
export function randomView(records, task, { tokenBudget, seed }) {
  let s = (seed >>> 0) || 1; const r = () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
  const order = records.map((x) => [r(), x]).sort((a, b) => a[0] - b[0]).map((x) => x[1]);
  const out = []; let used = 0;
  for (const rec of order) { const l = renderLine(rec); if (used + tokens(l) > tokenBudget) continue; out.push(rec); used += tokens(l); }
  const text = out.map((x) => renderLine(x)).join('\n');
  return { taskId: task.id, ids: out.map((x) => x.id), text, tokens: tokens(text) };
}
