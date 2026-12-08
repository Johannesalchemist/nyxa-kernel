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
/** Record a reversible dampening overlay (factor in (0,1], duration in steps, scoped to a context). */
export function dampen(log, { ids, factor, duration, context = "*", reason, by, at, step }) {
  if (!(factor > 0 && factor <= 1)) fail("factor_range");
  if (!(Number.isInteger(duration) && duration > 0)) fail("duration_range");
  if (ids.some((id) => PROTECTED.test(id))) fail("protected_item_refused");
  if (!reason) fail("reason_required");
  return append(log, { kind: "relevance_overlay", body: { op: "dampen", ids, factor, from: step, until: step + duration, context, reason }, provenance: { by, at } });
}
export function restore(log, { ids, reason, by, at, step }) {
  return append(log, { kind: "relevance_overlay", body: { op: "restore", ids, at: step, reason }, provenance: { by, at } });
}
/** Effective weight = base × Π active overlays. Base weights and memory entries are never modified. */
export function effectiveWeight(log, id, base, { step, context = "*" }) {
  let w = base, restoredAt = -1;
  const ov = select(log, "relevance_overlay", (b) => b.ids.includes(id)).map((e) => e.body);
  for (const o of ov) if (o.op === "restore") restoredAt = Math.max(restoredAt, o.at);
  for (const o of ov) if (o.op === "dampen" && o.from > restoredAt && step >= o.from && step < o.until && (o.context === "*" || o.context === context)) w *= o.factor;
  return w;
}
export function activeOverlays(log, step) {
  const all = select(log, "relevance_overlay").map((e) => e.body);
  return all.filter((o) => o.op === "dampen" && step >= o.from && step < o.until && !all.some((r) => r.op === "restore" && r.at >= o.from && r.ids.some((i) => o.ids.includes(i))));
}

/** Detectors — deterministic, explainable, thresholds explicit. */
export function detectFixation(history, { window = 4, minRepeat = 3, eps = 1e-9 }) {
  const h = history.slice(-window); if (h.length < window) return { fixated: false };
  const counts = {}; for (const x of h) counts[x.strategy] = (counts[x.strategy] ?? 0) + 1;
  const [top, n] = Object.entries(counts).sort((a, b) => b[1] - a[1])[0];
  const improving = h.at(-1).score > h[0].score + eps;
  return { fixated: n >= minRepeat && !improving, strategy: top, repeats: n };
}
export function detectContamination(active, currentContext, { threshold = 0.4 }) {
  if (!active.length) return { contaminated: false, share: 0 };
  const share = active.filter((i) => i.context && i.context !== currentContext).length / active.length;
  return { contaminated: share > threshold, share };
}
export function detectOverload({ activeItems, budgetItems, steps, budgetSteps }) {
  return { overloaded: activeItems > budgetItems || steps > budgetSteps, ratio: Math.max(activeItems / budgetItems, steps / budgetSteps) };
}

/** Meta-learning over regeneration strategies: Beta posterior per strategy key, deterministic UCB-style choice. */
export function createMetaLearner(strategies) {
  const s = Object.fromEntries(strategies.map((k) => [k, { a: 1, b: 1 }]));
  return {
    choose(context = "*", explore = 1) {
      const n = Object.values(s).reduce((t, x) => t + x.a + x.b - 2, 0) + 1;
      return Object.entries(s).map(([k, { a, b }]) => [k, a / (a + b) + explore * Math.sqrt(Math.log(n + 1) / (a + b))]).sort((x, y) => y[1] - x[1] || (x[0] < y[0] ? -1 : 1))[0][0];
    },
    update(k, success) { if (!s[k]) fail("strategy_unknown"); success ? s[k].a++ : s[k].b++; },
    posterior: () => structuredClone(s),
    /** A learned preference is only a RRLP L4 candidate (needs independent eval + gamma); never self-adopted. */
    toCandidate(id, evidence) { return { id, layer: "L4", target: "strategy.regeneration.preference", evidence, context: { posterior: structuredClone(s) } }; },
  };
}
