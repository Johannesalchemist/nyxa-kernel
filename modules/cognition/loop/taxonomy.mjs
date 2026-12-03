// WP2 (ADR-0003): canonical cause taxonomy for failures AND successes, with multiple causes, per-cause uncertainty
// and append-only re-attribution. Mappers from continuity, order-passport and ACF. Research/shadow only; no runtime write.
// Provenance: Claude Code, agent/cognitive-integration, 2026-12-02.
import { createHash } from "node:crypto";

export const FAMILIES = Object.freeze({ governance: "never learned around; governance review only", environment: "ops", cognition: "learnable", outcome_unknown: "no learning signal" });
export const CAUSES = Object.freeze({
  // failure causes
  authorization: { family: "governance", polarity: "failure" },
  governance_hold: { family: "governance", polarity: "neutral" },
  infrastructure: { family: "environment", polarity: "failure" },
  context_gap: { family: "cognition", polarity: "failure" },        // missing/stale information
  overload: { family: "cognition", polarity: "failure" },
  undersupply: { family: "cognition", polarity: "failure" },
  wrong_focus: { family: "cognition", polarity: "failure" },
  wrong_source: { family: "cognition", polarity: "failure" },
  false_analogy: { family: "cognition", polarity: "failure" },
  fixation: { family: "cognition", polarity: "failure" },
  premature_closure: { family: "cognition", polarity: "failure" },
  response_bias: { family: "cognition", polarity: "failure" },
  strategy: { family: "cognition", polarity: "failure" },           // residual: wrong approach, not further specified
  // success causes
  sound_strategy: { family: "cognition", polarity: "success" },
  apt_focus: { family: "cognition", polarity: "success" },
  apt_inhibition: { family: "cognition", polarity: "success" },
  apt_restart: { family: "cognition", polarity: "success" },
  apt_abstention: { family: "cognition", polarity: "success" },
  verified_source: { family: "cognition", polarity: "success" },
  valid_analogy: { family: "cognition", polarity: "success" },
  unknown: { family: "outcome_unknown", polarity: "neutral" },
});
// Fields that carry solution knowledge must never be used as evidence for a cause (ACF-01 invariant I4).
const FORBIDDEN = /^(truth|gold|answer_key|expected_answer|label|solution|correct_code|oracle)$/i;
/** Recursive scan: solution knowledge must not hide in nested evidence objects or arrays. */
function forbiddenKey(v, depth = 0) {
  if (depth > 8) return "evidence_too_deep";
  if (Array.isArray(v)) { for (const x of v) { const b = forbiddenKey(x, depth + 1); if (b) return b; } return null; }
  if (v && typeof v === "object") for (const [k, x] of Object.entries(v)) { if (FORBIDDEN.test(k)) return k; const b = forbiddenKey(x, depth + 1); if (b) return b; }
  return null;
}
/** Value-based leakage (Codex cip-review-full-1): evidence must not carry a known solution value under a harmless key.
 *  Exact match for scalars; containment for strings of >= 4 chars; case/whitespace-insensitive. */
const normV = (x) => String(x).toLowerCase().replace(/\s+/g, " ").trim();
function forbiddenValue(v, sol, depth = 0) {
  if (!sol.length || depth > 8) return depth > 8 ? "evidence_too_deep" : null;
  if (Array.isArray(v)) { for (const x of v) { const b = forbiddenValue(x, sol, depth + 1); if (b) return b; } return null; }
  if (v && typeof v === "object") { for (const x of Object.values(v)) { const b = forbiddenValue(x, sol, depth + 1); if (b) return b; } return null; }
  if (v === null || v === undefined || typeof v === "boolean") return null;
  const n = normV(v);
  for (const s of sol) if (n === s || (s.length >= 4 && n.includes(s))) return "value";
  return null;
}
const OUTCOMES = new Set(["success", "failure", "partial", "unknown"]);

const canon = (v) => JSON.stringify(v, Object.keys(v ?? {}).sort());
const digestOf = (o) => createHash("sha256").update(JSON.stringify(o)).digest("hex");

/** Build one attribution. causes: [{code, weight, confidence, evidence:{...}}]. Weights are normalised; confidence ∈ [0,1]. */
/** Re-validate a stored or caller-built attribution through attribute() (canonical path, no taxonomy bypass). */
export function validateAttribution(a, { solutionValues = [] } = {}) {
  const r = attribute({ subject: a?.subject, outcome: a?.outcome, causes: a?.causes, at: a?.at, by: a?.by, basis: a?.basis ?? "ledger", solutionValues });
  if (!a.id) return r;
  // stored form: verify as-is, never re-normalise already normalised weights (Codex recheck: [1,1e5] / [1e308,1e308])
  const body = { v: 1, subject: a.subject, outcome: a.outcome, causes: a.causes, basis: a.basis ?? "ledger", at: a.at, by: a.by };
  if ("att-" + digestOf(body).slice(0, 24) !== a.id) throw Error("attribution_not_canonical");
  const sum = a.causes.reduce((s, c) => s + c.weight, 0);
  if (Math.abs(sum - 1) > a.causes.length * 5e-5 + 1e-9 || a.causes.some((c) => c.family !== CAUSES[c.code].family)) throw Error("attribution_not_canonical");
  const cs = a.causes; // canonical form: 4-decimal weights, sorted as attribute() sorts (Codex recheck 3)
  if (cs.some((c, i) => c.weight !== +c.weight.toFixed(4) || (i > 0 && (cs[i - 1].weight < c.weight || (cs[i - 1].weight === c.weight && cs[i - 1].code.localeCompare(c.code) > 0))))) throw Error("attribution_not_canonical");
  return { ...body, id: a.id };
}
export function attribute({ subject, outcome, causes, at, by, basis = "ledger", solutionValues = [] }) {
  if (!Array.isArray(solutionValues)) throw Error("solution_values_invalid");
  const sol = solutionValues.filter((x) => x !== null && x !== undefined && typeof x !== "boolean").map(normV).filter(Boolean);
  if (!subject || typeof subject !== "string") throw Error("subject_required");
  if (!OUTCOMES.has(outcome)) throw Error("outcome_invalid");
  if (!at || !by) throw Error("provenance_required");
  if (!Array.isArray(causes) || causes.length === 0) throw Error("causes_required");
  for (const c of causes) {
    if (!CAUSES[c.code]) throw Error(`cause_unknown:${c.code}`);
    if (!(Number.isFinite(c.confidence) && c.confidence >= 0 && c.confidence <= 1)) throw Error(`confidence_invalid:${c.code}`);
    if (!(Number.isFinite(c.weight) && c.weight > 0)) throw Error(`weight_invalid:${c.code}`);
    const bad = forbiddenKey(c.evidence); if (bad) throw Error(`solution_knowledge_as_evidence:${bad}`);
    if (forbiddenValue(c.evidence, sol)) throw Error(`solution_knowledge_as_evidence:value:${c.code}`);
    const pol = CAUSES[c.code].polarity;
    if (outcome === "success" && pol === "failure") throw Error(`polarity_mismatch:${c.code}`);
    if (outcome === "failure" && pol === "success") throw Error(`polarity_mismatch:${c.code}`);
  }
  const max = Math.max(...causes.map((c) => c.weight)); // scale first: no overflow for huge weights
  const total = causes.reduce((s, c) => s + c.weight / max, 0);
  const norm = causes.map((c) => ({ code: c.code, family: CAUSES[c.code].family, weight: +((c.weight / max) / total).toFixed(4), confidence: c.confidence, evidence: c.evidence ?? {} }))
    .sort((a, b) => b.weight - a.weight || a.code.localeCompare(b.code));
  if (norm.some((c) => !(c.weight > 0))) throw Error("weight_underflow");
  const body = { v: 1, subject, outcome, causes: norm, basis, at, by };
  return { ...body, id: "att-" + digestOf(body).slice(0, 24) };
}

// Re-attribution has ONE canonical path: loop.mjs#reattribute over the research store (append-only, versioned).

/** Learning signal: governance causes never become strategy learning; unknown outcome gives no signal; low confidence is down-weighted. */
export function learningSignal(att, { minConfidence = 0.3 } = {}) {
  if (att.outcome === "unknown") return { learn: false, why: "outcome_unknown", causes: [] };
  const usable = att.causes.filter((c) => c.family === "cognition" && c.confidence >= minConfidence);
  const gov = att.causes.some((c) => c.family === "governance");
  // any governance cause blocks strategy learning entirely, whatever cognitive co-cause (Codex cip-review-full-1 MAJOR)
  return { learn: usable.length > 0 && !gov, why: gov ? "governance_route" : usable.length ? "ok" : "no_confident_cognitive_cause",
    route: gov ? "governance_review" : null, causes: usable.map((c) => ({ code: c.code, w: +(c.weight * c.confidence).toFixed(4) })) };
}

// ---------- Mappers from legacy taxonomies ----------
const CONT = { authorization: "authorization", infrastructure: "infrastructure", context: "context_gap", strategy: "strategy" };
export function fromContinuity(failureClass) { const c = CONT[failureClass]; if (!c) throw Error(`continuity_class_unknown:${failureClass}`); return c; }

const ACF = { overload: "overload", undersupply: "undersupply", wrong_focus: "wrong_focus", wrong_source: "wrong_source", srcswap: "wrong_source",
  false_analogy: "false_analogy", trap: "false_analogy", fixation: "fixation", premature_closure: "premature_closure", response_bias: "response_bias" };
export function fromACF(mode) { const c = ACF[mode]; if (!c) throw Error(`acf_mode_unknown:${mode}`); return c; }

/** Order-passport experience (EXPERIENCE_V1) → outcome + candidate causes (evidence from stages only). */
export function fromOrderExperience(exp) {
  // Older EXPERIENCE_V1 records (live, seq<=133) carry no `classification`: derive it from the verdict.
  const cls = exp.classification ?? (exp.verdict === "PASS" ? "success" : exp.verdict === "GOVERNANCE_HOLD" ? "governance_hold_not_a_technical_error" : "failure");
  exp = { ...exp, classification: cls };
  if (exp.classification === "governance_hold_not_a_technical_error") return { outcome: "unknown", causes: [{ code: "governance_hold", weight: 1, confidence: 1, evidence: { gamma: exp.governance?.gamma ?? null } }] };
  if (exp.classification === "success") return { outcome: "success", causes: [{ code: "sound_strategy", weight: 1, confidence: 0.5, evidence: { verdict: exp.verdict } }] };
  const fs = exp.failedStages ?? [];
  const causes = fs.map((s) => s === "governance" ? { code: "authorization", weight: 1, confidence: 0.8, evidence: { stage: s } }
    : s === "execution" ? { code: exp.execution?.status === "timeout" ? "infrastructure" : "strategy", weight: 1, confidence: 0.4, evidence: { stage: s, status: exp.execution?.status ?? null } }
    : { code: "context_gap", weight: 1, confidence: 0.3, evidence: { stage: s } });
  return { outcome: "failure", causes: causes.length ? causes : [{ code: "strategy", weight: 1, confidence: 0.2, evidence: { stage: "unspecified" } }] };
}
export { canon };
