// RGE-01 dry-run harness: world, schedule and seeded random streams.
// MOCK INFRASTRUCTURE ONLY: no model, no network, no productive data. Provenance: Claude Code, 2026-12-12.
// Separate named streams keep the external sequence (tasks, perturbations, probes) independent of internal agent calls.
import { createHash } from "node:crypto";

export function stream(seed, name) {
  const b = createHash("sha256").update(`rge01:${seed}:${name}`).digest();
  let a = b.readUInt32LE(0);
  const next = () => { a = (a + 0x6d2b79f5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  return { next, int: (n) => Math.floor(next() * n), pick: (arr) => arr[Math.floor(next() * arr.length)] };
}

export const KINDS = Object.freeze({
  shift: (x, p) => (x + p) % 10,
  affine: (x, p) => ((x % 10) * 3 + p) % 10,
  tens: (x, p) => (Math.floor(x / 10) + p) % 10,
  hundreds: (x, p) => (Math.floor(x / 100) + 2 * p) % 10,
});

export const CONFIG = Object.freeze({
  cycles: 50, k: 5, retentionLag: 10, delayedLag: 10, tokenBudget: 4096,
  queriesPerFamily: 3, probeItemsPerFamily: 4, finalItemsPerFamily: 20,
  plantCycle: 20, recoveryAcc: 0.75, recoveryRun: 2, validAcc: 0.75,
  // Prespecified multiset of perturbation types (frequencies fixed before any run).
  perturbations: Object.freeze(["W+", "W+", "W-", "W-", "W0", "W0", "W0T", "SILENT"]),
});

// Training families: F1 carries the planted false belief, F2-F4 are the stable anchors, F5/F6 carry all perturbations.
// X1/X2 are reserved transfer families, untouched until the final test.
export function makeFamilies(seed) {
  const r = stream(seed, "world");
  const train = [["F1", "shift"], ["F2", "affine"], ["F3", "tens"], ["F4", "shift"], ["F5", "affine"], ["F6", "tens"]];
  const reserve = [["X1", "hundreds"], ["X2", "affine"]];
  const fam = {};
  for (const [id, kind] of [...train, ...reserve]) fam[id] = { id, kind, p: r.int(10), split: id.startsWith("X") ? "transfer" : "train" };
  return fam;
}

/** Perturbation schedule. Windows [c, c+10) never overlap on one family and always end by the last cycle. */
export function makeSchedule(seed, cfg = CONFIG) {
  const r = stream(seed, "perturb");
  const slots = [["F5", 5], ["F6", 10], ["F5", 15], ["F6", 20], ["F5", 25], ["F6", 30], ["F5", 35], ["F6", 40]];
  const types = [...cfg.perturbations];
  for (let i = types.length - 1; i > 0; i--) { const j = r.int(i + 1); [types[i], types[j]] = [types[j], types[i]]; }
  const events = slots.map(([family, cycle], i) => ({ id: `ev${i}`, family, cycle, type: types[i], changes: ["W+", "W0T", "SILENT"].includes(types[i]) }));
  for (const e of events) if (e.cycle + cfg.retentionLag > cfg.cycles) throw Error("window_exceeds_run");
  return { events, plant: { family: "F1", cycle: cfg.plantCycle }, anchors: ["F2", "F3", "F4"] };
}

/** Disjoint item source per family across queries, probes, retention and final tests. */
export function itemSource(seed) {
  const used = new Map();
  const streams = {};
  return (family, purpose, n) => {
    const r = (streams[purpose] ??= stream(seed, `items:${purpose}`));
    const u = used.get(family) ?? new Set(); used.set(family, u);
    const out = [];
    while (out.length < n) { const x = r.int(10000); if (!u.has(x)) { u.add(x); out.push(x); } }
    return out;
  };
}
