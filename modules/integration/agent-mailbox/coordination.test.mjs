// Coordination v1 (shared by all NYXA agents): instance assignment, instance ownership after ACCEPTED, dependencies. Positive + negative.
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { sendMessage, transition, loadMessage } from "./agentMailboxV1.mjs";
const dirs = []; const mk = () => { const d = fs.mkdtempSync(path.join(os.tmpdir(), "coord-")); dirs.push(d); return d; }; test.after(() => dirs.forEach((d) => fs.rmSync(d, { recursive: true, force: true })));
const MAP = { "data-tunnel-v2": "ari", "data-claude-epoch-20261106": "claude", "data-claude-worker": "claude", "data-codex-worker": "codex" };
const ctx = (channel) => ({ channel, principalMap: MAP, decision: { outcome: "ALLOW" }, now: "2026-12-08T13:00:00Z", proposal: { actor: channel } });
const ari = ctx("data-tunnel-v2"), cloud = ctx("data-claude-epoch-20261106"), worker = ctx("data-claude-worker");
const tr = async (d, id, state, c, extra = {}) => transition(d, { message_id: id, state, expected_head_sha256: (await loadMessage(d, id)).head_sha256, ...extra }, { ...c, proposal: { ...c.proposal, n: Math.random() } });
const req = (cid, extra = {}) => ({ to: "claude", task_id: "coord-1", correlation_id: cid, kind: "request", body: "b " + cid, ...extra });

test("POS unassigned: first instance to ACCEPT owns it and works it to COMPLETED", async () => {
  const d = mk(); const s = await sendMessage(d, req("u1"), ari);
  await tr(d, s.id, "ACCEPTED", cloud); await tr(d, s.id, "RUNNING", cloud); await tr(d, s.id, "COMPLETED", cloud, { result: "ok" });
  assert.equal((await loadMessage(d, s.id)).state, "COMPLETED");
});
test("NEG ownership: another instance of the SAME principal cannot move a message it did not accept", async () => {
  const d = mk(); const s = await sendMessage(d, req("u2"), ari); await tr(d, s.id, "ACCEPTED", cloud);
  for (const [st, x] of [["RUNNING", {}], ["DECLINED", { note: "x" }]]) await assert.rejects(tr(d, s.id, st, worker, x), /instance_not_owner/);
  await tr(d, s.id, "RUNNING", cloud); await assert.rejects(tr(d, s.id, "COMPLETED", worker, { result: "r" }), /instance_not_owner/);
  await assert.rejects(tr(d, s.id, "BLOCKED", worker, { note: "n" }), /instance_not_owner/);
  assert.equal((await loadMessage(d, s.id)).events.length, 2, "no foreign event written");
});
test("POS/NEG assignment: only the assignee instance may ACCEPT; sender-side rights unchanged", async () => {
  const d = mk(); const s = await sendMessage(d, req("a1", { assignee_instance: "data-claude-worker" }), ari);
  assert.equal((await loadMessage(d, s.id)).message.assignee_instance, "data-claude-worker");
  await assert.rejects(tr(d, s.id, "ACCEPTED", cloud), /instance_not_assignee/);
  await tr(d, s.id, "ACCEPTED", worker); await tr(d, s.id, "RUNNING", worker); await tr(d, s.id, "COMPLETED", worker, { result: "r" });
  await tr(d, s.id, "VERIFIED", ari);  // sender verifies regardless of instance
  assert.equal((await loadMessage(d, s.id)).state, "VERIFIED");
});
test("NEG assignment must name an instance of the recipient; unknown keys still refused", async () => {
  const d = mk();
  await assert.rejects(sendMessage(d, req("a2", { assignee_instance: "data-codex-worker" }), ari), /assignee_instance_invalid/);
  await assert.rejects(sendMessage(d, req("a3", { assignee_instance: "data-nope" }), ari), /assignee_instance_invalid/);
  await assert.rejects(sendMessage(d, req("a4", { lease: 1 }), ari), /payload_unknown_keys/);
});
test("POS/NEG dependencies: RUNNING refused until every dependency is COMPLETED/VERIFIED; missing dependency fails closed", async () => {
  const d = mk(); const dep = await sendMessage(d, req("dep"), ari);
  const s = await sendMessage(d, req("main", { depends_on: [dep.id] }), ari); await tr(d, s.id, "ACCEPTED", cloud);
  await assert.rejects(tr(d, s.id, "RUNNING", cloud), /dependency_open/);
  await tr(d, dep.id, "ACCEPTED", cloud); await tr(d, dep.id, "RUNNING", cloud); await tr(d, dep.id, "COMPLETED", cloud, { result: "done" });
  await tr(d, s.id, "RUNNING", cloud); assert.equal((await loadMessage(d, s.id)).state, "RUNNING");
  await assert.rejects(sendMessage(d, req("ghost", { depends_on: ["m-" + "0".repeat(32)] }), ari), /depends_on_invalid/);   // dangling id refused at send
  await assert.rejects(sendMessage(d, req("bad", { depends_on: ["x"] }), ari), /depends_on_invalid/);
});
test("NEG race: two instances accept the same unassigned message concurrently -> exactly one wins", async () => {
  const d = mk(); const s = await sendMessage(d, req("race"), ari); const h = (await loadMessage(d, s.id)).head_sha256;
  const r = await Promise.allSettled([cloud, worker].map((c) => transition(d, { message_id: s.id, state: "ACCEPTED", expected_head_sha256: h }, c)));
  assert.equal(r.filter((x) => x.status === "fulfilled").length, 1);
  const m = await loadMessage(d, s.id); assert.equal(m.events.length, 1);
});
test("POS legacy: messages without coordination fields keep their exact message shape", async () => {
  const d = mk(); const s = await sendMessage(d, req("legacy"), ari); const m = (await loadMessage(d, s.id)).message;
  assert.equal("assignee_instance" in m, false); assert.equal("depends_on" in m, false);
});

test("NEG probing: a sender cannot depend on a message it is not party to, and the error never reveals a state", async () => {
  const d = mk(); const codex = ctx("data-codex-worker");
  const foreign = await sendMessage(d, { to: "codex", task_id: "x", correlation_id: "f1", kind: "request", body: "claude->codex" }, cloud);
  await assert.rejects(sendMessage(d, req("probe", { depends_on: [foreign.id] }), ari), /depends_on_invalid/);
  const own = await sendMessage(d, req("own"), ari); const s = await sendMessage(d, req("dep-own", { depends_on: [own.id] }), ari);
  await tr(d, s.id, "ACCEPTED", cloud);
  const e = await tr(d, s.id, "RUNNING", cloud).catch((x) => x); assert.equal(e.code, "dependency_open"); assert.equal("state" in (e.detail ?? {}), false);
  void codex;
});

// Codex review m-643c015a (2026-12-08): positive + negative test per finding
test("Codex M1: assignee may decline; a sister instance can neither accept nor decline", async () => {
  const d = mk(); const s = await sendMessage(d, req("m1", { assignee_instance: "data-claude-worker" }), ari);
  await assert.rejects(tr(d, s.id, "DECLINED", cloud, { note: "x" }), /instance_not_assignee/);
  await assert.rejects(tr(d, s.id, "ACCEPTED", cloud), /instance_not_assignee/);
  await tr(d, s.id, "DECLINED", worker, { note: "not mine" }); assert.equal((await loadMessage(d, s.id)).state, "DECLINED");
});
test("Codex M2: recipient must be party of a dependency; foreign and missing references answer identically", async () => {
  const d = mk(); const codex = ctx("data-codex-worker");
  const ariCodex = await sendMessage(d, { to: "codex", task_id: "x", correlation_id: "ac", kind: "request", body: "ari->codex" }, ari);
  const e1 = await sendMessage(d, req("m2a", { depends_on: [ariCodex.id] }), ari).catch((e) => e);
  const e2 = await sendMessage(d, req("m2b", { depends_on: ["m-" + "1".repeat(32)] }), ari).catch((e) => e);
  assert.equal(e1.code, "depends_on_invalid"); assert.equal(e2.code, e1.code); assert.deepEqual(e1.detail, e2.detail);
  const shared = await sendMessage(d, req("m2c"), ari); await sendMessage(d, req("m2d", { depends_on: [shared.id] }), ari);   // positive
  void codex;
});
test("Codex M3: identical retry keeps the original hash; a changed assignment or dependency is a conflict", async () => {
  const d = mk(); const p = req("m3", { assignee_instance: "data-claude-worker" }); const a = await sendMessage(d, p, ari); const b = await sendMessage(d, p, ari);
  assert.equal(b.created, false); assert.equal(b.message_sha256, a.message_sha256);
  await assert.rejects(sendMessage(d, req("m3", { assignee_instance: "data-claude-epoch-20261106" }), ari), /idempotency_conflict/);
  await assert.rejects(sendMessage(d, req("m3"), ari), /idempotency_conflict/);
  const l = await sendMessage(d, req("legacy-r"), ari); assert.equal((await sendMessage(d, req("legacy-r"), ari)).message_sha256, l.message_sha256);
});
