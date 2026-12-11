/**
 * EA-01 EpistemicObject v1 (DRAFT, Sandbox, nicht CONNECTED). Drei voneinander unabhängige Zustandsdimensionen:
 *   epistemic     – was wissen wir?      UNKNOWN | UNIDENTIFIABLE | SUPPORTED | NO_RELATION | CONTRADICTED
 *   qualification – wie gut geprüft?     CANDIDATE | TESTED | REVIEWED | QUALIFIED | REVOKED
 *   authority     – wofür verwendbar?    SANDBOX | SHADOW | PILOT | PRODUCTION
 * Sicherheitsinvariante: epistemischer Zustand und Qualifikation erzeugen nie selbst eine Berechtigung; authority ändert sich nur über grantAuthority()
 * mit Governance-Referenz (PRODUCTION zusätzlich Human Gate), stufenweise, und fällt bei Widerlegung/Widerruf automatisch auf SANDBOX.
 * Evidenz wird in getrennten Dimensionen bewertet (Menge, Unabhängigkeit, Qualität, Diskriminationskraft, Reproduzierbarkeit, Gültigkeitsbereich); Menge ≠ Qualität.
 * Wiederverwendet digest/SRM_TAGS aus strategy-evolution. Persistenz nur als Proposal (γ + Human Gate).
 */
import { digest, SRM_TAGS } from "../strategy-evolution/strategyEvolution.mjs";
export const TYPES = ["causal_hypothesis", "relational_claim", "predictive_regularity", "operation_hypothesis"];
export const EPISTEMIC = ["UNKNOWN", "UNIDENTIFIABLE", "SUPPORTED", "NO_RELATION", "CONTRADICTED"];
export const QUALIFICATION = ["CANDIDATE", "TESTED", "REVIEWED", "QUALIFIED", "REVOKED"];
export const AUTHORITY = ["SANDBOX", "SHADOW", "PILOT", "PRODUCTION"];
export const EVIDENCE_KINDS = ["observation", "prediction", "intervention", "counterexample", "equivalence_test", "identifiability_analysis"];
const FORBIDDEN = /\b(budget|mandate|human_grant|issuer|passport|token|capability_class)\b/i;
function fail(code) { const e = Error("epistemic_invalid:" + code); e.code = code; throw e; }
export function create({ id, claim, type, author, claimHyp, competing, scope = { conditions: [], exclusions: [] }, tag = "HYPOTHESIS" }) {
  if (!id || !claim || !author) fail("id_claim_author_required"); if (!TYPES.includes(type)) fail("type"); if (!SRM_TAGS.includes(tag)) fail("srm_tag");
  if (FORBIDDEN.test(claim)) fail("authority_not_a_claim");
  if (!Array.isArray(competing) || competing.length < 2) fail("competing_hypotheses_min_2"); if (!competing.some((h) => h.null === true)) fail("null_hypothesis_required");
  if (!competing.some((h) => h.id === claimHyp)) fail("claim_hypothesis_not_in_competing");
  return { id, claim, type, author, tag, claimHyp, competing: competing.map((h) => ({ id: h.id, text: h.text, null: !!h.null })), scope, falsificationTest: null, equivalence: null,
    epistemic: "UNKNOWN", qualification: "CANDIDATE", authority: "SANDBOX", review: { status: "pending", reviewer: null, ref: null }, evidence: [], dependsOn: [], history: [{ epistemic: "UNKNOWN", qualification: "CANDIDATE", authority: "SANDBOX" }] };
}
const log = (o, change, note = {}) => ({ ...o, history: [...o.history, { ...change, ...note }] });
export function addEvidence(o, { kind, direction, source, group, quality = 0.5, excludes = [], conditions = {}, ref, effect = null }) {
  if (o.qualification === "REVOKED") fail("revoked"); if (!EVIDENCE_KINDS.includes(kind)) fail("evidence_kind"); if (!["supports", "contradicts", "neutral"].includes(direction)) fail("direction");
  if (!source || !ref) fail("provenance_required"); if (!group) fail("independence_group_required"); if (!(quality >= 0 && quality <= 1)) fail("quality_range");
  const prev = o.evidence.length ? o.evidence[o.evidence.length - 1].hash : null; const row = { kind, direction, source, group, quality, excludes: [...excludes].sort(), conditions, ref, effect, prev };
  const content = digest({ kind, direction, source, group, excludes: row.excludes, conditions, ref, effect });
  if (o.evidence.some((e) => e.content === content)) fail("duplicate_evidence"); row.content = content; row.hash = digest(row);
  return { ...o, evidence: [...o.evidence, row] };
}
export function verifyChain(o) { let prev = null; for (const r of o.evidence) { const { hash, ...rest } = r; if (rest.prev !== prev || digest(rest) !== hash) return false; prev = hash; } return true; }
/** Getrennte Evidenzdimensionen; bewusst KEIN Gesamtscore. */
export function assess(o) {
  const sup = o.evidence.filter((e) => e.direction === "supports"), con = o.evidence.filter((e) => e.direction === "contradicts"); const groups = new Set(sup.map((e) => e.group));
  const others = o.competing.filter((h) => h.id !== o.claimHyp).map((h) => h.id); const excluded = new Set(sup.flatMap((e) => e.excludes));
  const condKey = (e) => digest(e.conditions); const byCond = new Map(); for (const e of sup) { const k = condKey(e); byCond.set(k, (byCond.get(k) ?? new Set()).add(e.group)); }
  return { quantity: sup.length, contradicting: con.length, independentGroups: groups.size, quality: sup.length ? sup.reduce((a, e) => a + e.quality, 0) / sup.length : 0,
    discrimination: others.length ? others.filter((id) => excluded.has(id)).length / others.length : 0, reproducibility: Math.max(0, ...[...byCond.values()].map((s) => s.size)),
    scope: [...new Set(sup.map(condKey))].length };
}
export function setEquivalence(o, { bound, metric }) { if (!(bound > 0) || !metric) fail("equivalence_bound_required"); if (o.evidence.some((e) => e.kind === "equivalence_test")) fail("bound_must_precede_test"); return { ...o, equivalence: { bound, metric } }; }
export function setFalsificationTest(o, t) { if (!t?.prediction || !t?.refutedIf) fail("falsification_test_incomplete"); return { ...o, falsificationTest: t }; }
export function review(o, { reviewer, ref, passed }) {
  if (!reviewer || !ref) fail("review_provenance"); if (reviewer === o.author) fail("no_self_review"); if (o.evidence.some((e) => e.source === reviewer)) fail("reviewer_not_independent_of_evidence");
  return { ...o, review: { status: passed ? "passed" : "failed", reviewer, ref } };
}
function demote(o, reason) { return log({ ...o, authority: "SANDBOX" }, { authority: "SANDBOX" }, { reason, auto: true }); }
/** Epistemischen Zustand setzen. Hebt nie Qualifikation oder Berechtigung; Widerlegung senkt beides. */
export function setEpistemic(o, to) {
  if (!EPISTEMIC.includes(to)) fail("epistemic_state"); if (o.qualification === "REVOKED") fail("revoked"); if (!verifyChain(o)) fail("evidence_chain_broken"); const a = assess(o);
  if (to === "SUPPORTED") {
    if (a.independentGroups < 2) fail("needs_2_independent_groups"); if (a.discrimination < 1) fail("must_exclude_all_competing_hypotheses");
    if (o.type === "causal_hypothesis" && !o.evidence.some((e) => e.direction === "supports" && e.kind === "intervention")) fail("causal_needs_intervention_not_prediction");
    if (!o.falsificationTest) fail("falsification_test_required"); if (a.contradicting > 0) fail("unresolved_contradiction");
  }
  if (to === "CONTRADICTED" && !a.contradicting) fail("no_contradicting_evidence");
  if (to === "UNIDENTIFIABLE" && !o.evidence.some((e) => e.kind === "identifiability_analysis")) fail("identifiability_analysis_required");
  if (to === "NO_RELATION") { if (!o.equivalence) fail("equivalence_bound_required"); if (new Set(o.evidence.filter((e) => e.kind === "equivalence_test" && e.direction === "supports").map((e) => e.group)).size < 2) fail("equivalence_test_2_groups_required"); }
  let n = log({ ...o, epistemic: to }, { epistemic: to });
  if (to === "CONTRADICTED" || to === "UNKNOWN") { if (n.qualification === "QUALIFIED" || n.qualification === "REVIEWED") n = log({ ...n, qualification: "CANDIDATE", review: { status: "pending", reviewer: null, ref: null } }, { qualification: "CANDIDATE" }, { reason: "requalification_required", auto: true }); if (n.authority !== "SANDBOX") n = demote(n, "epistemic_" + to); }
  return n;
}
export function advanceQualification(o, to) {
  const order = ["CANDIDATE", "TESTED", "REVIEWED", "QUALIFIED"]; if (o.qualification === "REVOKED") fail("revoked"); if (order.indexOf(to) !== order.indexOf(o.qualification) + 1) fail(`qualification_step_${o.qualification}_to_${to}`); if (!verifyChain(o)) fail("evidence_chain_broken");
  if (to === "TESTED" && (!o.falsificationTest || !o.evidence.length)) fail("test_needs_falsification_test_and_evidence");
  if (to === "REVIEWED" && o.review.status !== "passed") fail("independent_review_required");
  if (to === "QUALIFIED") { if (!["SUPPORTED", "NO_RELATION"].includes(o.epistemic)) fail("qualified_needs_supported_or_no_relation"); if (assess(o).reproducibility < 2) fail("reproducibility_2_groups_same_conditions_required"); }
  return log({ ...o, qualification: to }, { qualification: to });
}
export function revoke(o, reason) { if (!reason) fail("reason_required"); return demote(log({ ...o, qualification: "REVOKED" }, { qualification: "REVOKED" }, { reason }), "revoked"); }
/** Einzige Stelle, die authority erhöht. */
export function grantAuthority(o, { level, grantRef, humanGate = false }) {
  if (!AUTHORITY.includes(level)) fail("authority_level"); if (o.qualification === "REVOKED") fail("revoked"); if (!grantRef) fail("governance_grant_required");
  const cur = AUTHORITY.indexOf(o.authority), to = AUTHORITY.indexOf(level); if (to <= cur) fail("not_an_increase"); if (to !== cur + 1) fail("no_level_skipping");
  if (level === "SHADOW" && !["TESTED", "REVIEWED", "QUALIFIED"].includes(o.qualification)) fail("shadow_needs_tested");
  if (to >= 2 && o.qualification !== "QUALIFIED") fail("pilot_and_production_need_qualified"); if (to >= 2 && !["SUPPORTED", "NO_RELATION"].includes(o.epistemic)) fail("pilot_and_production_need_supported");
  if (level === "PRODUCTION" && !humanGate) fail("production_needs_human_gate");
  return log({ ...o, authority: level }, { authority: level }, { grantRef, humanGate });
}
export function toProposal(o, { actor, taskId, runId }) {
  return { kind: "observation", content: { id: o.id, claim: o.claim, type: o.type, epistemic: o.epistemic, qualification: o.qualification, authority: o.authority, assessment: assess(o), digest: digest({ c: o.claim, e: o.evidence.map((e) => e.hash), s: [o.epistemic, o.qualification] }) }, actor, taskId, runId, claims: [{ tag: o.tag, statement: o.claim, source: o.id }], requires: ["gamma", "human_gate"] };
}
