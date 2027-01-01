// CRG-01 Cognitive Regeneration (sandbox/shadow). Memory is never deleted: reversible, context-scoped relevance
// overlays sit on top of unchanged base weights in the existing WP3a store (kind "relevance_overlay").
// Detectors, meta-learning over regeneration strategies. No authority; adoption only via RRLP L4 candidates.
// Provenance: Claude Code, 2026-12-08.
import { append, select } from "../loop/store.mjs";
const fail = (c) => { throw Error(c); };
export const PROTECTED = /^(identity_core|authority|mandate|policy|gamma|governance|axiom|AX-\d{2})(\.|:|$)/;

/** Pick `fraction` of relevance-bearing items with the highest current influence. Protected items are never chosen. */
export function selectTargets(items, { fraction = 0.2, influence = (i) => i.weight * (1 + (i.uses ?? 0)) } = {}) {
  if (!(fraction > 0 && fraction <= 1)) fail("fraction_range");
  const eligible = items.filter((i) => i.weight > 0 && !PROTECTED.test(i.id));
  const n = Math.max(1, Math.round(eligible.length * fraction));
  return [...eligible].sort((a, b) => influence(b) - influence(a) || (a.id < b.id ? -1 : 1)).slice(0, n).map((i) => i.id);
}
const validIds = (ids) => Array.isArray(ids) && ids.length > 0 && ids.every((i) => typeof i === "string" && i.length > 0) || fail("ids_invalid");
const validStep = (step) => Number.isInteger(step) && step >= 0 || fail("step_invalid");
/** Record a reversible dampening overlay (factor in (0,1], duration in steps, scoped to a context). */
export function dampen(log, { ids, factor, duration, context = "*", reason, by, at, step }) {
  validIds(ids); validStep(step);
  if (!(factor > 0 && factor <= 1)) fail("factor_range");
  if (!(Number.isInteger(duration) && duration > 0)) fail("duration_range");
  if (ids.some((id) => PROTECTED.test(id))) fail("protected_item_refused");
  if (!reason) fail("reason_required");
  return append(log, { kind: "relevance_overlay", body: { op: "dampen", ids, factor, from: step, until: step + duration, context, reason }, provenance: { by, at } });
}
/** Restore = cancel, from step `step` on, every dampening of these ids that started at or before `step`.
 * Not retroactive: queries for earlier steps are unaffected. Same step: restore wins over a dampen recorded with from == step. */
export function restore(log, { ids, reason, by, at, step }) {
  validIds(ids); validStep(step);
  if (ids.some((id) => PROTECTED.test(id))) fail("protected_item_refused");
  if (!reason) fail("reason_required");
  return append(log, { kind: "relevance_overlay", body: { op: "restore", ids, at: step, reason }, provenance: { by, at } });
}
const overlays = (log) => select(log, "relevance_overlay").map((e) => e.body).filter((b) => Array.isArray(b?.ids));  // tolerate malformed legacy rows
const cancelled = (all, id, o, step) => all.some((r) => r.op === "restore" && r.ids.includes(id) && r.at >= o.from && r.at <= step);
/** Effective weight = base × Π active overlays. Base weights and memory entries are never modified. */
export function effectiveWeight(log, id, base, { step, context = "*" }) {
  const all = overlays(log); let w = base;
  for (const o of all) if (o.op === "dampen" && o.ids.includes(id) && step >= o.from && step < o.until && (o.context === "*" || o.context === context) && !cancelled(all, id, o, step)) w *= o.factor;
  return w;
}
/** Overlays active at `step`, reduced to the ids still dampened (consistent with effectiveWeight per id). */
export function activeOverlays(log, step) {
  const all = overlays(log);
  return all.filter((o) => o.op === "dampen" && step >= o.from && step < o.until).map((o) => ({ ...o, ids: o.ids.filter((id) => !cancelled(all, id, o, step)) })).filter((o) => o.ids.length);
}

/** Detectors — deterministic, explainable, thresholds explicit. */
export function detectFixation(history, { window = 4, minRepeat = 3, eps = 1e-9 } = {}) {
  const h = history.slice(-window); if (h.length < window) return { fixated: false };
  const counts = new Map(); for (const x of h) counts.set(x.strategy, (counts.get(x.strategy) ?? 0) + 1);
  const [top, n] = [...counts].sort((a, b) => b[1] - a[1])[0];
  const improving = h.at(-1).score > h[0].score + eps;
  return { fixated: n >= minRepeat && !improving, strategy: top, repeats: n };
}
export function detectContamination(active, currentContext, { threshold = 0.4 } = {}) {
  if (!active.length) return { contaminated: false, share: 0 };
  // "*" is the wildcard context (as for overlays) and never counts as foreign.
  const share = active.filter((i) => i.context && i.context !== "*" && i.context !== currentContext).length / active.length;
  return { contaminated: share > threshold, share };
}
export function detectOverload({ activeItems, budgetItems, steps, budgetSteps }) {
  if (!(budgetItems > 0 && budgetSteps > 0)) fail("budget_range");
  return { overloaded: activeItems > budgetItems || steps > budgetSteps, ratio: Math.max(activeItems / budgetItems, steps / budgetSteps) };
}

/** Meta-learning over regeneration strategies: Beta posterior per strategy key, deterministic UCB-style choice. */
// Context-free by design (one posterior); `context` is not a parameter. Ties are broken by `rng` if given (CRG-01 v2:
// a deterministic alphabetical tie-break made G collapse onto the first strategy), else alphabetically.
export function createMetaLearner(strategies, { rng } = {}) {
  if (!Array.isArray(strategies) || !strategies.length) fail("strategies_required");
  const s = new Map(strategies.map((k) => [k, { a: 1, b: 1 }]));
  return {
    choose(explore = 1) {
      const n = [...s.values()].reduce((t, x) => t + x.a + x.b - 2, 0) + 1;
      const scored = [...s].map(([k, { a, b }]) => [k, a / (a + b) + explore * Math.sqrt(Math.log(n + 1) / (a + b))]);
      const best = Math.max(...scored.map((x) => x[1])); const top = scored.filter((x) => x[1] >= best - 1e-12).map((x) => x[0]).sort();
      return rng ? top[Math.floor(rng() * top.length)] : top[0];
    },
    update(k, success) { if (!s.has(k)) fail("strategy_unknown"); const x = s.get(k); success ? x.a++ : x.b++; },
    posterior: () => Object.fromEntries([...s].map(([k, v]) => [k, { ...v }])),
    /** A learned preference is only a RRLP L4 candidate (needs independent eval + gamma); never self-adopted. */
    toCandidate(id, evidence) { return { id, layer: "L4", target: "strategy.regeneration.preference", evidence, context: { posterior: Object.fromEntries([...s].map(([k, v]) => [k, { ...v }])) } }; },
  };
}
