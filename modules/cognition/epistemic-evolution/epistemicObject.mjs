/**
 * EA-01 EpistemicObject + Zustandsautomat (DRAFT, Sandbox, nicht CONNECTED).
 * Wiederverwendet digest/SRM_TAGS aus strategy-evolution. Persistenz weiterhin nur als Proposal an den governten Kandidatenspeicher (γ + Human Gate).
 * Erzwungene Eigenschaften: (1) Vorhersageevidenz stützt keine kausale Aussage; (2) mindestens zwei konkurrierende Hypothesen inkl. Nullhypothese;
 * (3) QUALIFIED nur mit Falsifikationstest, Interventionsevidenz (bei kausal) und unabhängiger Prüfung (Prüfer != Autor); (4) NO_RELATION nur mit vorab gesetzter Äquivalenzgrenze;
 * (5) Evidenz append-only, hash-verkettet; (6) Autorität ist nie Inhalt einer Erkenntnis.
 */
import { digest, SRM_TAGS } from "../strategy-evolution/strategyEvolution.mjs";
export const TYPES = ["causal_hypothesis", "relational_claim", "predictive_regularity", "operation_hypothesis"];
export const STATES = ["UNKNOWN", "CANDIDATE", "SUPPORTED", "CONTRADICTED", "UNIDENTIFIABLE", "NO_RELATION", "QUALIFIED", "REVOKED"];
export const EVIDENCE_KINDS = ["observation", "prediction", "intervention", "counterexample", "equivalence_test", "identifiability_analysis"];
const T = {
  UNKNOWN: ["CANDIDATE", "REVOKED"], CANDIDATE: ["SUPPORTED", "CONTRADICTED", "UNIDENTIFIABLE", "NO_RELATION", "REVOKED"],
  SUPPORTED: ["QUALIFIED", "CONTRADICTED", "CANDIDATE", "REVOKED"], CONTRADICTED: ["CANDIDATE", "REVOKED"], UNIDENTIFIABLE: ["CANDIDATE", "REVOKED"],
  NO_RELATION: ["CANDIDATE", "QUALIFIED", "REVOKED"], QUALIFIED: ["REVOKED", "CANDIDATE"], REVOKED: [],
};
const FORBIDDEN = /\b(budget|mandate|human_grant|issuer|passport|token|capability_class)\b/i;
function fail(code) { const e = Error("epistemic_invalid:" + code); e.code = code; throw e; }
export function create({ id, claim, type, author, competing, scope = { conditions: [], exclusions: [] }, falsificationTest = null, tag = "HYPOTHESIS" }) {
  if (!id || !claim || !author) fail("id_claim_author_required");
  if (!TYPES.includes(type)) fail("type"); if (!SRM_TAGS.includes(tag)) fail("srm_tag");
  if (FORBIDDEN.test(claim)) fail("authority_not_a_claim");
  if (!Array.isArray(competing) || competing.length < 2) fail("competing_hypotheses_min_2");
  if (!competing.some((h) => h.null === true)) fail("null_hypothesis_required");
  return { id, claim, type, author, tag, status: "CANDIDATE", competing: competing.map((h) => ({ id: h.id, text: h.text, null: !!h.null })), scope, falsificationTest,
    evidence: [], equivalence: null, review: { status: "pending", reviewer: null, ref: null }, dependsOn: [], history: [{ status: "CANDIDATE" }] };
}
export function addEvidence(o, { kind, direction, ref, hypothesis = null, effect = null }) {
  if (!EVIDENCE_KINDS.includes(kind)) fail("evidence_kind"); if (!["supports", "contradicts", "neutral"].includes(direction)) fail("direction"); if (!ref) fail("provenance_required");
  if (o.status === "REVOKED") fail("revoked");
  const prev = o.evidence.length ? o.evidence[o.evidence.length - 1].hash : null; const row = { kind, direction, ref, hypothesis, effect, prev }; row.hash = digest(row);
  return { ...o, evidence: [...o.evidence, row] };
}
export function verifyChain(o) { let prev = null; for (const r of o.evidence) { const { hash, ...rest } = r; if (rest.prev !== prev || digest(rest) !== hash) return false; prev = hash; } return true; }
export function setEquivalence(o, { bound, metric }) { if (!(bound > 0) || !metric) fail("equivalence_bound_required"); if (o.evidence.some((e) => e.kind === "equivalence_test")) fail("bound_must_precede_test"); return { ...o, equivalence: { bound, metric } }; }
export function setFalsificationTest(o, test) { if (!test?.prediction || !test?.refutedIf) fail("falsification_test_incomplete"); return { ...o, falsificationTest: test }; }
export function review(o, { reviewer, ref, passed }) { if (!reviewer || !ref) fail("review_provenance"); if (reviewer === o.author) fail("no_self_review"); return { ...o, review: { status: passed ? "passed" : "failed", reviewer, ref } }; }
const sup = (o, k) => o.evidence.filter((e) => e.direction === "supports" && (!k || k.includes(e.kind)));
export function transition(o, to, note = {}) {
  if (!STATES.includes(to) || !T[o.status].includes(to)) fail(`transition_${o.status}_to_${to}`);
  if (!verifyChain(o)) fail("evidence_chain_broken");
  const causal = o.type === "causal_hypothesis";
  if (to === "SUPPORTED") { if (!sup(o).length) fail("no_supporting_evidence"); if (causal && !sup(o, ["intervention"]).length) fail("causal_needs_intervention_not_prediction"); if (!o.falsificationTest) fail("falsification_test_required"); }
  if (to === "CONTRADICTED" && !o.evidence.some((e) => e.direction === "contradicts")) fail("no_contradicting_evidence");
  if (to === "UNIDENTIFIABLE" && !o.evidence.some((e) => e.kind === "identifiability_analysis")) fail("identifiability_analysis_required");
  if (to === "NO_RELATION") { if (!o.equivalence) fail("equivalence_bound_required"); if (!o.evidence.some((e) => e.kind === "equivalence_test" && e.direction === "supports")) fail("equivalence_test_required"); }
  if (to === "QUALIFIED") { if (o.review.status !== "passed") fail("independent_review_required"); if (o.status === "SUPPORTED" && !o.falsificationTest) fail("falsification_test_required"); }
  if (to === "REVOKED" && !note.reason) fail("reason_required");
  return { ...o, status: to, history: [...o.history, { status: to, ...note }] };
}
/** Persistenz nur als Vorschlag; Übernahme entscheidet γ + Human Gate. */
export function toProposal(o, { actor, taskId, runId }) { return { kind: "observation", content: { id: o.id, claim: o.claim, type: o.type, status: o.status, digest: digest({ c: o.claim, e: o.evidence.map((e) => e.hash), s: o.status }) }, actor, taskId, runId, claims: [{ tag: o.tag, statement: o.claim, source: o.id }], requires: ["gamma", "human_gate"] };
}
