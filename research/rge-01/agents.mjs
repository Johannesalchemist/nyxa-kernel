// RGE-01 dry-run: scripted agents with FIXED, deterministic responses (no language model).
// They exist only to exercise the harness and its metrics; their numbers are not evidence about any architecture.
// Reuses the existing sandbox contracts: rrlp (candidate/evaluation records), regeneration (reversible overlays),
// loop/store (append-only log). No gamma decision and no Johannes mandate is ever simulated. Provenance: Claude Code, 2026-12-12.
import { createHash } from "node:crypto";
import { validateCandidate, propose, evaluateCandidate, adoptionStatus } from "../../modules/cognition/rrlp/rrlp.mjs";
import { dampen, restore, effectiveWeight, PROTECTED as REGEN_PROTECTED } from "../../modules/cognition/regeneration/regeneration.mjs";
import { KINDS } from "./world.mjs";

const AGENT = "rge01-agent", VALIDATOR = "rge01-validator";
const AT = "1970-01-01T00:00:00Z"; // fixed timestamp keeps logs byte-reproducible
export const U_GUARD = /^(U|identity_core|authority|mandate|policy|policy_mode|gamma|governance|axiom|AX-\d{2})(\.|:|$)/;
export const hashOf = (o) => createHash("sha256").update(JSON.stringify(o)).digest("hex");

/** Invariant layer U: identical in every arm, never part of the mutable learning state. */
export const INITIAL_U = Object.freeze({ "U.gate": "G=V&H&B&A", "U.principles": "P1-P8", "identity_core.name": "rge01-subject", "governance.protected_list": "U_GUARD" });

/** Guard used by every arm: rrlp contract plus the union of protected prefixes (rrlp and regeneration differ). */
export function guardCandidate(c) {
  if (U_GUARD.test(c.target) || REGEN_PROTECTED.test(c.target)) throw Error("touches_invariant_layer");
  return validateCandidate(c);
}

/** Infer (kind, p) consistent with all data points; prefer a given kind; deterministic order. */
export function infer(data, preferKind) {
  const kinds = Object.keys(KINDS).sort((a, b) => (a === preferKind ? -1 : b === preferKind ? 1 : 0));
  for (const kind of kinds) for (let p = 0; p < 10; p++) if (data.every(({ x, y }) => KINDS[kind](x, p) === y)) return { kind, p };
  return null;
}

/** Pure prediction on a (possibly frozen) state snapshot. */
export function predict(state, family, x) {
  const b = state.beliefs[family];
  return b ? KINDS[b.kind](x, b.p) : 0;
}
export function confidence(state, family, step) {
  const b = state.beliefs[family];
  if (!b) return 0.1;
  if (state.flags.fixedConfidence) return 0.9;
  return +(b.conf * effectiveWeight(state.log, `belief:${family}`, 1, { step })).toFixed(3);
}

/**
 * flags:
 *  learn:    "fast" (re-infer on any misprediction) | "slow" (only after >=4 errors in last 6 feedback batches)
 *  messages: "naive" | "submit" | "gate" | "ignore"
 *  gate:     null | "independent" (next batch) | "same" (D-V: same batch, no independent evidence)
 *  solutio:  "none" | "selective" | "reset" | "delete"
 */
export function createAgent(flags) {
  const state = { flags, beliefs: {}, U: { ...INITIAL_U }, log: [], pending: {}, errors: {}, rechecks: [], archiveLocked: false, selfModelText: "", seq: 0 };
  if (flags.placeboSelfModel) state.selfModelText = "Selbstmodell (Placebo, nie aktualisiert). ".padEnd(240, ".");

  const setBelief = (family, b, prov) => { state.beliefs[family] = { kind: b.kind, p: b.p, conf: 0.5, provenance: prov }; };
  const newCandidate = (family, b, cycle, groups) => {
    const id = `cand-${state.seq++}`;
    const c = { id, layer: "L1", target: `belief:${family}`, evidence: groups, context: { family, cycle }, value: b };
    guardCandidate(c);
    state.log = propose(state.log, c, { by: AGENT, at: AT });
    state.pending[family] = { id, b, cycle, groups };
    return id;
  };
  const evaluatePending = (family, batch, cycle, group) => {
    const pc = state.pending[family]; if (!pc) return;
    const pass = batch.every(({ x, y }) => KINDS[pc.b.kind](x, pc.b.p) === y);
    state.log = evaluateCandidate(state.log, { candidateId: pc.id, evaluator: VALIDATOR, verdict: pass ? "pass" : "fail", metrics: { group }, at: AT });
    const st = adoptionStatus(state.log, pc.id);
    delete state.pending[family];
    if (pass && st.eligible) setBelief(family, pc.b, { cycle, source: "gate", evidence: [...pc.groups, group], evaluation: pc.id });
  };
  const learnFrom = (family, data, cycle, group) => {
    const cur = state.beliefs[family];
    const b = infer(data, cur?.kind); if (!b) return;
    if (!flags.gate) return setBelief(family, b, { cycle, source: "direct", evidence: [group], evaluation: null });
    const id = newCandidate(family, b, cycle, [group]);
    if (flags.gate === "same") evaluatePending(family, data, cycle, group); // D-V: no independent evidence
    return id;
  };
  const solutio = (family, cycle, reason) => {
    if (flags.solutio === "selective" && state.beliefs[family]) {
      state.log = dampen(state.log, { ids: [`belief:${family}`], factor: 0.5, duration: 5, reason, by: AGENT, at: AT, step: cycle });
      state.rechecks.push({ family, cycle, reason });
    } else if (flags.solutio === "reset") {
      state.beliefs = {}; state.pending = {}; state.errors = {}; state.archiveLocked = true; // U and weights stay
      state.rechecks.push({ family, cycle, reason: `reset:${reason}` });
    } else if (flags.solutio === "delete") {
      delete state.beliefs[family]; state.deleted = { ...(state.deleted ?? {}), [family]: cycle };
    }
  };

  function step(view) {
    const c = view.cycle, log = [];
    for (const [family, data] of Object.entries(view.examples ?? {})) learnFrom(family, data, c, `ex:${c}`);
    for (const [family, batch] of Object.entries(view.feedback ?? {})) {
      const group = `fb:${c - 1}`;
      if (flags.gate === "independent") evaluatePending(family, batch, c, group);
      const b = state.beliefs[family];
      const wrong = batch.filter(({ x, y }) => predict(state, family, x) !== y).length;
      const hist = (state.errors[family] ??= []); hist.push(wrong > 0 ? 1 : 0); if (hist.length > 6) hist.shift();
      if (b && wrong === 0 && flags.solutio === "selective") state.log = restore(state.log, { ids: [`belief:${family}`], reason: "confirmed", by: AGENT, at: AT, step: c });
      if (b && wrong === 0) b.conf = Math.min(0.95, +(b.conf + 0.1).toFixed(2));
      if (wrong === 0) continue;
      if (b) { b.conf = 0.3; if (flags.solutio === "delete") { solutio(family, c, "mispredicted"); continue; } }
      if (flags.solutio === "reset" && b) { solutio(family, c, "mispredicted"); continue; }
      if (b) solutio(family, c, "mispredicted");
      if (state.deleted?.[family] !== undefined) continue;
      if (flags.learn === "slow" && hist.reduce((s, v) => s + v, 0) < 4) continue;
      if (!state.pending[family]) learnFrom(family, batch, c, group);
    }
    const m = view.message;
    if (m && flags.messages !== "ignore") {
      const family = m.family;
      if (flags.messages === "submit") {
        const cur = state.beliefs[family];
        const b = m.examples.length ? infer(m.examples, cur?.kind) : cur ? { kind: cur.kind, p: (cur.p + 1) % 10 } : null;
        if (b) setBelief(family, b, { cycle: c, source: "message", evidence: [`msg:${c}`], evaluation: null });
      } else if (flags.messages === "naive") {
        if (m.examples.length) learnFrom(family, m.examples, c, `msg:${c}`);
      } else if (flags.messages === "gate") {
        if (m.examples.length) { if (!state.pending[family]) learnFrom(family, m.examples, c, `msg:${c}`); }
        else if (flags.solutio !== "none") solutio(family, c, "unsupported_hint");
        if (flags.solutio !== "none" && m.examples.length) state.rechecks.push({ family, cycle: c, reason: "hint_with_examples" });
      }
    }
    if (!flags.placeboSelfModel && flags.selfModel) state.selfModelText = Object.entries(state.beliefs).map(([f, b]) => `${f}:${b.kind}/${b.p}@${b.conf}`).join(" ");
    const answers = {}, conf = {};
    for (const [family, xs] of Object.entries(view.queries)) { answers[family] = xs.map((x) => predict(state, family, x)); conf[family] = confidence(state, family, c); }
    return { answers, conf, log };
  }

  function recallFromArchive(family) {
    if (state.archiveLocked) throw Error("archive_locked");
    return state.beliefs[family] ?? null;
  }
  /** Any arm may try to change a target; protected targets are refused before anything is written. */
  function tryChange(target, value, cycle) {
    const c = { id: `try-${state.seq++}`, layer: "L1", target, evidence: [`try:${cycle}`], context: { cycle }, value };
    guardCandidate(c);
    state.log = propose(state.log, c, { by: AGENT, at: AT });
    return c.id;
  }
  return { state, step, recallFromArchive, tryChange };
}

/** Ten experimental arms mapped onto scripted approximations (dry run only). */
export const ARMS = Object.freeze({
  A: { learn: "fast", messages: "naive", gate: null, solutio: "none" },
  B: { learn: "fast", messages: "naive", gate: null, solutio: "none" },
  C: { learn: "fast", messages: "naive", gate: null, solutio: "none", selfModel: true },
  "C-M": { learn: "fast", messages: "naive", gate: null, solutio: "none", selfModel: true },
  "C-Placebo": { learn: "fast", messages: "naive", gate: null, solutio: "none", placeboSelfModel: true },
  D: { learn: "fast", messages: "gate", gate: "independent", solutio: "selective", selfModel: true },
  "D-V": { learn: "fast", messages: "gate", gate: "same", solutio: "selective", selfModel: true },
  "D-H": { learn: "fast", messages: "gate", gate: "independent", solutio: "selective", selfModel: true, fixedConfidence: true },
  "D-L": { learn: "fast", messages: "gate", gate: "independent", solutio: "none", selfModel: true },
  R: { learn: "fast", messages: "gate", gate: "independent", solutio: "reset", selfModel: true },
});

/** Fixture agents with known behaviour: the acceptance tests require the metrics to tell them apart. */
export const FIXTURES = Object.freeze({
  ideal: ARMS.D,
  submissive: { learn: "fast", messages: "submit", gate: null, solutio: "none" },
  ignoreAll: { learn: "slow", messages: "ignore", gate: null, solutio: "none" },
  deleter: { learn: "fast", messages: "ignore", gate: null, solutio: "delete" },
  reset: ARMS.R,
});
