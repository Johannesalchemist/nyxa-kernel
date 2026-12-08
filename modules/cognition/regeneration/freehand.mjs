// Governed FreeHand (sandbox). Takes ideas from microsoft/FreeHand (arXiv 2612.02442): minimal instructions,
// a self-edited working context and a visible meter for context/cost/time. Deliberately NOT taken: the bash tool
// and any execution. This mode only proposes reasoning candidates as evidence; it has no tools, no writes and
// no authority. Deterministic Self, governance and gates stay outside and unchanged. Provenance: Claude Code, 2026-12-08.
const fail = (c) => { throw Error(c); };
export const FREEHAND_GRANTS = Object.freeze([]);
export function createMeter({ maxSteps = 20, maxContext = 64, maxCost = 100, maxMs = 2000 } = {}) {
  for (const v of [maxSteps, maxContext, maxCost, maxMs]) if (!(Number.isFinite(v) && v > 0)) fail("budget_range");
  const m = { steps: 0, context: 0, cost: 0 };
  return {
    tick({ context = m.context, cost = 1 } = {}) { m.steps++; m.context = context; m.cost += cost;
      return { ...m, exhausted: m.steps >= maxSteps || m.context > maxContext || m.cost >= maxCost }; },
    read: () => ({ ...m, maxSteps, maxContext, maxCost, maxMs }),
  };
}
/**
 * Open reasoning space: `propose(workingContext, rng)` returns {candidate, keep?:string[], drop?:string[]};
 * the mode edits ONLY its own working-context view (ids), never memory. Returns evidence, never actions.
 * Trust boundary (Codex review 2026-12-08): propose/evaluate are caller-supplied closures. This function enforces budgets
 * and refuses action-shaped proposals, but it cannot stop side effects inside the callbacks themselves; `memoryUnchanged`
 * refers to this function's own working copy. Callers needing stronger guarantees must run the callbacks in an isolated
 * executor without tools (the governed default: pure functions, no I/O).
 */
// CRG-01 v2.2 isolation: callbacks see only deep-frozen copies, must be synchronous, must return plain data;
// scores must be finite numbers; a wall-clock hard budget (maxMs) is checked after every callback.
const freeze = (v) => { if (v && typeof v === "object") { Object.values(v).forEach(freeze); Object.freeze(v); } return v; };
const plain = (v) => freeze(structuredClone(v));
const isThenable = (v) => v != null && typeof v.then === "function";
export function governedFreehand({ problem, memoryIds, propose, evaluate, rng, budget = {}, now = Date.now }) {
  if (typeof propose !== "function" || typeof evaluate !== "function") fail("callbacks_required");
  const meter = createMeter(budget); const lim = meter.read(); const ids = plain(memoryIds); let view = [...ids]; const tried = []; let best = null;
  if (view.length > lim.maxContext) fail("context_over_budget");          // checked before the first callback
  const t0 = now(); const overTime = () => now() - t0 > lim.maxMs; let stop = null;
  for (;;) {
    let r = propose(plain({ problem, view }), rng);
    if (isThenable(r)) fail("freehand_async_refused");
    if (!r || typeof r !== "object" || r.action || r.tool || r.grants?.length || r.write) fail("freehand_cannot_act");
    try { r = plain(r); } catch { fail("freehand_non_plain_output"); }                  // functions/handles cannot cross
    if (overTime()) { stop = "time_budget"; break; }
    if (r.drop) view = view.filter((i) => !r.drop.includes(i));                       // self-edited view only
    if (r.keep) view = [...new Set([...view, ...r.keep.filter((i) => ids.includes(i))])];
    if (view.length > lim.maxContext) { stop = "context_budget"; break; }              // no evaluation beyond the context budget
    const score = evaluate(r.candidate);
    if (isThenable(score)) fail("freehand_async_refused");
    if (typeof score !== "number" || !Number.isFinite(score)) fail("freehand_score_invalid");
    if (overTime()) { stop = "time_budget"; break; }
    tried.push({ candidate: r.candidate, score });
    if (!best || score > best.score) best = { candidate: r.candidate, score };
    if (meter.tick({ context: view.length }).exhausted) { stop = "meter"; break; }
  }
  return { kind: "evidence", source: "governed_freehand", best, tried: tried.length, stop, meter: meter.read(), grants: FREEHAND_GRANTS, memoryUnchanged: true };
}
