// Mailbox semantics v2 (additive): ACKNOWLEDGED (notices), SUPERSEDED (verified successor), kind/from/to/owner filters, cursor pagination,
// capacity + early warning (limit NOT raised), derived lifecycle. Adversarial: wrong party, wrong kind, forged successor, replay, drift.
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { sendMessage, transition as transition0, inbox, loadMessage, capacityOf } from "./agentMailboxV1.mjs";
const transition = (d, p, c, o = {}) => transition0(d, p, c, { v2Enabled: true, ...o });   // v2 states are gated in production (marker); this suite tests their semantics
const map = { "data-tunnel-v2": "ari", "data-claude-epoch-20261106": "claude", "data-codex": "codex" };
const base = { principalMap: map, decision: { outcome: "ALLOW" }, now: "2026-12-09T12:00:00Z" };
const as = (ch, who) => () => ({ ...base, channel: ch, proposal: { actor: who, n: Math.random() } });
const ari = as("data-tunnel-v2", "chatgpt"), cl = as("data-claude-epoch-20261106", "claude"), cx = as("data-codex", "codex");
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), "mbs-"));
let seq = 0; const send = (d, ctx, o = {}) => sendMessage(d, { to: "ari", task_id: "t", correlation_id: `c${++seq}`, kind: "notice", body: "b", ...o }, ctx);
const head = async (d, id) => (await loadMessage(d, id)).head_sha256;
const tr = async (d, id, ctx, state, extra = {}) => transition(d, { message_id: id, state, expected_head_sha256: await head(d, id), ...extra }, ctx);

test("ACKNOWLEDGED: recipient closes a notice; terminal; sender cannot; requests cannot (full cycle kept)", async () => {
  const d = tmp(); const n = await send(d, cl()); const r = await send(d, cl(), { kind: "request" });
  await assert.rejects(tr(d, n.id, cl(), "ACKNOWLEDGED"), /transition_not_authorised/);          // sender may not acknowledge its own notice
  await assert.rejects(tr(d, r.id, ari(), "ACKNOWLEDGED"), /acknowledge_notice_only/);            // work orders are not closed by an acknowledgement
  const ok = await tr(d, n.id, ari(), "ACKNOWLEDGED", { note: "gelesen" }); assert.equal(ok.state, "ACKNOWLEDGED");
  await assert.rejects(tr(d, n.id, ari(), "ACCEPTED"), /transition_invalid/);                      // terminal
  await assert.rejects(tr(d, n.id, cl(), "VERIFIED"), /transition_invalid/);
  const m = await loadMessage(d, n.id); assert.equal(m.events.length, 1); assert.equal(m.message.body, "b");   // history intact
});
test("SUPERSEDED: only the sender, only with a verified successor; nothing deleted", async () => {
  const d = tmp(); const a = await send(d, cl(), { correlation_id: "old" }); const b = await send(d, cl(), { correlation_id: "new" });
  await assert.rejects(tr(d, a.id, ari(), "SUPERSEDED", { superseded_by: b.id, note: "x" }), /transition_not_authorised/);   // recipient cannot
  await assert.rejects(tr(d, a.id, cl(), "SUPERSEDED", { note: "x" }), /successor_required/);
  await assert.rejects(tr(d, a.id, cl(), "SUPERSEDED", { superseded_by: a.id, note: "x" }), /successor_required/);            // itself
  await assert.rejects(tr(d, a.id, cl(), "SUPERSEDED", { superseded_by: "m-" + "0".repeat(32), note: "x" }), /successor_invalid/);   // dangling
  await assert.rejects(tr(d, a.id, cl(), "SUPERSEDED", { superseded_by: b.id }), /note_required/);
  await assert.rejects(tr(d, a.id, cl(), "ACCEPTED", { superseded_by: b.id }), /transition_not_authorised|superseded_by_unexpected/);
  const ok = await tr(d, a.id, cl(), "SUPERSEDED", { superseded_by: b.id, note: "ersetzt durch neueren Status" }); assert.equal(ok.state, "SUPERSEDED");
  const m = await loadMessage(d, a.id); assert.equal(m.events.at(-1).superseded_by, b.id); assert.equal(m.message.body, "b");
  const q = await inbox(d, { message_id: a.id }, cl()); assert.equal(q.messages[0].lifecycle.superseded_by, b.id);
});
test("SUPERSEDED adversarial: successor must be same sender/recipient/task/kind and alive; foreign or cancelled successors refused", async () => {
  const d = tmp(); const a = await send(d, cl());
  const otherTask = await send(d, cl(), { task_id: "other" }), otherTo = await send(d, cl(), { to: "codex" }), otherKind = await send(d, cl(), { kind: "request" });
  const foreign = await send(d, ari(), { to: "claude" });                                           // someone else's message
  for (const s of [otherTask, otherTo, otherKind, foreign]) await assert.rejects(tr(d, a.id, cl(), "SUPERSEDED", { superseded_by: s.id, note: "x" }), /successor_invalid/);
  const dead = await send(d, cl(), { correlation_id: "dead" }); await tr(d, dead.id, cl(), "CANCELLED", { note: "n" });
  await assert.rejects(tr(d, a.id, cl(), "SUPERSEDED", { superseded_by: dead.id, note: "x" }), /successor_invalid/);
  const live = await send(d, cl(), { correlation_id: "live" }); await tr(d, a.id, cl(), "SUPERSEDED", { superseded_by: live.id, note: "x" });
  await assert.rejects(tr(d, live.id, cl(), "SUPERSEDED", { superseded_by: a.id, note: "x" }), /successor_invalid/);   // no cycles: a is SUPERSEDED, not alive
});
test("forged chain: an ACKNOWLEDGED event on a REQUEST written outside the API breaks the chain (fail closed)", async () => {
  const d = tmp(); const r = await send(d, cl(), { kind: "request" }); const m = await loadMessage(d, r.id);
  const ev = { seq: 1, state: "ACKNOWLEDGED", by: "ari", role: "recipient", at: "x", note: null, result: null, result_sha256: null, prev_sha256: m.head_sha256, channel: "data-tunnel-v2", governance: {} };
  const { createHash } = await import("node:crypto"); const canon = (v) => Array.isArray(v) ? `[${v.map(canon).join(",")}]` : v && typeof v === "object" ? `{${Object.keys(v).sort().map((k) => JSON.stringify(k) + ":" + canon(v[k])).join(",")}}` : JSON.stringify(v ?? null);
  fs.writeFileSync(path.join(d, r.id, "e-0001.json"), JSON.stringify({ ...ev, event_sha256: createHash("sha256").update(canon(ev)).digest("hex") }) + "\n");
  await assert.rejects(loadMessage(d, r.id), /event_chain_broken/);
});
test("capacity: levels warn/critical/full, by_state shows what occupies slots, limit stays 100, closing frees slots, no deletion", async () => {
  const d = tmp(); for (let i = 0; i < 79; i++) await send(d, cl());
  let c = await capacityOf(d, "claude"); assert.equal(c.level, "ok"); assert.equal(c.max, 100);
  const s80 = await send(d, cl()); assert.equal(s80.capacity.level, "warn"); assert.ok(s80.capacity.hint);
  for (let i = 0; i < 14; i++) await send(d, cl()); c = await capacityOf(d, "claude"); assert.equal(c.open, 94); assert.equal(c.level, "warn");
  await send(d, cl()); c = await capacityOf(d, "claude"); assert.equal(c.level, "critical");
  for (let i = 0; i < 5; i++) await send(d, cl()); c = await capacityOf(d, "claude"); assert.equal(c.level, "full");
  await assert.rejects(send(d, cl()), (e) => e.code === "too_many_open_messages" && e.detail.open === 100 && e.detail.by_state.QUEUED === 100);
  const first = (await inbox(d, { role: "sender", limit: 1 }, cl())).messages[0]; await tr(d, first.message.id, ari(), "ACKNOWLEDGED");
  c = await capacityOf(d, "claude"); assert.equal(c.open, 99); assert.equal(fs.readdirSync(d).filter((x) => x.startsWith("m-")).length, 100);   // freed, nothing deleted
  await send(d, cl());                                                                                      // sending works again
});
test("inbox: kind/from/to/owner filters and cursor pagination are complete (no gaps, no duplicates)", async () => {
  const d = tmp(); const ids = []; for (let i = 0; i < 23; i++) ids.push((await send(d, i % 2 ? cl() : ari(), { to: i % 2 ? "ari" : "claude", kind: i % 3 ? "notice" : "request" })).id);
  const seen = []; let after; for (let g = 0; g < 10; g++) { const r = await inbox(d, { limit: 5, ...(after ? { after } : {}) }, cl()); seen.push(...r.messages.map((m) => m.message.id)); if (!r.truncated) { assert.equal(r.next_cursor, null); break; } after = r.next_cursor; }
  assert.deepEqual(seen, [...ids].sort()); assert.equal(new Set(seen).size, 23);
  const reqs = await inbox(d, { kind: "request", limit: 50 }, cl()); assert.ok(reqs.messages.length > 0 && reqs.messages.every((m) => m.message.kind === "request"));
  const fromAri = await inbox(d, { from: "ari", limit: 50 }, cl()); assert.ok(fromAri.messages.every((m) => m.message.from === "ari"));
  const toAri = await inbox(d, { to: "ari", kind: "notice", limit: 50 }, cl()); assert.ok(toAri.messages.every((m) => m.message.to === "ari" && m.message.kind === "notice"));
  const r0 = ids.find((i) => reqs.messages.some((m) => m.message.id === i)); await tr(d, r0, cl(), "ACCEPTED").catch(() => {});
  const owned = await inbox(d, { owner: "data-claude-epoch-20261106", limit: 50 }, cl()); assert.ok(owned.messages.every((m) => m.events.some((e) => e.state === "ACCEPTED" && e.channel === "data-claude-epoch-20261106")));
  const withCap = await inbox(d, { capacity: true, limit: 1 }, cl()); assert.equal(withCap.capacity.principal, "claude");
});
test("inbox: invalid filters fail closed (no silent ignore): bad kind/state/role/after/ids", async () => {
  const d = tmp(); await send(d, cl());
  for (const q of [{ kind: "info" }, { state: "DONE" }, { role: "admin" }, { after: "x" }, { from: "../x" }, { owner: 5 }, { nope: 1 }]) assert.equal((await inbox(d, q, cl())).error?.code, "query_invalid", JSON.stringify(q));
});
test("lifecycle: reception, work and sender receipt are assessed separately; VERIFIED is a receipt, not technical acceptance", async () => {
  const d = tmp(); const r = await send(d, cl(), { kind: "request" });
  let l = (await inbox(d, { message_id: r.id }, cl())).messages[0].lifecycle; assert.deepEqual([l.received, l.work_completed, l.result_receipted_by_sender], [false, false, false]);
  await tr(d, r.id, ari(), "ACCEPTED"); l = (await inbox(d, { message_id: r.id }, cl())).messages[0].lifecycle; assert.deepEqual([l.received, l.work_completed], [true, false]);
  await tr(d, r.id, ari(), "RUNNING"); await tr(d, r.id, ari(), "COMPLETED", { result: "ok" });
  l = (await inbox(d, { message_id: r.id }, cl())).messages[0].lifecycle; assert.deepEqual([l.received, l.work_completed, l.result_receipted_by_sender], [true, true, false]);
  await tr(d, r.id, cl(), "VERIFIED"); l = (await inbox(d, { message_id: r.id }, cl())).messages[0].lifecycle; assert.equal(l.result_receipted_by_sender, true); assert.match(l.scope, /not technical acceptance/);
});
test("replay: the identical transition proposal cannot be applied twice", async () => {
  const d = tmp(); const n = await send(d, cl()); const ctx = ari();
  await transition(d, { message_id: n.id, state: "ACKNOWLEDGED", expected_head_sha256: await head(d, n.id) }, ctx);
  await assert.rejects(transition(d, { message_id: n.id, state: "ACKNOWLEDGED", expected_head_sha256: await head(d, n.id) }, ctx), /transition_invalid|replayed_proposal/);
});
