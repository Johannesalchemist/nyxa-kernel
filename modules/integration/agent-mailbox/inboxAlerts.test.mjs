import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import fsp from "node:fs/promises"; import os from "node:os"; import path from "node:path"; import crypto from "node:crypto";
import { sendMessage, transition, loadMessage } from "./agentMailboxV1.mjs"; import { alertsOf } from "./inboxAlerts.mjs";
const dirs = []; const mk = () => { const d = fs.mkdtempSync(path.join(os.tmpdir(), "alr-")); dirs.push(d); return d; }; test.after(() => dirs.forEach((d) => fs.rmSync(d, { recursive: true, force: true })));
const MAP = { "data-tunnel-v2": "ari", "data-claude-epoch-20261106": "claude", "data-codex-worker": "codex" };
const ctx = (ch, actor, now = "2026-12-10T12:00:00Z") => ({ channel: ch, principalMap: MAP, decision: { outcome: "ALLOW" }, now, proposal: { actor, n: Math.random() } });
const ari = (now) => ctx("data-tunnel-v2", "chatgpt", now), claude = (now) => ctx("data-claude-epoch-20261106", "claude", now), codex = (now) => ctx("data-codex-worker", "codex", now);
const send = (d, from, to, cid, body = "GEHEIMER-BODY-TEXT") => sendMessage(d, { to, task_id: "t-" + cid, correlation_id: cid, kind: "request", body }, from);
const tr = async (d, id, state, c, extra = {}) => transition(d, { message_id: id, state, expected_head_sha256: (await loadMessage(d, id)).head_sha256, ...extra }, c);
const T0 = Date.parse("2026-12-10T12:00:00Z"), at = (sec) => T0 + sec * 1000;
const snapshot = (d) => { const h = crypto.createHash("sha256"); const walk = (p) => { for (const n of fs.readdirSync(p).sort()) { const f = path.join(p, n), st = fs.lstatSync(f); h.update(n); st.isDirectory() ? walk(f) : h.update(fs.readFileSync(f)); } }; walk(d); return h.digest("hex"); };

test("counters per state, thresholds with injected clock, QUEUED wording", async () => {
  const d = mk(); const a = await send(d, ari(), "claude", "c1"), b = await send(d, ari(), "claude", "c2");
  const r0 = await alertsOf(d, "claude", { now: at(60) }); assert.equal(r0.level, "info"); assert.equal(r0.counters.queued_unacknowledged, 2); assert.equal(r0.items.length, 0);
  const r1 = await alertsOf(d, "claude", { now: at(400) }); assert.equal(r1.level, "attention"); assert.equal(r1.counters.queued_over_warn, 2);
  const r2 = await alertsOf(d, "claude", { now: at(2000) }); assert.equal(r2.level, "critical"); assert.equal(r2.counters.queued_over_critical, 2); assert.ok(r2.items.every((i) => /^m-[0-9a-f]{32}$/.test(i.id)));
  assert.match(r2.note, /kein Beweis fehlender Abholung/); assert.ok(!/nicht abgeholt/i.test(JSON.stringify(r2)));
  await tr(d, a.id, "ACCEPTED", claude("2026-12-10T12:00:10Z")); await tr(d, a.id, "RUNNING", claude("2026-12-10T12:00:20Z"));
  const r3 = await alertsOf(d, "claude", { now: at(20 + 1000) }); assert.equal(r3.counters.working_over_lease, 1); assert.equal(r3.counters.queued_unacknowledged, 1);
  const r4 = await alertsOf(d, "claude", { now: at(20 + 100) }); assert.equal(r4.counters.working_over_lease, 0);
});
test("sender view: COMPLETED awaits verify, BLOCKED awaits me; recipient sees own BLOCKED", async () => {
  const d = mk(); const a = await send(d, ari(), "claude", "c1"), b = await send(d, ari(), "claude", "c2");
  for (const id of [a.id, b.id]) { await tr(d, id, "ACCEPTED", claude("2026-12-10T12:00:10Z")); await tr(d, id, "RUNNING", claude("2026-12-10T12:00:20Z")); }
  await tr(d, a.id, "COMPLETED", claude("2026-12-10T12:00:30Z"), { result: "fertig" }); await tr(d, b.id, "BLOCKED", claude("2026-12-10T12:00:30Z"), { note: "wartet" });
  const s = await alertsOf(d, "ari", { now: at(60) }); assert.equal(s.counters.completed_awaiting_my_verify, 1); assert.equal(s.counters.blocked_awaiting_me, 1); assert.equal(s.level, "critical");
  const rc = await alertsOf(d, "claude", { now: at(60) }); assert.equal(rc.counters.blocked_own, 1);
});
test("no message text, no task_id, no body fields in the output", async () => {
  const d = mk(); await send(d, ari(), "claude", "c1", "GEHEIMER-BODY-TEXT"); const out = JSON.stringify(await alertsOf(d, "claude", { now: at(5000) }));
  assert.ok(!out.includes("GEHEIMER") && !out.includes("t-c1") && !/"body"|"result"|"note":"[^Z]/.test(out.replace(/"note":"Zustand[^"]*"/, "")));
});
test("alerts never write: directory snapshot identical, write-forbidding fs works", async () => {
  const d = mk(); await send(d, ari(), "claude", "c1"); const before = snapshot(d);
  const ro = { ...fsp, writeFile: () => { throw new Error("WRITE"); }, rename: () => { throw new Error("WRITE"); }, mkdir: () => { throw new Error("WRITE"); }, unlink: () => { throw new Error("WRITE"); }, rm: () => { throw new Error("WRITE"); }, appendFile: () => { throw new Error("WRITE"); }, open: fsp.open };
  const r = await alertsOf(d, "claude", { now: at(5000), fs: ro }); assert.equal(r.counters.queued_unacknowledged, 1); assert.equal(snapshot(d), before);
});
test("principal isolation: a stranger sees nothing of other parties' messages", async () => {
  const d = mk(); await send(d, ari(), "claude", "c1"); const r = await alertsOf(d, "codex", { now: at(5000) });
  assert.equal(r.level, "none"); assert.equal(Object.values(r.counters).reduce((x, y) => x + y, 0), 0); assert.equal(r.items.length, 0);
});
test("failure never throws: missing store and broken message are reported, not raised", async () => {
  const missing = await alertsOf(path.join(os.tmpdir(), "does-not-exist-" + Date.now()), "claude"); assert.equal(missing.error.code, "store_missing");
  const d = mk(); const a = await send(d, ari(), "claude", "c1"); fs.writeFileSync(path.join(d, a.id, "message.json"), "{broken");
  const r = await alertsOf(d, "claude", { now: at(100) }); assert.ok(!r.error); assert.equal(r.counters.broken, 1);
});
test("item list is bounded", async () => {
  const d = mk(); for (let i = 0; i < 8; i++) await send(d, ari(), "claude", "c" + i);
  const r = await alertsOf(d, "claude", { now: at(5000), thresholds: { max_items: 3 } }); assert.equal(r.items.length, 3); assert.equal(r.truncated, true); assert.equal(r.counters.queued_over_critical, 8);
});
