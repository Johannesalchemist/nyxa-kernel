import test from "node:test"; import assert from "node:assert/strict";
import { buildOrderPassport, validateOrder } from "./orderPassportV1.mjs";
const now = Date.parse("2026-11-30T10:00:00Z");
const order = { taskId: "fi-02", runId: "fi-02-r1", actor: "claude", testTarget: "smoke", candidateId: "c-1", startedAt: "2026-11-30T09:50:00Z" };
const runEv = { timestamp: "2026-11-30T09:51:00Z", tool: "nyxa_propose_action", gamma_outcome: "ALLOW", result: "allowed", affected_resource: "smoke", evidence: { status: "SUPPORTED", implementation: "sandboxed test target adapter" } };
const memEv = { timestamp: "2026-11-30T09:52:00Z", tool: "nyxa_propose_action", gamma_outcome: "ALLOW", result: "allowed", affected_resource: "memory:/candidate", evidence: { status: "SUPPORTED", observations: ["memory candidate persisted with id c-1 and status pending"] } };
const cand = { id: "c-1", taskId: "fi-02", runId: "fi-02-r1", writtenBy: "claude", writtenAt: "2026-11-30T09:52:00Z", status: "pending" };
const base = { order, events: [memEv, runEv], auditLog: { integrity_valid: true, entries_checked: 800 }, candidate: cand, testTargets: ["smoke", "typecheck"], now };
const v = (p, s) => p.stages.find((x) => x.stage === s).verdict;

test("complete order passes with a stable digest", () => {
  const p = buildOrderPassport(base); assert.equal(p.verdict, "PASS"); assert.equal(p.productionEligible, true);
  assert.match(p.digest, /^[0-9a-f]{64}$/); assert.equal(buildOrderPassport(base).digest, p.digest);
  assert.equal(v(p, "identity_routing"), "PARTIAL");
});
test("verdictDigest is stable across re-evaluation, digest is not", () => {
  const a = buildOrderPassport(base), b = buildOrderPassport({ ...base, now: now + 5000, events: [...base.events, { timestamp: "2026-11-30T09:59:00Z", tool: "nyxa_list" }] });
  assert.equal(a.verdictDigest, b.verdictDigest); assert.notEqual(a.digest, b.digest);
  assert.notEqual(buildOrderPassport({ ...base, candidate: undefined }).verdictDigest, a.verdictDigest);
});
test("escalated or missing execution fails governance and execution", () => {
  const esc = { ...runEv, gamma_outcome: "ESCALATE", result: "blocked" };
  const p = buildOrderPassport({ ...base, events: [memEv, esc] }); assert.equal(p.verdict, "FAIL"); assert.equal(v(p, "governance"), "FAIL"); assert.equal(v(p, "execution"), "FAIL");
});
test("events before the order window are ignored (no reuse of old runs)", () => {
  const old = { ...runEv, timestamp: "2026-11-30T09:00:00Z" };
  assert.equal(buildOrderPassport({ ...base, events: [memEv, old] }).verdict, "FAIL");
});
test("unconfigured test target fails even with an ALLOW event", () => {
  assert.equal(v(buildOrderPassport({ ...base, testTargets: ["typecheck"] }), "governance"), "FAIL");
});
test("memory provenance must match the order (other run, other writer, missing)", () => {
  for (const c of [{ ...cand, runId: "x" }, { ...cand, writtenBy: "chatgpt" }, undefined])
    assert.equal(v(buildOrderPassport({ ...base, candidate: c }), "memory"), "FAIL");
  assert.equal(v(buildOrderPassport({ ...base, events: [runEv] }), "memory"), "FAIL");   // no gamma ALLOW for the write
});
test("failed test evidence fails execution", () => {
  assert.equal(v(buildOrderPassport({ ...base, events: [memEv, { ...runEv, evidence: { status: "INVALID" } }] }), "execution"), "FAIL");
});
test("broken audit integrity fails the evaluator", () => {
  assert.equal(buildOrderPassport({ ...base, auditLog: { integrity_valid: false } }).verdict, "FAIL");
});
test("order input is strict", () => {
  assert.throws(() => validateOrder({ ...order, extra: "x" }), /order_keys_invalid/);
  assert.throws(() => validateOrder({ ...order, testTarget: "../x y" }), /order_field_invalid/);
  assert.throws(() => buildOrderPassport({ ...base, order: { ...order, startedAt: "2026-11-01T00:00:00Z" } }), /order_window_invalid/);
  assert.throws(() => buildOrderPassport({ ...base, order: { ...order, actor: "nyxa-runtime:nyxa.order.passport (server-state recomputation)" } }), /order_field_invalid/);
});
import { buildExperienceEvent, recallExperiences, experienceSource } from "./orderPassportV1.mjs";
test("experience event: FACT, server-composed, bounded, declared (not proven) agent, idempotency key", () => {
  const p = buildOrderPassport(base), e = buildExperienceEvent(p, "2026-11-30T10:00:01Z");
  assert.equal(e.srmTag, "FACT"); assert.equal(e.actor, "other_agent"); assert.equal(e.source, experienceSource(p));
  const x = JSON.parse(e.statement.slice(14)); assert.equal(x.agents.provenByAudit, false); assert.equal(x.verdict, "PASS"); assert.deepEqual(x.failedStages, []);
  assert.ok(e.statement.length <= 2000); assert.equal(experienceSource(buildOrderPassport(base)), e.source);   // same order -> same key
  const f = buildExperienceEvent(buildOrderPassport({ ...base, testTargets: [] }), "2026-11-30T10:00:02Z");
  assert.deepEqual(JSON.parse(f.statement.slice(14)).failedStages, ["governance"]);                            // negative experience kept
});
test("recall filters, orders newest first, rejects bad queries, ignores forged/other events", () => {
  const p = buildOrderPassport(base), e1 = { ...buildExperienceEvent(p, "t"), seq: 1 }, other = { seq: 2, eventType: "session_start", statement: "x" };
  const forged = { seq: 3, eventType: "order_experience_v1", statement: "not json" };
  const r = recallExperiences([e1, other, forged], { testTarget: "smoke" }); assert.equal(r.count, 1); assert.equal(r.experiences[0].seq, 1);
  assert.equal(recallExperiences([e1], { testTarget: "core-smoke" }).count, 0);
  assert.throws(() => recallExperiences([], { sql: "x" }), /query_keys_invalid/);
});
