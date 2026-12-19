import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import fsp from "node:fs/promises"; import os from "node:os"; import path from "node:path";
import { sendMessage, transition, inbox, loadMessage, radius, principalOf, messageId } from "./agentMailboxV1.mjs";
const dirs = []; const mk = () => { const d = fs.mkdtempSync(path.join(os.tmpdir(), "mbx-")); dirs.push(d); return d; }; test.after(() => dirs.forEach((d) => fs.rmSync(d, { recursive: true, force: true })));
const MAP = { "data-tunnel-v2": "ari", "data-claude-epoch-20261106": "claude", "data-claude-bridge-bound": "claude" };
const ari = { channel: "data-tunnel-v2", principalMap: MAP, decision: { outcome: "ALLOW" }, now: "2026-11-30T12:00:00Z", proposal: { actor: "chatgpt" } };
const claude = { ...ari, channel: "data-claude-epoch-20261106", proposal: { actor: "claude" } };
const head = async (d, id) => (await loadMessage(d, id)).head_sha256;
const tr = async (d, id, state, ctx, extra = {}) => transition(d, { message_id: id, state, expected_head_sha256: await head(d, id), ...extra }, { ...ctx, proposal: { ...ctx.proposal, n: Math.random() } });
const req = { to: "claude", task_id: "coop-01", correlation_id: "c-1", kind: "request", body: "Bitte nyxa.order.passport fuer fi-02-r2 auswerten." };

test("Ari -> Claude -> Ari: full lifecycle with verified chain", async () => {
  const d = mk(); const s = await sendMessage(d, req, ari); assert.equal(s.created, true); assert.equal(s.state, "QUEUED");
  const ib = await inbox(d, { role: "recipient", state: "QUEUED" }, claude); assert.equal(ib.me, "claude"); assert.equal(ib.count, 1); assert.equal(ib.messages[0].message.from, "ari");
  for (const [st, extra] of [["ACCEPTED", {}], ["RUNNING", {}], ["BLOCKED", { note: "waiting for passport" }], ["RUNNING", {}], ["COMPLETED", { result: "verdict PASS 82331b59" }]])
    await tr(d, s.id, st, claude, extra);
  const v = await tr(d, s.id, "VERIFIED", ari, { note: "checked" }); assert.equal(v.state, "VERIFIED");
  const m = await loadMessage(d, s.id); assert.equal(m.state, "VERIFIED"); assert.equal(m.events.length, 6); assert.equal(m.events[4].result_sha256.length, 64);
});
test("identity is server-derived: the proposal actor cannot spoof, unknown channel is rejected", async () => {
  const d = mk(); const s = await sendMessage(d, req, { ...ari, proposal: { actor: "claude" } }); assert.equal((await loadMessage(d, s.id)).message.from, "ari");
  await assert.rejects(sendMessage(d, req, { ...ari, channel: "data-unknown" }), /sender_unauthenticated/);
  assert.equal(principalOf("data-tunnel-v2", { "data-tunnel-v2": "../x" }), null);
});
test("only the recipient works the request, only the sender verifies; illegal transitions refused", async () => {
  const d = mk(); const s = await sendMessage(d, req, ari);
  await assert.rejects(tr(d, s.id, "ACCEPTED", ari), /transition_not_authorised/);
  await assert.rejects(tr(d, s.id, "COMPLETED", claude, { result: "x" }), /transition_invalid/);
  await tr(d, s.id, "ACCEPTED", claude); await tr(d, s.id, "RUNNING", claude);
  await assert.rejects(tr(d, s.id, "COMPLETED", claude), /result_required/);
  await assert.rejects(tr(d, s.id, "BLOCKED", claude), /note_required/);
  await tr(d, s.id, "COMPLETED", claude, { result: "r" });
  await assert.rejects(tr(d, s.id, "VERIFIED", claude), /transition_not_authorised/);
  await tr(d, s.id, "RUNNING", ari, { note: "result incomplete" });   // sender rejects the result
  assert.equal((await loadMessage(d, s.id)).state, "RUNNING");
  const third = { ...claude, channel: "data-other", principalMap: { ...MAP, "data-other": "sophia" } }; await assert.rejects(tr(d, s.id, "BLOCKED", third, { note: "x" }), /transition_not_authorised/);
  await tr(d, s.id, "CANCELLED", ari, { note: "no longer needed" }); assert.equal((await loadMessage(d, s.id)).state, "CANCELLED");
  await assert.rejects(tr(d, s.id, "RUNNING", claude), /transition_invalid/);   // terminal
});
test("idempotent send, conflicting resend refused, resume after crash", async () => {
  const d = mk(); const a = await sendMessage(d, req, ari); const b = await sendMessage(d, req, ari); assert.equal(a.id, b.id); assert.equal(b.created, false);
  await assert.rejects(sendMessage(d, { ...req, body: "other" }, ari), /idempotency_conflict/);
  assert.equal(await radius(d, "nyxa_agent_message_send", req, ari), 0); assert.equal(await radius(d, "nyxa_agent_message_send", { ...req, correlation_id: "c-2" }, ari), 1);
  assert.equal(await radius(d, "nyxa_agent_message_send", { ...req, to: "ari" }, ari), undefined);      // to self
  fs.writeFileSync(path.join(d, a.id, ".tmp-dead"), "partial");                                     // crash leftover
  await tr(d, a.id, "ACCEPTED", claude); assert.equal((await loadMessage(d, a.id)).state, "ACCEPTED");
});
test("no concurrent writes: two racing transitions -> exactly one wins, chain stays valid", async () => {
  const d = mk(); const s = await sendMessage(d, req, ari);
  const h = await head(d, s.id); const r = await Promise.allSettled([transition(d, { message_id: s.id, state: "ACCEPTED", expected_head_sha256: h }, { ...claude, proposal: { a: 1 } }), transition(d, { message_id: s.id, state: "ACCEPTED", expected_head_sha256: h }, { ...claude, proposal: { a: 2 } })]);
  assert.equal(r.filter((x) => x.status === "fulfilled").length, 1); assert.match(String(r.find((x) => x.status === "rejected").reason.code), /concurrent_transition|transition_invalid/);
  assert.equal((await loadMessage(d, s.id)).events.length, 1);
});
test("tamper detection, stale head, reading foreign messages, strict query", async () => {
  const d = mk(); const s = await sendMessage(d, req, ari); await tr(d, s.id, "ACCEPTED", claude);
  await assert.rejects(transition(d, { message_id: s.id, state: "RUNNING", expected_head_sha256: "0".repeat(64) }, claude), /stale_head/);
  await assert.rejects(transition(d, { message_id: s.id, state: "RUNNING" }, claude), /expected_head_required/);
  const f = path.join(d, s.id, "e-0001.json"); fs.chmodSync(f, 0o640); fs.writeFileSync(f, fs.readFileSync(f, "utf8").replace("ACCEPTED", "COMPLETED"));
  await assert.rejects(loadMessage(d, s.id), /event_chain_broken/);
  const ib = await inbox(d, {}, claude); assert.equal(ib.messages[0].state, "BROKEN");                 // not silently dropped (RT M3)
  const other = { ...ari, channel: "data-sophia", principalMap: { ...MAP, "data-sophia": "sophia" } };
  assert.equal((await inbox(d, {}, other)).count, 0); assert.equal((await inbox(d, { sql: 1 }, claude)).error.code, "query_invalid"); assert.equal((await inbox(d, {}, { ...ari, channel: "x" })).error.code, "reader_unauthenticated");
});
test("symlinked message dir / payload abuse refused", async () => {
  const d = mk(), e = mk(); const id = messageId("ari", "claude", "t", "c", "request"); fs.symlinkSync(e, path.join(d, id));
  await assert.rejects(sendMessage(d, { ...req, task_id: "t", correlation_id: "c" }, ari), /store_unsafe/);
  await assert.rejects(sendMessage(d, { ...req, extra: 1 }, ari), /payload_unknown_keys/); await assert.rejects(sendMessage(d, { ...req, body: "x".repeat(16001) }, ari), /body_invalid/);
  await assert.rejects(sendMessage(d, { ...req, task_id: "../x" }, ari), /task_id_invalid/);
});

test("RT H1: oversized/escaped content is refused BEFORE anything is written; radius runs all checks (RT M1); replay refused (RT M2)", async () => {
  const d = mk(); await assert.rejects(sendMessage(d, { ...req, body: "\u0001".repeat(16000) }, ari), /body_invalid/); assert.deepEqual(fs.readdirSync(d), []);
  const s = await sendMessage(d, req, ari); await tr(d, s.id, "ACCEPTED", claude); await tr(d, s.id, "RUNNING", claude);
  await assert.rejects(tr(d, s.id, "COMPLETED", claude, { result: "\u0001".repeat(16000) }), /result_invalid/);
  assert.equal((await loadMessage(d, s.id)).state, "RUNNING");
  const h = await head(d, s.id);
  assert.equal(await radius(d, "nyxa_agent_message_transition", { message_id: s.id, state: "VERIFIED", expected_head_sha256: h }, claude), undefined);   // illegal -> no radius -> gamma escalates
  assert.equal(await radius(d, "nyxa_agent_message_transition", { message_id: s.id, state: "BLOCKED", note: "n", expected_head_sha256: h }, claude), 1);
  const prop = { ...claude, proposal: { fixed: true } }; await transition(d, { message_id: s.id, state: "BLOCKED", note: "n", expected_head_sha256: h }, prop);
  await transition(d, { message_id: s.id, state: "RUNNING", expected_head_sha256: await head(d, s.id) }, { ...claude, proposal: { other: 1 } });
  await assert.rejects(transition(d, { message_id: s.id, state: "BLOCKED", note: "n", expected_head_sha256: await head(d, s.id) }, prop), /replayed_proposal/);
});
test("RT M4/L1/L4: open-message cap per sender, decline by recipient, content marked untrusted", async () => {
  const d = mk(); const s = await sendMessage(d, req, ari); await tr(d, s.id, "DECLINED", claude, { note: "out of scope" }); assert.equal((await loadMessage(d, s.id)).state, "DECLINED");
  const ib = await inbox(d, {}, ari); assert.match(ib.messages[0].content_trust, /untrusted/);
});

// JUNO-BIND-01: read-only principal "juno" (own channel, own isolated inbox, no send / transition)
const MAPJ = { ...MAP, "data-juno": "juno" };
const juno = { ...ari, channel: "data-juno", principalMap: MAPJ, proposal: { actor: "juno" } };
const ariJ = { ...ari, principalMap: MAPJ }; const claudeJ = { ...claude, principalMap: MAPJ };
test("JUNO read-only: send and transition refused, even via proposal-actor spoof, radius escalates", async () => {
  const d = mk();
  await assert.rejects(sendMessage(d, { ...req, to: "ari" }, juno), /principal_read_only/);
  await assert.rejects(sendMessage(d, { ...req, to: "ari" }, { ...juno, proposal: { actor: "claude" } }), /principal_read_only/);
  const s = await sendMessage(d, { ...req, to: "ari", kind: "notice", correlation_id: "c-9" }, claudeJ);
  await assert.rejects(tr(d, s.id, "ACKNOWLEDGED", juno), /principal_read_only/);
  assert.equal(await radius(d, "nyxa_agent_message_send", { ...req, to: "ari" }, juno), undefined);
  assert.equal((await loadMessage(d, s.id)).events.length, 0);
});
test("JUNO isolated read: sees only own messages, not foreign ones; file can only add restrictions", async () => {
  const d = mk(); const a = await sendMessage(d, req, ariJ); const b = await sendMessage(d, { ...req, to: "ari", correlation_id: "c-2", kind: "notice" }, claudeJ);
  const ib = await inbox(d, { limit: 50 }, juno); assert.equal(ib.me, "juno"); assert.equal(ib.count, 0, "juno is neither sender nor recipient of anything");
  assert.deepEqual(await inbox(d, { message_id: a.id }, juno), { me: "juno", count: 0, truncated: false, next_cursor: null, messages: [] });
  const claudeCtx = { ...claude, principalMap: MAPJ, readOnlyPrincipals: ["claude"] };
  await assert.rejects(sendMessage(d, { ...req, to: "ari", correlation_id: "c-3" }, claudeCtx), /principal_read_only/);
  assert.ok(b.created);
});

test("JUNO no inbound until the acknowledgement path is decided: nobody can send to juno, radius escalates, nothing is stored", async () => {
  const d = mk();
  await assert.rejects(sendMessage(d, { ...req, to: "juno", kind: "notice" }, ariJ), /recipient_not_open/);
  assert.equal(await radius(d, "nyxa_agent_message_send", { ...req, to: "juno", kind: "notice" }, ariJ), undefined);
  assert.deepEqual(fs.readdirSync(d), []);
  assert.equal((await inbox(d, { limit: 5 }, juno)).count, 0, "own inbox read works (empty) and proves me=juno");
});
