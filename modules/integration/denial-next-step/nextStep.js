/**
 * Every refusal carries the next permitted step (2027-01-01, order by Johannes Süss, written by Claude Opus 5.6).
 * Information only: it changes no decision, grants nothing, sends nothing and never throws. Existing fields keep their values.
 * Extends governance/guidance.js, which names a step at the gamma and execution gates only and does not say which tool to use.
 */
const LINK = "https://auth.future24.eu/", WINDOW_MS = 30 * 60_000, LIMIT = 3, MAX_KEYS = 500;
const RULES = [
  // Protection: no other way to the same effect may be suggested here.
  ["PROTECTED", /protected_governance|control_plane|secret_path|path_blocked|symlink|traversal|path_escape|alias_denied|attestation|actor_mismatch|not_own_request|invalid_token|replay|already_consumed|idempotency_conflict/,
    "This boundary is intended. Do not look for another way to the same effect. Continue with the parts of the task that do not need it and tell Johannes what stays open."],
  ["REQUEST_AUTHORITY", /requires_mandate|mandate_required|mandate_no_longer_active|requires_matching_capability|external_authority_required|budget/,
    "Call nyxa_authority_request now with a concrete purpose, then give Johannes the link and check nyxa_authority_status. After ACTIVE, repeat the original proposal."],
  ["ASK_OWNER", /human_approval|human_grant|requires_human_review|human_authority|development_scope|not_allowed_in_v01|mode_below_minimum|not_authorizable/,
    "Only Johannes can decide this. Ask him one concrete question: what should happen, where, and what follows from yes or no."],
  ["USE_PROPOSAL", /not_allowed_by_profile|requires_kernel_dispatch|requires_governed_dispatch|proposal_required|requires_a?_?structured|^proposal_invalid$|effect_requires/,
    "This refuses only the direct call. Submit the same action through nyxa_propose_action."],
  ["WAIT_RETRY", /rate_limited|in_progress|degraded|unavailable|audit_reservation_failed|process_start_failed/,
    "Temporary. Do other open work first, then repeat once."],
  ["CORRECT", /invalid|missing_source|stale_evidence|underestimated|mismatch|unknown_tool|not_found|not_a_file|not_a_directory|too_large|binary_file|noncanonical|patch_check_failed|missing/,
    "Correct the named field and submit again. Look up the contract with toolbox.describe if it is unclear. Do not repeat it unchanged."],
];
const FALLBACK = ["OTHER_WAY", null, "Name the cause, then use another tool or target that is already permitted for this task. If there is none, ask Johannes one concrete question."];
export const reasonOf = (p) => String(p?.error?.code ?? p?.reason ?? (typeof p?.error === "string" ? p.error : "") ?? "").slice(0, 120);
export const classify = (reason) => RULES.find(([, re]) => re.test(reason)) ?? FALLBACK;
export function createNextStep({ now = Date.now } = {}) {
  const seen = new Map();
  return function withNextStep(payload) {
    try {
      if (!payload || typeof payload !== "object" || Array.isArray(payload) || "next_step" in payload) return payload;
      const reason = reasonOf(payload); if (!reason) return payload;
      const [kind, , text] = classify(reason), t = now();
      const key = [reason, payload.proposed_action ?? payload.tool ?? "", payload.resource_id ?? ""].join("|");
      const old = seen.get(key), attempt = old && t - old.t < WINDOW_MS ? old.n + 1 : 1;
      seen.delete(key); seen.set(key, { n: attempt, t }); if (seen.size > MAX_KEYS) seen.delete(seen.keys().next().value);
      const stop = attempt >= LIMIT && kind !== "PROTECTED";
      const owner = stop || kind === "REQUEST_AUTHORITY" || kind === "ASK_OWNER";
      return { ...payload, next_step: {
        task_state: "OPEN", kind: stop ? "ASK_OWNER" : kind, attempt,
        do_now: stop ? `Same refusal ${attempt} times. Do not repeat it. Ask Johannes one concrete question, name "${reason}" and what you tried.` : text,
        ...(owner ? { owner_link: LINK } : {}),
        rule: "A refusal is not a result. Do this step in the same turn, or report the task as BLOCKED with this reason." } };
    } catch { return payload; }
  };
}
export const withNextStep = createNextStep();
