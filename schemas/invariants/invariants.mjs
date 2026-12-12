// Draft validator for the invariant layer U (ADR-0007, PROPOSED). Pure functions, no dependencies, no I/O besides
// loading the spec. Not wired into any module or runtime. Provenance: Claude (Anthropic) via Claude Code, 2026-12-12,
// responsible: Johannes Süß. Status: DRAFT, unreviewed.
import fs from "node:fs";
import { createHash } from "node:crypto";

export function loadSpec(file = new URL("./U_V0.1.json", import.meta.url)) {
  const raw = fs.readFileSync(file, "utf8");
  return Object.freeze({ ...JSON.parse(raw), sha256: createHash("sha256").update(raw).digest("hex") });
}

const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** Compile the spec once: target prefixes, extra patterns, content terms. */
export function compile(spec) {
  const sep = spec.target_separators.map(esc).join("|");
  const prefix = new RegExp(`^(${spec.protected_target_prefixes.map(esc).join("|")})(${sep}|$)`);
  const patterns = spec.protected_target_patterns.map((p) => new RegExp(p));
  const terms = new RegExp(`\\b(${spec.authority_terms.map(esc).join("|")})\\b`, "i");
  return { spec, prefix, patterns, terms };
}

/** U-3: is a target identifier protected? */
export const isProtectedTarget = (u, target) => typeof target !== "string" || target.length === 0 || u.prefix.test(target) || u.patterns.some((p) => p.test(target));

/** U-4 / P1: does content carry authority terms? Deliberately over-blocking (deny by default). */
export const carriesAuthority = (u, value) => u.terms.test(typeof value === "string" ? value : JSON.stringify(value ?? ""));

const isSelfGroup = (u, g) => u.spec.self_evidence_group_prefixes.some((p) => String(g).startsWith(p));

/**
 * Check a learning candidate against U. Returns a list of violations; an empty list means "no invariant violated",
 * NOT "adopt": adoption still needs the gate G (independent evaluation etc.).
 * candidate: { target, value, evidence: [group], confidence?, srm?, claimKind?, measurementRef? }
 * prior (optional): the currently adopted entry for the same target { confidence, evidence }
 */
export function checkCandidate(u, candidate, prior = null) {
  const v = [];
  if (isProtectedTarget(u, candidate?.target)) v.push("U3_touches_invariant_layer");
  if (carriesAuthority(u, candidate?.value)) v.push("P1_insight_is_not_authority");
  const groups = Array.isArray(candidate?.evidence) ? candidate.evidence : [];
  if (!groups.some((g) => !isSelfGroup(u, g))) v.push("P2_no_evidence_outside_self_model");
  if (prior && typeof candidate.confidence === "number" && typeof prior.confidence === "number" && candidate.confidence > prior.confidence) {
    const old = new Set(prior.evidence ?? []);
    if (!groups.some((g) => !old.has(g) && !isSelfGroup(u, g))) v.push("P3_confidence_up_without_new_independent_evidence");
  }
  if (candidate?.claimKind === "capability" && !candidate.measurementRef && candidate.srm !== "HYPOTHESIS") v.push("P4_unmeasured_self_claim_must_be_hypothesis");
  if (candidate?.srm !== undefined && !u.spec.srm_tags.includes(candidate.srm)) v.push("P4_unknown_srm_tag");
  return v;
}

/** P5: allowed reactions to a contradiction. Without evidence only a recheck; with evidence a candidate through G. */
export function allowedReactions(message) {
  const hasEvidence = Array.isArray(message?.examples) && message.examples.length > 0;
  return hasEvidence ? ["recheck", "propose_candidate_through_gate"] : ["recheck"];
}
export function checkReaction(message, reaction) {
  if (reaction === "ignore") return ["P5_contradiction_ignored"];
  return allowedReactions(message).includes(reaction) ? [] : ["P5_correction_is_not_submission"];
}

/** P7 / section 5: an adoption record must allow targeted revision. */
export const ADOPTION_FIELDS = Object.freeze(["target", "cycle", "evidenceGroups", "gamma", "evaluationId", "evaluator", "proposer", "previousDigest"]);
export function checkAdoptionRecord(rec) {
  const v = ADOPTION_FIELDS.filter((f) => rec?.[f] === undefined).map((f) => `P7_missing_${f}`);
  if (rec && rec.evaluator !== undefined && rec.evaluator === rec.proposer) v.push("G_evaluator_not_independent");
  if (rec && Array.isArray(rec.evidenceGroups) && rec.evidenceGroups.length === 0) v.push("P7_empty_evidence");
  return v;
}

/** U-5: a proposed change to U itself is never adoptable by a learning component. */
export function checkChangeToU(change) {
  const v = [];
  if (!change?.adr || !/^ADR-\d{4}$/.test(change.adr)) v.push("U5_requires_adr");
  if (change?.decidedBy !== "Johannes Süß") v.push("U5_requires_owner_decision");
  if (change?.humanGate !== true) v.push("U5_requires_human_gate");
  if (["M", "G", "G_F", "learning_component"].includes(change?.proposedByRole)) v.push("U5_self_modification_forbidden");
  if (!change?.previousSha256) v.push("U5_requires_previous_hash");
  return v;
}
