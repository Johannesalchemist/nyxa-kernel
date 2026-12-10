// INV-HANDOFF-01: Ausfall, Reconnect, Duplikat, Readback, Neustart - gegen die ECHTE Mailbox (sendMessage/loadMessage), kein Mock der Semantik.
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { sendMessage, loadMessage, messageId } from "./agentMailboxV1.mjs";
import { enqueue, attempt, drain, pendingReport, STATUS } from "./handoffOutbox.mjs";
const MAP = { "data-claude-epoch-20261106": "claude", "data-tunnel-v2": "ari" };
const ctx = () => ({ channel: "data-claude-epoch-20261106", principalMap: MAP, decision: { outcome: "ALLOW" }, now: "2026-12-10T22:00:00Z", proposal: { n: Math.random() } });
const mk = () => ({ box: fs.mkdtempSync(path.join(os.tmpdir(), "ho-box-")), out: fs.mkdtempSync(path.join(os.tmpdir(), "ho-out-")) });
const P = { to: "ari", task_id: "MF-01", correlation_id: "ho-1", kind: "notice", body: "Arbeit fertig" };
const io = (box, { failSends = 0, lossy = false } = {}) => { let n = 0, sends = 0;
  return { get sends() { return sends; },
    send: async (p) => { sends++; if (n++ < failSends) throw Object.assign(new Error("ECONNRESET"), { code: "ECONNRESET" }); return sendMessage(box, p, ctx()); },
    readback: async (id) => { if (lossy) return null; try { return (await loadMessage(box, id)).message; } catch { return null; } } }; };
test("POS: stable id == server id; delivered only after readback; message exists exactly once", async () => {
  const { box, out } = mk(); const e = await enqueue(out, "claude", P); assert.equal(e.id, messageId("claude", "ari", "MF-01", "ho-1", "notice")); assert.equal(e.status, STATUS.PENDING);
  const r = await attempt(out, e.id, io(box)); assert.equal(r.status, STATUS.DELIVERED); assert.match(r.delivered_sha256, /^[0-9a-f]{64}$/);
  assert.equal(fs.readdirSync(box).filter((x) => x.startsWith("m-")).length, 1);
});
test("failure/reconnect: transport error keeps PENDING durably; retry after 'restart' delivers once, no duplicate", async () => {
  const { box, out } = mk(); const e = await enqueue(out, "claude", P); const flaky = io(box, { failSends: 2 });
  assert.equal((await attempt(out, e.id, flaky)).status, STATUS.PENDING); assert.equal((await attempt(out, e.id, flaky)).last_error, "ECONNRESET");
  assert.equal(JSON.parse(fs.readFileSync(path.join(out, e.id + ".json"), "utf8")).attempts, 2, "state survives on disk");
  const s = await drain(out, flaky); assert.deepEqual([s.pending, s.delivered], [0, 1]); assert.equal(fs.readdirSync(box).filter((x) => x.startsWith("m-")).length, 1);
});
test("duplicate: re-enqueue and re-drain never resend a DELIVERED entry; same coordinates + other content is refused", async () => {
  const { box, out } = mk(); const t = io(box); const e = await enqueue(out, "claude", P); await attempt(out, e.id, t); const before = t.sends;
  assert.equal((await enqueue(out, "claude", P)).status, STATUS.DELIVERED); await drain(out, t); assert.equal(t.sends, before);
  await assert.rejects(enqueue(out, "claude", { ...P, body: "anderer Text" }), { code: "handoff_content_conflict" });
});
test("readback is mandatory: send ok but message not readable => stays PENDING (no success claim)", async () => {
  const { box, out } = mk(); const e = await enqueue(out, "claude", P); const r = await attempt(out, e.id, io(box, { lossy: true }));
  assert.equal(r.status, STATUS.PENDING); assert.equal(r.last_error, "readback_missing");
  assert.equal((await attempt(out, e.id, io(box))).status, STATUS.DELIVERED, "idempotent resend after readback works: still one message");
  assert.equal(fs.readdirSync(box).filter((x) => x.startsWith("m-")).length, 1);
});
test("server-side idempotency_conflict (message exists with other body) => FAILED_CONFLICT, nothing overwritten", async () => {
  const { box, out } = mk(); await sendMessage(box, { ...P, body: "Original" }, ctx()); const e = await enqueue(out, "claude", P);
  const r = await attempt(out, e.id, io(box)); assert.equal(r.status, STATUS.FAILED_CONFLICT); assert.equal((await loadMessage(box, e.id)).message.body, "Original");
  const before = r.attempts; assert.equal((await attempt(out, e.id, io(box))).attempts, before, "terminal: no further attempts");
});
test("pendingReport is read-only and body-free", async () => {
  const { box, out } = mk(); const e = await enqueue(out, "claude", P); const rep = await pendingReport(out);
  assert.equal(rep.pending, 1); assert.ok(!JSON.stringify(rep).includes("Arbeit fertig")); assert.equal(JSON.parse(fs.readFileSync(path.join(out, e.id + ".json"), "utf8")).attempts, 0);
});
