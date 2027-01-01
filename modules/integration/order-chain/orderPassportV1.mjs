// Order chain evaluator + Evidence Passport (runtime module, deployed as dist/toolbox/orderPassportV1.js).
// Read-only. Recomputes ONE governed order independently from server-owned state (audit log, candidate store, connector
// config); nothing the proposing agent says about its own run is trusted. Same passport schema family as the CEE passport
// (modules/cognition/counterfactual/cee.mjs: evaluator !== author, digests, explicit limits), specialised for orders.
import { createHash } from "node:crypto";

const canonical = (v) => Array.isArray(v) ? `[${v.map(canonical).join(",")}]`
  : v && typeof v === "object" ? `{${Object.keys(v).sort().map((k) => JSON.stringify(k) + ":" + canonical(v[k])).join(",")}}` : JSON.stringify(v);
export const EVALUATOR = "nyxa-runtime:nyxa.order.passport (server-state recomputation)";
const ID = /^[A-Za-z0-9._:-]{1,200}$/;

export function validateOrder(order) {
  if (!order || typeof order !== "object" || Array.isArray(order)) throw Error("order_invalid");
  const keys = ["taskId", "runId", "actor", "testTarget", "candidateId", "startedAt"];
  if (Object.keys(order).sort().join() !== [...keys].sort().join()) throw Error("order_keys_invalid");
  for (const k of keys) if (typeof order[k] !== "string" || !ID.test(order[k])) throw Error(`order_field_invalid:${k}`);
  if (!Number.isFinite(Date.parse(order.startedAt))) throw Error("order_startedAt_invalid");
  return order;
}

const after = (ev, t) => Date.parse(ev.timestamp ?? "") >= t;
const allowed = (ev) => ev.tool === "nyxa_propose_action" && ev.gamma_outcome === "ALLOW" && ev.result === "allowed";
const stage = (name, verdict, evidence) => ({ stage: name, verdict, evidence });

/** events: audit events (any order); auditLog: {integrity_valid, entries_checked, latest_event_timestamp}; candidate: candidate record or undefined. */
export function buildOrderPassport({ order, events, auditLog, candidate, testTargets, now }) {
  const o = validateOrder(order); const t0 = Date.parse(o.startedAt);
  if (t0 > now + 60_000 || now - t0 > 24 * 3600_000) throw Error("order_window_invalid");   // bounded, recent orders only
  const evs = (Array.isArray(events) ? events : []).filter((e) => e && typeof e === "object" && after(e, t0))
    .sort((a, b) => Date.parse(a.timestamp) - Date.parse(b.timestamp));
  const stages = [];
  stages.push(stage("ingress", evs.some((e) => e.tool === "nyxa_propose_action") ? "PASS" : "FAIL",
    { proposals_in_window: evs.filter((e) => e.tool === "nyxa_propose_action").length }));
  stages.push(stage("identity_routing", "PARTIAL", { note: "actor bound by the MCP bridge and the pre-gamma attestation gate; the audit log records requesting_identity only as transport, so the actor name is not independently provable from the audit" }));
  const run = evs.filter((e) => allowed(e) && e.affected_resource === o.testTarget).at(-1);
  const knownTarget = Array.isArray(testTargets) && testTargets.includes(o.testTarget);
  const lastGov = evs.filter((e) => e.tool === "nyxa_propose_action" && e.affected_resource === o.testTarget && typeof e.gamma_outcome === "string").at(-1);
  const hold = !run && lastGov && ["ESCALATE", "DENY"].includes(lastGov.gamma_outcome);
  stages.push(stage("governance", run && knownTarget ? "PASS" : hold ? "HOLD" : "FAIL", run ? { gamma: "ALLOW", at: run.timestamp, target_configured: knownTarget, gate: run.gate_outcome ?? null }
    : { gamma: lastGov?.gamma_outcome ?? null, domain: lastGov?.gamma_domain ?? null, reason: lastGov?.gamma_reason ?? null, at: lastGov?.timestamp ?? null, target_configured: knownTarget }));
  stages.push(stage("agent", run || candidate ? "PASS" : "FAIL", { actor: o.actor, note: "agent = proposing actor; its own statements are not used as evidence" }));
  const mem = evs.filter((e) => allowed(e) && Array.isArray(e.evidence?.observations) && e.evidence.observations.some((s) => typeof s === "string" && s.includes(o.candidateId))).at(-1);
  const candOk = !!candidate && candidate.id === o.candidateId && candidate.taskId === o.taskId && candidate.runId === o.runId && candidate.writtenBy === o.actor && Date.parse(candidate.writtenAt ?? candidate.createdAt ?? "") >= t0;
  stages.push(stage("memory", candOk && mem ? "PASS" : "FAIL", { candidate_found: !!candidate, provenance_match: candOk, gamma_allow_recorded: !!mem, status: candidate?.status ?? null }));
  const execOk = !!run && run.evidence?.status === "SUPPORTED";
  stages.push(stage("execution", execOk ? "PASS" : hold ? "NOT_EXECUTED" : "FAIL", run ? { evidence_status: run.evidence?.status ?? null, implementation: run.evidence?.implementation ?? null, duration_ms: run.duration_ms ?? null } : { executed: false }));
  const integrity = auditLog?.integrity_valid === true;
  stages.push(stage("evaluator", integrity ? "PASS" : "FAIL", { evaluator: EVALUATOR, audit_integrity_valid: integrity, audit_entries_checked: auditLog?.entries_checked ?? null, events_in_window: evs.length }));
  const required = ["ingress", "governance", "agent", "memory", "execution", "evaluator"];
  const allPass = required.every((n) => stages.find((s) => s.stage === n).verdict === "PASS");
  const govHold = stages.find((s) => s.stage === "governance").verdict === "HOLD";
  const overall = allPass ? "PASS" : govHold && ["ingress", "agent", "memory", "evaluator"].every((n) => stages.find((s) => s.stage === n).verdict === "PASS") ? "GOVERNANCE_HOLD" : "FAIL";
  const body = { schema: "nyxa-evidence-passport-v1", kind: "order", claim: `Order ${o.taskId}/${o.runId}: governed test execution of '${o.testTarget}' with memory record ${o.candidateId}`,
    order: o, stages, evaluator: EVALUATOR, author: o.actor, evaluatedAt: new Date(now).toISOString(),
    limits: ["actor identity not recorded in the audit log (bridge-bound)", "audit window: last 500 events", "test outcome evidence is the runtime's own connector evidence"],
    productionEligible: allPass };
  if (body.evaluator === body.author) throw Error("passport_self_evaluation");
  // verdictDigest: reproducible across re-evaluations of the same order (no evaluation time, no moving window counters)
  const stable = { order: o, verdicts: stages.map((x) => [x.stage, x.verdict]), governanceAt: run?.timestamp ?? lastGov?.timestamp ?? null, governanceOutcome: run ? "ALLOW" : lastGov?.gamma_outcome ?? null, memoryAt: mem?.timestamp ?? null,
    candidateId: candidate?.id ?? null, executionStatus: run?.evidence?.status ?? null };
  return { ...body, verdict: overall, verdictDigest: createHash("sha256").update(canonical(stable)).digest("hex"),
    digest: createHash("sha256").update(canonical(body)).digest("hex") };
}

// ---- Experience integration: Order -> Evidence Passport -> verified experience event -> autobiography -> recall ----
// The event is composed by the SERVER from the recomputed passport only (FACT). Interpretations/hypotheses never enter it;
// they belong in separate memory candidates tagged INFERENCE/HYPOTHESIS. Agent identity is reported as declared, not proven.
export const EXPERIENCE_TYPE = "order_experience_v1";
export const experienceSource = (p) => `nyxa.order.passport:verdictDigest=${p.verdictDigest}`;
/** Only REAL orders become experiences: the memory record must exist with exactly the order's provenance (server-checked). */
export const experienceAdmissible = (p) => p.stages.find((s) => s.stage === "memory")?.verdict === "PASS";
/** Latest earlier experience of the same order with a different verdictDigest (correction chain, append-only). */
export function supersededExperience(log, p) {
  const prev = recallExperiences(log, { taskId: p.order.taskId, limit: 20 }).experiences.filter((e) => e.experience.order?.runId === p.order.runId);
  return prev.find((e) => e.experience.verdictDigest !== p.verdictDigest) ?? null;
}
export function buildExperienceEvent(p, occurredAt, supersedes = null) {
  const st = Object.fromEntries(p.stages.map((s) => [s.stage, s.verdict]));
  const gov = p.stages.find((s) => s.stage === "governance")?.evidence ?? {}, ex = p.stages.find((s) => s.stage === "execution")?.evidence ?? {};
  const exp = { v: 1, order: { taskId: p.order.taskId, runId: p.order.runId, testTarget: p.order.testTarget, startedAt: p.order.startedAt },
    agents: { declared: p.order.actor, provenByAudit: false }, governance: { gamma: gov.gamma ?? null, domain: gov.domain ?? null, reason: gov.reason ?? null, at: gov.at ?? null },
    classification: p.verdict === "GOVERNANCE_HOLD" ? "governance_hold_not_a_technical_error" : p.verdict === "PASS" ? "success" : "failure",
    execution: { status: ex.evidence_status ?? null, implementation: ex.implementation ?? null, durationMs: ex.duration_ms ?? null },
    memory: { candidateId: p.order.candidateId }, verdict: p.verdict, stages: st,
    failedStages: Object.entries(st).filter(([, v]) => v === "FAIL").map(([k]) => k), verdictDigest: p.verdictDigest, evaluator: "nyxa.order.passport", ...(supersedes ? { supersedes: { seq: supersedes.seq, verdictDigest: supersedes.experience.verdictDigest } } : {}) };
  const statement = "EXPERIENCE_V1 " + JSON.stringify(exp);
  if (statement.length > 2000) throw Error("experience_statement_too_long");
  return { occurredAt, actor: "other_agent", eventType: EXPERIENCE_TYPE, srmTag: "FACT", statement, source: experienceSource(p) };
}
export function recallExperiences(log, query) {
  const q = query ?? {}; if (typeof q !== "object" || Array.isArray(q)) throw Error("query_invalid");
  for (const k of Object.keys(q)) if (!["testTarget", "taskId", "limit"].includes(k)) throw Error("query_keys_invalid");
  for (const k of ["testTarget", "taskId"]) if (q[k] !== undefined && (typeof q[k] !== "string" || !ID.test(q[k]))) throw Error(`query_field_invalid:${k}`);
  const limit = Math.min(Math.max(Number.isInteger(q.limit) ? q.limit : 10, 1), 20);
  const out = [];
  for (const e of [...(Array.isArray(log) ? log : [])].reverse()) {
    if (e?.eventType !== EXPERIENCE_TYPE || typeof e.statement !== "string" || !e.statement.startsWith("EXPERIENCE_V1 ")) continue;
    let x; try { x = JSON.parse(e.statement.slice(14)); } catch { continue; }
    if (q.testTarget && x.order?.testTarget !== q.testTarget) continue;
    if (q.taskId && x.order?.taskId !== q.taskId) continue;
    out.push({ seq: e.seq, occurredAt: e.occurredAt, eventHash: e.eventHash, srmTag: e.srmTag, source: e.source, experience: x });
    if (out.length >= limit) break;
  }
  return { kind: "verified_order_experiences", note: "FACT records composed by the server from recomputed evidence passports; not interpretations", count: out.length, experiences: out };
}
