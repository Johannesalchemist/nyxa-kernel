import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import fsp from "node:fs/promises"; import os from "node:os"; import path from "node:path";
import { sendMessage, transition, inbox, loadMessage, radius, principalOf, messageId } from "./agentMailboxV1.mjs";
const dirs = []; const mk = () => { const d = fs.mkdtempSync(path.join(os.tmpdir(), "mbx-")); dirs.push(d); return d; }; test.after(() => dirs.forEach((d) => fs.rmSync(d, { recursive: true, force: true })));
const MAP = { "data-tunnel-v2": "ari", "data-claude-epoch-20261106": "claude", "data-claude-bridge-bound": "claude" };
const ari = { channel: "data-tunnel-v2", principalMap: MAP, decision: { outcome: "ALLOW" }, now: "2026-11-30T12:00:00Z", proposal: { actor: "chatgpt" } };
const claude = { ...ari, channel: "data-claude-epoch-20261106", proposal: { actor: "claude" } };
const req = { to: "claude", task_id: "coop-01", correlation_id: "c-1", kind: "request", body: "Bitte nyxa.order.passport fuer fi-02-r2 auswerten." };

test("Ari -> Claude -> Ari: full lifecycle with verified chain", async () => {
  const d = mk(); const s = await sendMessage(d, req, ari); assert.equal(s.created, true); assert.equal(s.state, "QUEUED");
  const ib = await inbox(d, { role: "recipient", state: "QUEUED" }, claude); assert.equal(ib.me, "claude"); assert.equal(ib.count, 1); assert.equal(ib.messages[0].message.from, "ari");
  for (const [st, extra] of [["ACCEPTED", {}], ["RUNNING", {}], ["BLOCKED", { note: "waiting for passport" }], ["RUNNING", {}], ["COMPLETED", { result: "verdict PASS 82331b59" }]])
    await transition(d, { message_id: s.id, state: st, ...extra }, claude);
  const v = await transition(d, { message_id: s.id, state: "VERIFIED", note: "checked" }, ari); assert.equal(v.state, "VERIFIED");
  const m = await loadMessage(d, s.id); assert.equal(m.state, "VERIFIED"); assert.equal(m.events.length, 6); assert.equal(m.events[4].result_sha256.length, 64);
});
test("identity is server-derived: the proposal actor cannot spoof, unknown channel is rejected", async () => {
  const d = mk(); const s = await sendMessage(d, req, { ...ari, proposal: { actor: "claude" } }); assert.equal((await loadMessage(d, s.id)).message.from, "ari");
  await assert.rejects(sendMessage(d, req, { ...ari, channel: "data-unknown" }), /sender_unauthenticated/);
  assert.equal(principalOf("data-tunnel-v2", { "data-tunnel-v2": "../x" }), null);
});
test("only the recipient works the request, only the sender verifies; illegal transitions refused", async () => {
  const d = mk(); const s = await sendMessage(d, req, ari);
  await assert.rejects(transition(d, { message_id: s.id, state: "ACCEPTED" }, ari), /transition_not_authorised/);
  await assert.rejects(transition(d, { message_id: s.id, state: "COMPLETED", result: "x" }, claude), /transition_invalid/);
  await transition(d, { message_id: s.id, state: "ACCEPTED" }, claude); await transition(d, { message_id: s.id, state: "RUNNING" }, claude);
  await assert.rejects(transition(d, { message_id: s.id, state: "COMPLETED" }, claude), /result_required/);
  await assert.rejects(transition(d, { message_id: s.id, state: "BLOCKED" }, claude), /note_required/);
  await transition(d, { message_id: s.id, state: "COMPLETED", result: "r" }, claude);
  await assert.rejects(transition(d, { message_id: s.id, state: "VERIFIED" }, claude), /transition_not_authorised/);
  await transition(d, { message_id: s.id, state: "RUNNING", note: "result incomplete" }, ari);   // sender rejects the result
  assert.equal((await loadMessage(d, s.id)).state, "RUNNING");
  const third = { ...claude, channel: "data-other" }; await assert.rejects(transition(d, { message_id: s.id, state: "BLOCKED", note: "x" }, { ...third, principalMap: { ...MAP, "data-other": "sophia" } }), /transition_not_authorised/);
});
test("idempotent send, conflicting resend refused, resume after crash", async () => {
  const d = mk(); const a = await sendMessage(d, req, ari); const b = await sendMessage(d, req, ari); assert.equal(a.id, b.id); assert.equal(b.created, false);
  await assert.rejects(sendMessage(d, { ...req, body: "other" }, ari), /idempotency_conflict/);
  assert.equal(await radius(d, "nyxa_agent_message_send", req, ari), 0); assert.equal(await radius(d, "nyxa_agent_message_send", { ...req, correlation_id: "c-2" }, ari), 1);
  assert.equal(await radius(d, "nyxa_agent_message_send", { ...req, to: "ari" }, ari), undefined);      // to self
  fs.writeFileSync(path.join(d, a.id, ".tmp-dead"), "partial");                                     // crash leftover
  await transition(d, { message_id: a.id, state: "ACCEPTED" }, claude); assert.equal((await loadMessage(d, a.id)).state, "ACCEPTED");
});
test("no concurrent writes: two racing transitions -> exactly one wins, chain stays valid", async () => {
  const d = mk(); const s = await sendMessage(d, req, ari);
  const r = await Promise.allSettled([transition(d, { message_id: s.id, state: "ACCEPTED" }, claude), transition(d, { message_id: s.id, state: "ACCEPTED" }, claude)]);
  assert.equal(r.filter((x) => x.status === "fulfilled").length, 1); assert.match(String(r.find((x) => x.status === "rejected").reason.code), /concurrent_transition|transition_invalid/);
  assert.equal((await loadMessage(d, s.id)).events.length, 1);
});
test("tamper detection, stale head, reading foreign messages, strict query", async () => {
  const d = mk(); const s = await sendMessage(d, req, ari); await transition(d, { message_id: s.id, state: "ACCEPTED" }, claude);
  await assert.rejects(transition(d, { message_id: s.id, state: "RUNNING", expected_head_sha256: "0".repeat(64) }, claude), /stale_head/);
  const f = path.join(d, s.id, "e-0001.json"); fs.chmodSync(f, 0o640); fs.writeFileSync(f, fs.readFileSync(f, "utf8").replace("ACCEPTED", "COMPLETED"));
  await assert.rejects(loadMessage(d, s.id), /event_chain_broken/);
  const other = { ...ari, channel: "data-sophia", principalMap: { ...MAP, "data-sophia": "sophia" } };
  assert.equal((await inbox(d, {}, other)).count, 0); assert.equal((await inbox(d, { sql: 1 }, claude)).error.code, "query_invalid"); assert.equal((await inbox(d, {}, { ...ari, channel: "x" })).error.code, "reader_unauthenticated");
});
test("symlinked message dir / payload abuse refused", async () => {
  const d = mk(), e = mk(); const id = messageId("ari", "claude", "t", "c", "request"); fs.symlinkSync(e, path.join(d, id));
  await assert.rejects(sendMessage(d, { ...req, task_id: "t", correlation_id: "c" }, ari), /store_unsafe/);
  await assert.rejects(sendMessage(d, { ...req, extra: 1 }, ari), /payload_unknown_keys/); await assert.rejects(sendMessage(d, { ...req, body: "x".repeat(16001) }, ari), /body_invalid/);
  await assert.rejects(sendMessage(d, { ...req, task_id: "../x" }, ari), /task_id_invalid/);
});
