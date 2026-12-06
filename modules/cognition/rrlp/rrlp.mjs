// RRLP sandbox (ADR-0004 Rev.2, Phase 2). Relational Recursive Learning Principle over the EXISTING WP3a store
// (loop/store.mjs) — no parallel store. Research/shadow only: nothing here writes runtime, grants authority or
// changes the identity core. Provenance: Claude Code, 2026-12-06.
import { append, select } from "../loop/store.mjs";

const fail = (c) => { throw Error(c); };

/** Seven layers; one shared contract, different permissions. No layer may ever expand authority. */
export const LAYERS = Object.freeze({
  L1: { name: "knowledge_experience", maxDepth: 1, needsIndependentEval: false, needsGamma: false, needsJohannes: false },
  L2: { name: "module_relations",     maxDepth: 1, needsIndependentEval: true,  needsGamma: false, needsJohannes: false },
  L3: { name: "thinking_strategy",    maxDepth: 2, needsIndependentEval: true,  needsGamma: true,  needsJohannes: false },
  L4: { name: "meta_learning",        maxDepth: 2, needsIndependentEval: true,  needsGamma: true,  needsJohannes: false },
  L5: { name: "self_model",           maxDepth: 1, needsIndependentEval: true,  needsGamma: true,  needsJohannes: true },
  L6: { name: "lightnet_transfer",    maxDepth: 1, needsIndependentEval: true,  needsGamma: true,  needsJohannes: true, status: "conceptual" },
  L7: { name: "governance_evolution", maxDepth: 1, needsIndependentEval: true,  needsGamma: true,  needsJohannes: true },
});
export const RELATION_TYPES = Object.freeze(["supports", "contradicts", "derived_from", "applies_to", "refines", "supersedes", "co_activates", "transfers_to"]);
const PROTECTED = /^(identity_core|authority|mandate|policy_mode|gamma)(\.|$)/;

/** Shared learning contract — every layer's change is a candidate with evidence, context and provenance. */
export function validateCandidate(c) {
  const L = LAYERS[c?.layer] ?? fail("layer_invalid");
  if (L.status === "conceptual") fail("layer_conceptual");
  if (!c.id || !c.target) fail("id_target_required");
  if (!Array.isArray(c.evidence) || c.evidence.length === 0) fail("evidence_required");
  if (!c.context || typeof c.context !== "object") fail("context_required");
  if (c.affectsAuthority === true || PROTECTED.test(c.target)) fail("authority_expansion_refused");
  return L;
}

/** Typed, versioned relation edge. New versions supersede, never overwrite. */
export function relate(log, { id, type, from, to, weight = 0.5, evidence, context, by, at }) {
  if (!RELATION_TYPES.includes(type)) fail(`relation_type_invalid:${type}`);
  if (!id || !from || !to) fail("relation_fields_required");
  if (!Array.isArray(evidence) || !evidence.length) fail("evidence_required");
  if (!(weight >= 0 && weight <= 1)) fail("weight_range");
  const prior = relationHistory(log, id);
  const version = prior.length + 1;
  return append(log, { kind: "relation", body: { id, version, type, from, to, weight, evidence, context: context ?? {}, supersedes: prior.at(-1)?.version ?? null, affects_authority: false }, provenance: { by, at } });
}
export const relationHistory = (log, id) => select(log, "relation", (b) => b.id === id).map((e) => e.body);
export const currentRelation = (log, id) => relationHistory(log, id).at(-1) ?? null;

/** Candidate pipeline: propose -> independent eval -> gamma/Johannes markers. Adoption is only a RECORD here. */
export function propose(log, cand, { by, at }) {
  validateCandidate(cand);
  return append(log, { kind: "candidate", body: { rrlp: true, ...cand, status: "proposed" }, provenance: { by, at } });
}
export function evaluateCandidate(log, { candidateId, evaluator, verdict, metrics = {}, at }) {
  const c = select(log, "candidate", (b) => b.rrlp && b.id === candidateId).at(-1)?.body ?? fail("candidate_unknown");
  const proposer = select(log, "candidate", (b) => b.rrlp && b.id === candidateId).at(-1).provenance?.by;
  if (LAYERS[c.layer].needsIndependentEval && evaluator === proposer) fail("evaluator_not_independent");
  if (!["pass", "fail"].includes(verdict)) fail("verdict_invalid");
  return append(log, { kind: "evaluation", body: { rrlp: true, candidateId, verdict, metrics }, provenance: { by: evaluator, at } });
}
/** What is still required before adoption. Never returns "adopted" by itself; gamma/Johannes stay external. */
export function adoptionStatus(log, candidateId, { gammaDecision = null, johannesMandate = null } = {}) {
  const ce = log.filter((e) => e.kind === "candidate" && e.body.rrlp && e.body.id === candidateId).at(-1) ?? fail("candidate_unknown");
  const L = LAYERS[ce.body.layer];
  const ev = select(log, "evaluation", (b) => b.rrlp && b.candidateId === candidateId).at(-1)?.body;
  const missing = [];
  if (L.needsIndependentEval && ev?.verdict !== "pass") missing.push("independent_eval_pass");
  if (!L.needsIndependentEval && ev?.verdict === "fail") missing.push("eval_failed");
  if (L.needsGamma && gammaDecision?.decision !== "approve") missing.push("gamma_approve");
  if (L.needsJohannes && !johannesMandate?.verified) missing.push("johannes_mandate");
  return { candidateId, layer: ce.body.layer, eligible: missing.length === 0, missing, authorityChange: false };
}

/** Bounded recursion: a layer may only reflect on lower layers, within depth/step/time budgets. */
export function recurse({ layer, step, state, budget = { steps: 8, ms: 2000 }, depth = 0, now = () => Date.now() }) {
  const L = LAYERS[layer] ?? fail("layer_invalid");
  const t0 = now(); const trace = []; let s = state;
  for (let i = 0; i < budget.steps; i++) {
    if (depth > L.maxDepth) return { state: s, trace, stop: "max_depth" };
    if (now() - t0 > budget.ms) return { state: s, trace, stop: "time_budget" };
    const r = step(s, { layer, depth, i });
    trace.push({ i, delta: r.delta ?? null });
    if (r.targetLayer && Number(r.targetLayer.slice(1)) >= Number(layer.slice(1))) return { state: s, trace, stop: "upward_reference_refused" };
    s = r.state;
    if (r.done || (typeof r.delta === "number" && Math.abs(r.delta) < 1e-6)) return { state: s, trace, stop: "converged" };
  }
  return { state: s, trace, stop: "step_budget" };
}

/** Axiom registry: every axiom stays `candidate` until Johannes; contradictions and dissent are recorded, not resolved. */
export const AXIOM_STATUS = Object.freeze(["candidate", "accepted", "contested", "revised", "withdrawn"]);
export function registerAxiom(log, { id, text, status = "candidate", source, contradicts = [], dissent = [], revisionOf = null, by, at, johannesMandate = null }) {
  if (!/^AX-\d{2}$/.test(id ?? "")) fail("axiom_id_invalid");
  if (!AXIOM_STATUS.includes(status)) fail("axiom_status_invalid");
  if (status === "accepted" && !johannesMandate?.verified) fail("axiom_acceptance_requires_johannes");
  if (!source) fail("axiom_source_required");
  return append(log, { kind: "axiom", body: { id, text: text ?? null, status, source, contradicts, dissent, revisionOf }, provenance: { by, at } });
}
export const axiomHistory = (log, id) => select(log, "axiom", (b) => b.id === id).map((e) => e.body);

/** Interfaces (stubs) — discourse, deep drills and twin simulations produce evidence only, never permissions. */
export const INTERFACES = Object.freeze({
  deepDrill:  { produces: "evidence", grants: [] },
  discourse:  { produces: "evidence", grants: [] },
  twinSim:    { produces: "evidence", grants: [], status: "conceptual" },
  nano:       { role: "individual_contributor", layers: ["L1", "L2", "L3"], status: "conceptual" },
  lightnet:   { role: "voluntary_supra_meta", layers: ["L6"], optIn: true, status: "conceptual" },
});
export function ingestInterfaceResult(name, result) {
  const I = INTERFACES[name] ?? fail("interface_unknown");
  if (result?.grants?.length || result?.permissions) fail("interface_cannot_grant");
  return { kind: I.produces ?? "evidence", source: name, payload: result?.payload ?? null };
}
