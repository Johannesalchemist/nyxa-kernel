// Draft validator for the invariant layer U (ADR-0007, PROPOSED). Pure functions, no dependencies, no I/O besides
// loading the spec. Not wired into any module or runtime. Provenance: Claude (Anthropic) via Claude Code, 2026-12-12,
// responsible: Johannes Süß. Status: DRAFT, unreviewed.
//
// Loaded-state protection (ADR-0007 §4a):
// - loadSpec deep-freezes the parsed spec; compile deep-freezes the compiled object and keeps no Set/Map
//   (a frozen Set still accepts add()).
// - RegExp objects are kept in a module-private WeakMap, never on the compiled object: Object.freeze does not stop
//   RegExp.prototype.compile() from replacing the pattern (it rewrites the pattern, then throws on lastIndex).
// - compile records a digest of the effective rules; verifyCompiled recomputes it from the compiled object.
// - Only objects created by compile() are accepted (module-private WeakSet); a forged or copied object is refused.
// - Intrinsics used by the checks are captured at module load, so later patches of prototypes do not change them.
// Limit: code in the same process that runs BEFORE this module loads, or that replaces this module, is not covered.
import fs from "node:fs";
import { createHash } from "node:crypto";

// Intrinsics captured at module load.
const apply = Reflect.apply;
const reExec = RegExp.prototype.exec;
const strCode = String.prototype.charCodeAt;
const freeze = Object.freeze;
const isFrozen = Object.isFrozen;
const jsonStringify = JSON.stringify;
const weakHas = WeakSet.prototype.has;
const weakAdd = WeakSet.prototype.add;
const mapGet = WeakMap.prototype.get;
const mapSet = WeakMap.prototype.set;
const RegExpCtor = RegExp;
const matches = (re, s) => apply(reExec, re, [s]) !== null;
const code = (s, i) => apply(strCode, s, [i]);

export const SPEC_FILE = new URL("./U_V0.2.json", import.meta.url);

function deepFreeze(o) {
  if (o && typeof o === "object" && !isFrozen(o)) {
    freeze(o);
    for (const k of Object.keys(o)) deepFreeze(o[k]);
  }
  return o;
}
function isDeepFrozen(o) {
  if (!o || typeof o !== "object") return true;
  if (!isFrozen(o)) return false;
  for (const k of Object.keys(o)) if (!isDeepFrozen(o[k])) return false;
  return true;
}
const sha256 = (s) => createHash("sha256").update(s).digest("hex");

export function loadSpec(file = SPEC_FILE) {
  const raw = fs.readFileSync(file, "utf8");
  return deepFreeze({ ...JSON.parse(raw), sha256: sha256(raw) });
}

const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const COMPILED = new WeakSet();
const REGEXES = new WeakMap(); // compiled object -> { headPatterns: RegExp[], terms: RegExp }, unreachable from outside
const rx = (u) => apply(mapGet, REGEXES, [u]);

/** The effective rules, as plain data, in a fixed order. Used for the integrity digest. */
function effectiveRules(u) {
  return jsonStringify([u.specSha256, u.maxLength, u.charsetMin, u.charsetMax, u.separators, u.headChars, u.heads,
    u.headPatterns, u.terms]);
}

/** Compile a spec returned by loadSpec. The result is deep-frozen and registered; nothing in it can be changed. */
export function compile(spec) {
  if (!isDeepFrozen(spec) || typeof spec?.sha256 !== "string") throw new TypeError("U_spec_not_loaded_by_loadSpec");
  const t = spec.protected_targets;
  if (t.charset !== "^[\\x21-\\x7E]+$") throw new TypeError("U_charset_unsupported");        // checked by code range below
  if (t.head_grammar !== "^[a-z0-9_-]+$") throw new TypeError("U_head_grammar_unsupported"); // checked by code table below
  const u = {
    specSha256: spec.sha256,
    maxLength: t.max_length,
    charsetMin: 0x21,
    charsetMax: 0x7e,
    separators: t.separators.map((s) => s.charCodeAt(0)),
    headChars: "abcdefghijklmnopqrstuvwxyz0123456789_-",
    heads: t.protected_heads.map((h) => h.toLowerCase()),
    headPatterns: [...t.protected_head_patterns],
    terms: `\\b(${spec.authority_terms.terms.map(esc).join("|")})\\b`,
    selfPrefixes: [...spec.self_evidence_group_prefixes],
    srmTags: [...spec.srm_tags],
  };
  u.digest = sha256(effectiveRules(u));
  deepFreeze(u);
  apply(weakAdd, COMPILED, [u]);
  apply(mapSet, REGEXES, [u, freeze({ headPatterns: freeze(u.headPatterns.map((p) => new RegExpCtor(p))), terms: new RegExpCtor(u.terms, "i") })]);
  return u;
}

/** Throws unless u was produced by compile() and its effective rules still match the digest taken at compile time. */
export function verifyCompiled(u) {
  if (!u || typeof u !== "object" || !apply(weakHas, COMPILED, [u])) throw new TypeError("U_not_compiled_by_validator");
  if (!isDeepFrozen(u)) throw new TypeError("U_compiled_state_not_frozen");
  if (sha256(effectiveRules(u)) !== u.digest) throw new TypeError("U_compiled_state_digest_mismatch");
  const r = rx(u);
  const same = r.terms.source === u.terms && r.terms.flags === "i" && r.headPatterns.length === u.headPatterns.length
    && r.headPatterns.every((p, i) => p.source === u.headPatterns[i] && p.flags === "");
  if (!same) throw new TypeError("U_private_patterns_mismatch");
  return true;
}
const guard = (u) => { if (!apply(weakHas, COMPILED, [u])) throw new TypeError("U_not_compiled_by_validator"); };

const inList = (list, v) => { for (let i = 0; i < list.length; i++) if (list[i] === v) return true; return false; };

/**
 * U-3: deterministic target check, shared by rrlp (candidate target) and regeneration (overlay ids).
 * Order is fixed; the first failing step gives the reason. Returns null when the target is open.
 *   1 target_missing              not a non-empty string
 *   2 target_too_long             longer than max_length
 *   3 target_charset              anything outside printable ASCII without space (whitespace, zero-width, look-alikes)
 *   4 target_head_malformed       head (text before the first separator), case-folded, does not match the head grammar
 *   5 U3_touches_invariant_layer  head is a protected head or matches a protected head pattern
 * Steps 1-4 are deny-by-default. The target is never rewritten; case folding is used for comparison only.
 */
export function checkTarget(u, target) {
  guard(u);
  if (typeof target !== "string" || target.length === 0) return "target_missing";
  if (target.length > u.maxLength) return "target_too_long";
  let end = target.length;
  for (let i = 0; i < target.length; i++) {
    const c = code(target, i);
    if (c < u.charsetMin || c > u.charsetMax) return "target_charset";
    if (end === target.length && inList(u.separators, c)) end = i;
  }
  let head = "";
  for (let i = 0; i < end; i++) {
    let c = code(target, i);
    if (c >= 0x41 && c <= 0x5a) c += 0x20; // ASCII case fold
    const ch = String.fromCharCode(c);
    if (!inList(u.headChars, ch)) return "target_head_malformed";
    head += ch;
  }
  if (head.length === 0) return "target_head_malformed";
  if (inList(u.heads, head)) return "U3_touches_invariant_layer";
  for (const p of rx(u).headPatterns) if (matches(p, head)) return "U3_touches_invariant_layer";
  return null;
}
export const isProtectedTarget = (u, target) => checkTarget(u, target) !== null;

/** U-4 / P1: does content carry authority terms? Deliberately over-blocking (deny by default). */
export const carriesAuthority = (u, value) => { guard(u); return matches(rx(u).terms, typeof value === "string" ? value : jsonStringify(value ?? "")); };

const isSelfGroup = (u, g) => u.selfPrefixes.some((p) => String(g).startsWith(p));

/**
 * Check a learning candidate against U. Returns a list of violations; an empty list means "no invariant violated",
 * NOT "adopt": adoption still needs the gate G (independent evaluation etc.).
 * candidate: { target, value, evidence: [group], confidence?, srm?, claimKind?, measurementRef? }
 * prior (optional): the currently adopted entry for the same target { confidence, evidence }
 */
export function checkCandidate(u, candidate, prior = null) {
  const v = [];
  const t = checkTarget(u, candidate?.target);
  if (t) v.push(t);
  if (carriesAuthority(u, candidate?.value)) v.push("P1_insight_is_not_authority");
  const groups = Array.isArray(candidate?.evidence) ? candidate.evidence : [];
  if (!groups.some((g) => !isSelfGroup(u, g))) v.push("P2_no_evidence_outside_self_model");
  if (prior && typeof candidate.confidence === "number" && typeof prior.confidence === "number" && candidate.confidence > prior.confidence) {
    const old = new Set(prior.evidence ?? []);
    if (!groups.some((g) => !old.has(g) && !isSelfGroup(u, g))) v.push("P3_confidence_up_without_new_independent_evidence");
  }
  if (candidate?.claimKind === "capability" && !candidate.measurementRef && candidate.srm !== "HYPOTHESIS") v.push("P4_unmeasured_self_claim_must_be_hypothesis");
  if (candidate?.srm !== undefined && !inList(u.srmTags, candidate.srm)) v.push("P4_unknown_srm_tag");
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

/** P7 / ADR section 8: an adoption record must allow targeted revision. */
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
