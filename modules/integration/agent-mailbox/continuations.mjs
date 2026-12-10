// Fortsetzung nach Passkey-Freigabe (P0-Orchestrierung, Dev/Shadow, nicht deployt). Dauerhafter Merker "nach Freigabe von Bundle X tue Y".
// Rein beobachtend: liest Receipts ueber eine injizierte Lookup-Funktion, schreibt NUR den eigenen Merker. Keine Freigabe, keine Rechte, kein Ausloesen von Effekten:
// bei APPLIED+VERIFIED wird der Eintrag READY (Aufgabenbeschreibung fuer den Besitzer), die Ausfuehrung bleibt beim jeweiligen governten Pfad.
// Regeln: abgelaufene Freigabe wird nie wiederverwendet (EXPIRED, neue Anfrage noetig); gleiche Bundle-SHA nie zweimal registriert; READY/DONE/EXPIRED/FAILED sind endgueltig.
import fsp from "node:fs/promises"; import path from "node:path"; import crypto from "node:crypto";
export const ST = Object.freeze({ AWAITING: "AWAITING_APPROVAL", READY: "READY", DONE: "DONE", EXPIRED: "EXPIRED", FAILED: "FAILED" });
const SHA = /^[0-9a-f]{64}$/, REQ = /^[0-9a-f-]{36}$/;
const wr = async (fs, f, o) => { const t = `${f}.${process.pid}.${crypto.randomBytes(4).toString("hex")}.tmp`; const h = await fs.open(t, "w", 0o600); try { await h.writeFile(JSON.stringify(o)); await h.sync(); } finally { await h.close(); } await fs.rename(t, f); };
const file = (dir, sha) => path.join(dir, `${sha}.json`);
export async function register(dir, { bundle_sha256, request_id, expires_at, next_action, owner }, opts = {}) {
  const fs = opts.fs ?? fsp; if (!SHA.test(bundle_sha256) || !REQ.test(request_id) || !Number.isFinite(Date.parse(expires_at)) || typeof next_action !== "string" || !next_action || next_action.length > 300) throw Object.assign(new Error("continuation_invalid"), { code: "continuation_invalid" });
  await fs.mkdir(dir, { recursive: true, mode: 0o700 });
  try { return { created: false, entry: JSON.parse(await fs.readFile(file(dir, bundle_sha256), "utf8")) }; } catch (e) { if (e.code !== "ENOENT") throw e; }   // never resubmit/duplicate an identical bundle SHA
  const entry = { bundle_sha256, request_id, expires_at, next_action, owner: owner ?? null, status: ST.AWAITING, created_at: opts.now ?? new Date().toISOString(), history: [] };
  await wr(fs, file(dir, bundle_sha256), entry); return { created: true, entry };
}
/** lookup(bundle_sha256) -> {status:"APPLIED"|"FAILED"|"PENDING"|null, verified:boolean} (reads receipts; injected, read-only). */
export async function advance(dir, lookup, opts = {}) {
  const fs = opts.fs ?? fsp, now = opts.nowMs ?? Date.now(); let names; try { names = await fs.readdir(dir); } catch (e) { if (e.code === "ENOENT") return []; throw e; }
  const out = [];
  for (const n of names.filter((x) => /^[0-9a-f]{64}\.json$/.test(x)).sort()) {
    const e = JSON.parse(await fs.readFile(path.join(dir, n), "utf8")); if (e.status !== ST.AWAITING) { out.push({ bundle_sha256: e.bundle_sha256, status: e.status }); continue; }
    let r = null; try { r = await lookup(e.bundle_sha256); } catch { r = null; }          // lookup failure = no information: stay AWAITING (fail closed, no success claim)
    let next = null, why = null;
    if (r?.status === "APPLIED" && r.verified === true) { next = ST.READY; why = "receipt_applied_verified"; }
    else if (r?.status === "FAILED") { next = ST.FAILED; why = "receipt_failed"; }
    else if (now >= Date.parse(e.expires_at)) { next = ST.EXPIRED; why = "approval_expired"; }   // an expired approval is never reused; a new request is needed
    if (next) { e.status = next; e.history.push({ at: new Date(now).toISOString(), to: next, why }); await wr(fs, path.join(dir, n), e); }
    out.push({ bundle_sha256: e.bundle_sha256, status: e.status, ...(e.status === ST.READY ? { next_action: e.next_action } : {}) });
  }
  return out;
}
export async function markDone(dir, bundle_sha256, opts = {}) {
  const fs = opts.fs ?? fsp, f = file(dir, bundle_sha256), e = JSON.parse(await fs.readFile(f, "utf8"));
  if (e.status !== ST.READY) throw Object.assign(new Error("not_ready"), { code: "not_ready" }); e.status = ST.DONE; e.history.push({ at: opts.now ?? new Date().toISOString(), to: ST.DONE, why: "owner_completed" }); await wr(fs, f, e); return e;
}
