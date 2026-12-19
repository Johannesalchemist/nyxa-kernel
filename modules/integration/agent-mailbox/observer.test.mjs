// P0: Observer + Fortsetzung nach Passkey: Ablauf, Wiederanlauf, Duplikat, Fail-closed; Beobachtung veraendert die Mailbox nie.
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path"; import crypto from "node:crypto";
import { sendMessage } from "./agentMailboxV1.mjs"; import { enqueue } from "./handoffOutbox.mjs"; import { register, advance, markDone, ST } from "./continuations.mjs"; import { observe } from "./observer.mjs";
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), "obs-")); const SHA = "a".repeat(64), SHA2 = "b".repeat(64), REQ = "11111111-2222-3333-4444-555555555555";
const T = (s) => Date.parse("2026-12-10T22:00:00Z") + s * 1000, EXP = "2026-12-10T22:15:00Z";
const reg = (d, sha = SHA) => register(d, { bundle_sha256: sha, request_id: REQ, expires_at: EXP, next_action: "Codex-Review anstossen: m-... senden" });
const snap = (d) => { const h = crypto.createHash("sha256"); const w = (p) => { for (const n of fs.readdirSync(p).sort()) { const f = path.join(p, n), s = fs.lstatSync(f); h.update(n); s.isDirectory() ? w(f) : h.update(fs.readFileSync(f)); } }; w(d); return h.digest("hex"); };
test("register: validated, durable, identical bundle SHA is never registered twice", async () => {
  const d = tmp(); const a = await reg(d); assert.equal(a.created, true); assert.equal((await reg(d)).created, false);
  await assert.rejects(register(d, { bundle_sha256: "x", request_id: REQ, expires_at: EXP, next_action: "y" }), { code: "continuation_invalid" });
  await assert.rejects(register(d, { bundle_sha256: SHA2, request_id: REQ, expires_at: "kaputt", next_action: "y" }), { code: "continuation_invalid" });
});
test("approval -> READY only after APPLIED + VERIFIED; unverified or unknown stays AWAITING; lookup error fails closed", async () => {
  const d = tmp(); await reg(d);
  assert.equal((await advance(d, async () => ({ status: "APPLIED", verified: false }), { nowMs: T(60) }))[0].status, ST.AWAITING);
  assert.equal((await advance(d, async () => { throw new Error("boom"); }, { nowMs: T(60) }))[0].status, ST.AWAITING);
  const r = await advance(d, async () => ({ status: "APPLIED", verified: true }), { nowMs: T(120) }); assert.equal(r[0].status, ST.READY); assert.match(r[0].next_action, /Codex-Review/);
  assert.equal((await advance(d, async () => null, { nowMs: T(9999) }))[0].status, ST.READY, "READY is terminal: a later expiry never revokes or re-triggers it");
});
test("expiry: an expired approval ends EXPIRED and is never reused; failed receipt -> FAILED", async () => {
  const d = tmp(); await reg(d); await reg(d, SHA2);
  const r = await advance(d, async (s) => (s === SHA2 ? { status: "FAILED" } : null), { nowMs: T(16 * 60) }); const by = Object.fromEntries(r.map((x) => [x.bundle_sha256, x.status]));
  assert.equal(by[SHA], ST.EXPIRED); assert.equal(by[SHA2], ST.FAILED);
  assert.equal((await advance(d, async () => ({ status: "APPLIED", verified: true }), { nowMs: T(17 * 60) })).find((x) => x.bundle_sha256 === SHA).status, ST.EXPIRED, "late approval does not resurrect it");
  assert.equal((await reg(d)).created, false, "same SHA cannot be re-registered: needs a new bundle/request");
});
test("restart: state survives a new process (fresh calls), markDone only from READY, exactly once", async () => {
  const d = tmp(); await reg(d); await assert.rejects(markDone(d, SHA), { code: "not_ready" });
  await advance(d, async () => ({ status: "APPLIED", verified: true }), { nowMs: T(10) }); const e = await markDone(d, SHA); assert.equal(e.status, ST.DONE); await assert.rejects(markDone(d, SHA), { code: "not_ready" });
});
test("observe: read-only composition, recommends drain/continue/renew, never touches the mailbox, no body text", async () => {
  const mb = tmp(), ob = tmp(), cd = tmp(); const MAP = { "data-tunnel-v2": "ari", "data-claude-epoch-20261106": "claude" };
  await sendMessage(mb, { to: "claude", task_id: "t", correlation_id: "c1", kind: "request", body: "GEHEIMER-TEXT" }, { channel: "data-tunnel-v2", principalMap: MAP, decision: { outcome: "ALLOW" }, now: "2026-12-10T21:00:00Z", proposal: { n: 1 } });
  await enqueue(ob, "claude", { to: "ari", task_id: "t", correlation_id: "h1", kind: "notice", body: "GEHEIMER-TEXT-2" }); await reg(cd); await reg(cd, SHA2);
  const before = snap(mb) + snap(ob); const lookup = async (s) => (s === SHA ? { status: "APPLIED", verified: true } : null);
  const r = await observe({ mailboxDir: mb, who: "claude", outboxDir: ob, contDir: cd, lookup }, { nowMs: T(60), now: T(3600) });
  assert.equal(snap(mb) + snap(ob), before, "mailbox and outbox untouched by observing");
  const kinds = r.recommended.map((x) => x.do); assert.ok(kinds.includes("drain_handoff_outbox")); assert.ok(kinds.includes("continue_after_approval")); assert.ok(kinds.includes("attend_critical_mailbox_items"));
  assert.ok(!JSON.stringify(r).includes("GEHEIMER")); assert.equal(r.level, "critical");
  const r2 = await observe({ mailboxDir: mb, who: "claude", outboxDir: ob, contDir: cd, lookup }, { nowMs: T(20 * 60), now: T(3600) }); assert.ok(r2.recommended.some((x) => x.do === "request_new_approval"));
});
test("observe degrades instead of throwing when sources are unreadable", async () => {
  const r = await observe({ mailboxDir: "/nonexistent-mb", who: "claude", outboxDir: tmp(), contDir: tmp() }, { nowMs: T(1) }); assert.ok(["degraded", "none", "info"].includes(r.level)); assert.ok(r.alerts.error || r.level);
});
