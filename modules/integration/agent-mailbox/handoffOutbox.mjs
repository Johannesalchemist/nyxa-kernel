// INV-HANDOFF-01: jede abgeschlossene Arbeit wird per Mailbox uebergeben, nachweisbar. Reiner Client-Baustein (Dev/Shadow, nicht deployt).
// - Stabile ID: dieselbe wie der Server (messageId aus from,to,task_id,correlation_id,kind); der Sendevorgang ist serverseitig idempotent.
// - Durable Pending-Zustand: erst auf Platte (atomar, fsync), dann senden. Verbindungsfehler => bleibt PENDING, nie still verworfen.
// - Readback: DELIVERED erst, wenn die Nachricht per Lesepfad mit gleichem message_sha256 gefunden wurde. Sonst bleibt der Eintrag PENDING (Sendeantwort allein genuegt nicht).
// - Idempotenter Retry: gleiche ID => kein Duplikat; Inhaltskonflikt (idempotency_conflict) => FAILED_CONFLICT, kein Ueberschreiben.
// Keine neuen Rechte: send/readback werden injiziert und laufen ueber den bestehenden governten Pfad.
import fsp from "node:fs/promises";
import path from "node:path";
import crypto from "node:crypto";
import { messageId } from "./agentMailboxV1.mjs";

const sha = (s) => crypto.createHash("sha256").update(s).digest("hex");
export const STATUS = Object.freeze({ PENDING: "PENDING", DELIVERED: "DELIVERED", FAILED_CONFLICT: "FAILED_CONFLICT" });
const KEYS = ["to", "task_id", "correlation_id", "kind", "body", "reply_to"];

async function writeAtomic(fs, file, obj) {
  const tmp = `${file}.${process.pid}.${crypto.randomBytes(4).toString("hex")}.tmp`;
  const fh = await fs.open(tmp, "w", 0o600); try { await fh.writeFile(JSON.stringify(obj)); await fh.sync(); } finally { await fh.close(); }
  await fs.rename(tmp, file); await syncDir(fs, path.dirname(file));   // Codex review (MEDIUM): the rename itself must survive a crash
}
async function syncDir(fs, d) { const h = await fs.open(d, "r"); try { await h.sync(); } finally { await h.close(); } }
/** Create-only (link, never rename): of two concurrent enqueues of the same id exactly one creates the entry; the other sees EEXIST and compares. */
async function createOnly(fs, file, obj) {
  const tmp = `${file}.${process.pid}.${crypto.randomBytes(4).toString("hex")}.new`;
  const fh = await fs.open(tmp, "wx", 0o600); try { await fh.writeFile(JSON.stringify(obj)); await fh.sync(); } finally { await fh.close(); }
  try { await fs.link(tmp, file); await syncDir(fs, path.dirname(file)); return true; } catch (e) { if (e.code === "EEXIST") return false; throw e; } finally { await fs.unlink(tmp).catch(() => undefined); }
}
const entryFile = (dir, id) => path.join(dir, `${id}.json`);

/** Registers a handoff durably BEFORE any send. Same coordinates + same content => same entry (idempotent). */
export async function enqueue(dir, from, payload, opts = {}) {
  const fs = opts.fs ?? fsp; await fs.mkdir(dir, { recursive: true, mode: 0o700 });
  const p = Object.fromEntries(KEYS.filter((k) => payload[k] !== undefined).map((k) => [k, payload[k]]));
  const id = messageId(from, p.to, p.task_id, p.correlation_id, p.kind), file = entryFile(dir, id), content_sha256 = sha(JSON.stringify(p));
  try { const cur = JSON.parse(await fs.readFile(file, "utf8")); if (cur.content_sha256 !== content_sha256) throw Object.assign(new Error("handoff_content_conflict"), { code: "handoff_content_conflict", id }); return cur; }
  catch (e) { if (e.code === "handoff_content_conflict") throw e; if (e.code !== "ENOENT") throw e; }
  const entry = { id, status: STATUS.PENDING, payload: p, content_sha256, attempts: 0, created_at: opts.now ?? new Date().toISOString(), last_error: null, delivered_sha256: null };
  if (await createOnly(fs, file, entry)) return entry;
  const cur = JSON.parse(await fs.readFile(file, "utf8"));   // lost the race: same content => the winner's entry is ours too (idempotent); different content => conflict
  if (cur.content_sha256 !== content_sha256) throw Object.assign(new Error("handoff_content_conflict"), { code: "handoff_content_conflict" });
  return cur;
}

/** One delivery attempt. send(payload)->{id,message_sha256?}; readback(id)->{message_sha256}|null. Never throws on transport errors. */
export async function attempt(dir, id, { send, readback, preflight }, opts = {}) {
  const fs = opts.fs ?? fsp, file = entryFile(dir, id); const e = JSON.parse(await fs.readFile(file, "utf8"));
  if (e.status === STATUS.DELIVERED || e.status === STATUS.FAILED_CONFLICT) return e;
  e.attempts++; e.last_attempt_at = opts.now ?? new Date().toISOString();
  try {
    // INV-MAILBOX-01: optional drift preflight (release/mailboxPreflight.mjs) before the first send of a session. Only a BLOCKING verdict stops the send;
    // the entry stays PENDING (durable, never dropped) with the finding named. Older-generation drift that leaves the base path intact does not block.
    // Codex review (enforcement gap): the preflight is no longer optional. Without one the entry stays PENDING (fail closed); only an explicit, visible opts.unchecked (tests, offline tooling) skips it.
    if (!preflight && !opts.unchecked) { e.last_error = "preflight_missing"; await writeAtomic(fs, file, e); return e; }
    if (preflight) { const v = await preflight(); if (v && v.base_ok === false) { e.last_error = ("preflight_blocked:" + (v.findings?.find((f) => f.severity === "block" || !f.severity)?.code ?? "drift")).slice(0, 80); await writeAtomic(fs, file, e); return e; } }
    const r = await send(e.payload);
    if (r?.id && r.id !== id) throw Object.assign(new Error("id_mismatch"), { code: "id_mismatch" });
    const rb = await readback(id);
    if (!rb || !rb.message_sha256) throw Object.assign(new Error("readback_missing"), { code: "readback_missing" });
    if (r?.message_sha256 && r.message_sha256 !== rb.message_sha256) throw Object.assign(new Error("readback_mismatch"), { code: "readback_mismatch" });
    e.status = STATUS.DELIVERED; e.delivered_sha256 = rb.message_sha256; e.last_error = null;
  } catch (err) {
    e.last_error = String(err.code ?? err.message ?? "send_failed").slice(0, 80);
    if (err.code === "idempotency_conflict") e.status = STATUS.FAILED_CONFLICT;   // same id, different content: never overwrite, needs a human/new correlation_id
  }
  await writeAtomic(fs, file, e); return e;
}

/** Retry sweep after reconnect/restart: every PENDING entry once; DELIVERED are never re-sent. Returns a summary without bodies. */
export async function drain(dir, io, opts = {}) {
  const fs = opts.fs ?? fsp; let names; try { names = await fs.readdir(dir); } catch (e) { if (e.code === "ENOENT") return { pending: 0, delivered: 0, conflict: 0, items: [] }; throw e; }
  const items = [];
  for (const n of names.filter((x) => /^m-[0-9a-f]{32}\.json$/.test(x)).sort()) { const e = await attempt(dir, n.slice(0, -5), io, opts); items.push({ id: e.id, status: e.status, attempts: e.attempts, last_error: e.last_error }); }
  const c = (s) => items.filter((i) => i.status === s).length;
  return { pending: c(STATUS.PENDING), delivered: c(STATUS.DELIVERED), conflict: c(STATUS.FAILED_CONFLICT), items };
}

/** Read-only status for alarms/observers: ids, states, counters only (never bodies); changes nothing. */
export async function pendingReport(dir, opts = {}) {
  const fs = opts.fs ?? fsp; let names; try { names = await fs.readdir(dir); } catch (e) { if (e.code === "ENOENT") return { pending: 0, delivered: 0, conflict: 0, items: [] }; throw e; }
  const items = [];
  for (const n of names.filter((x) => /^m-[0-9a-f]{32}\.json$/.test(x)).sort()) { const e = JSON.parse(await fs.readFile(path.join(dir, n), "utf8")); items.push({ id: e.id, status: e.status, attempts: e.attempts, last_error: e.last_error }); }
  const c = (s) => items.filter((i) => i.status === s).length;
  return { pending: c(STATUS.PENDING), delivered: c(STATUS.DELIVERED), conflict: c(STATUS.FAILED_CONFLICT), items };
}
