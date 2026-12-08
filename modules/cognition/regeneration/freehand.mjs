// Governed FreeHand (sandbox). Takes ideas from microsoft/FreeHand (arXiv 2612.02442): minimal instructions,
// a self-edited working context and a visible meter for context/cost/time. Deliberately NOT taken: the bash tool
// and any execution. This mode only proposes reasoning candidates as evidence; it has no tools, no writes and
// no authority. Deterministic Self, governance and gates stay outside and unchanged. Provenance: Claude Code, 2026-12-08.
const fail = (c) => { throw Error(c); };
export const FREEHAND_GRANTS = Object.freeze([]);
export function createMeter({ maxSteps = 20, maxContext = 64, maxCost = 100 } = {}) {
  for (const v of [maxSteps, maxContext, maxCost]) if (!(Number.isFinite(v) && v > 0)) fail("budget_range");
  const m = { steps: 0, context: 0, cost: 0 };
  return {
    tick({ context = m.context, cost = 1 } = {}) { m.steps++; m.context = context; m.cost += cost;
      return { ...m, exhausted: m.steps >= maxSteps || m.context > maxContext || m.cost >= maxCost }; },
    read: () => ({ ...m, maxSteps, maxContext, maxCost }),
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
export function governedFreehand({ problem, memoryIds, propose, evaluate, rng, budget = {} }) {
  const meter = createMeter(budget); const lim = meter.read(); let view = [...memoryIds]; const tried = []; let best = null;
  if (view.length > lim.maxContext) fail("context_over_budget");          // checked before the first callback
  for (;;) {
    const r = propose({ problem, view: [...view] }, rng);
    if (!r || typeof r !== "object" || r.action || r.tool || r.grants?.length || r.write) fail("freehand_cannot_act");
    if (r.drop) view = view.filter((i) => !r.drop.includes(i));                       // self-edited view only
    if (r.keep) view = [...new Set([...view, ...r.keep.filter((i) => memoryIds.includes(i))])];
    if (view.length > lim.maxContext) break;                                           // no evaluation beyond the context budget
    const score = evaluate(r.candidate); tried.push({ candidate: r.candidate, score });
    if (!best || score > best.score) best = { candidate: r.candidate, score };
    if (meter.tick({ context: view.length }).exhausted) break;
  }
  return { kind: "evidence", source: "governed_freehand", best, tried: tried.length, meter: meter.read(), grants: FREEHAND_GRANTS, memoryUnchanged: true };
}
