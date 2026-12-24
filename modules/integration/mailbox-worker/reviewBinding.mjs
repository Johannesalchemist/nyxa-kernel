// INV-MAILBOX-01 / Codex snapshot binding: a review order is bound to the exact commit (and, when given, the snapshot's files hash). The TRUSTED RUNNER compares the
// order with the snapshot manifest (.nyxa-snapshot.json, root-owned, written by build_codex_snapshot_bundle.py) BEFORE the model starts. A stale or unknown snapshot yields
// BLOCKED_STALE_SNAPSHOT written by the runner (the model never reviews the wrong code). On a match the RUNNER appends the confirmation line to the result; the release
// verifier then requires exactly that line, so a review without positive proof of the requested snapshot never counts - even if it carries no stale marker.
const HEX40 = /^[0-9a-f]{40}$/, HEX64 = /^[0-9a-f]{64}$/;
const one = (body, k) => { const m = [...String(body ?? "").matchAll(new RegExp(`^${k}: (.*)$`, "gm"))]; return m.length === 1 ? m[0][1] : m.length === 0 ? undefined : null; };
/** Order lines to add to a review request body. files_sha256 = the snapshot's content fingerprint (manifest.files_sha256). */
export const bindingLines = (commit, filesSha256) => `commit: ${commit}${filesSha256 ? `\nsnapshot_files_sha256: ${filesSha256}` : ""}`;
/** -> { commit, files } | null (no commit named) ; files is undefined when the order is not content-bound; a malformed/duplicated line -> {invalid:true} */
export function requested(body) {
  const c = one(body, "commit"), f = one(body, "snapshot_files_sha256");
  if (c === undefined) return null;
  if (c === null || !HEX40.test(c) || f === null || (f !== undefined && !HEX64.test(f))) return { invalid: true };
  return { commit: c, files: f };
}
export const confirmationLine = (commit, files) => `snapshot_check: MATCH commit=${commit} files_sha256=${files}`;
/** manifest = parsed .nyxa-snapshot.json or null. status: NOT_BOUND (order names no commit) | MATCH | STALE | UNKNOWN (manifest missing/unreadable/invalid order). */
export function snapshotGate(body, manifest) {
  const r = requested(body); if (!r) return { status: "NOT_BOUND" };
  if (r.invalid) return { status: "UNKNOWN", reason: "order_binding_malformed" };
  const m = manifest && HEX40.test(manifest.commit ?? "") && HEX64.test(manifest.files_sha256 ?? "") ? manifest : null;
  if (!m) return { status: "UNKNOWN", reason: "snapshot_manifest_missing", requested: r };
  if (m.commit !== r.commit || (r.files !== undefined && m.files_sha256 !== r.files)) return { status: "STALE", requested: r, found: { commit: m.commit, files: m.files_sha256 } };
  return { status: "MATCH", requested: r, line: r.files !== undefined ? confirmationLine(m.commit, m.files_sha256) : null, found: { commit: m.commit, files: m.files_sha256 } };
}
export const blockedText = (g) => `BLOCKED_STALE_SNAPSHOT (${g.status}${g.reason ? ":" + g.reason : ""}) requested_commit=${g.requested?.commit ?? "-"} found_commit=${g.found?.commit ?? "none"}${g.requested?.files ? ` requested_files_sha256=${g.requested.files} found_files_sha256=${g.found?.files ?? "none"}` : ""}\nNo review was performed: the snapshot is not the requested commit.`;
import crypto from "node:crypto";
import { fitResult } from "./workerCore.mjs";
import fs from "node:fs";
import path from "node:path";
const sha256 = (t) => crypto.createHash("sha256").update(t).digest("hex");
export const BINDING_SCHEMA = "nyxa-review-binding-v1";
/** Codex review (HIGH, provenance): text in the result can come from the model. The runner therefore (1) removes every model-written snapshot_check line, (2) appends its own as the LAST line,
 *  and (3) writes an attestation record OUTSIDE the model output (bindingRecord) that binds message id, commit, files hash AND the sha256 of the exact result text. */
export const stripModelConfirmations = (t) => String(t ?? "").split("\n").filter((l) => !/^\s*snapshot_check\s*:/i.test(l)).join("\n");
export const bindingRecord = ({ messageId, gate, resultText }) => ({ schema: BINDING_SCHEMA, message_id: messageId, commit: gate.found.commit, files_sha256: gate.found.files, result_sha256: sha256(resultText) });
const jsonBytes = (t) => Buffer.byteLength(JSON.stringify(t));
/** Runner side, pure: model output -> { final, record } . Model-written confirmation lines are removed, the model part is fitted so the runner's line is ALWAYS the last line and the worker never has to cut,
 *  and the attestation record binds the exact final text. NOT_BOUND / legacy orders: text unchanged, no record. */
export function finalizeResult({ kept, fullSha, gate, messageId, maxJson }) {
  if (!gate?.line) return { final: kept, bytes: null };
  const body = fitResult(stripModelConfirmations(kept), maxJson - jsonBytes("\n" + gate.line), fullSha), final = `${body}\n${gate.line}`;
  return { final, bytes: bindingBytes(bindingRecord({ messageId, gate, resultText: final })) };
}
export function verifyBindingRecord(rec, { order, messageId, resultText }) {
  const r = requested(order);
  if (!r || r.invalid || r.files === undefined) return { ok: false, why: "order_not_content_bound" };
  if (!rec || typeof rec !== "object" || rec.schema !== BINDING_SCHEMA) return { ok: false, why: "review_binding_not_attested" };
  if (rec.message_id !== messageId || rec.commit !== r.commit || rec.files_sha256 !== r.files) return { ok: false, why: "review_binding_record_differs_from_order" };
  if (rec.result_sha256 !== sha256(String(resultText ?? ""))) return { ok: false, why: "review_binding_record_not_for_this_result" };
  return { ok: true };
}
/** Canonical record bytes; the file name in the spool and in the system of record is their sha256 (content-addressed, like the run records). */
export const bindingBytes = (rec) => Buffer.from(JSON.stringify(rec, Object.keys(rec).sort()));
export const validBinding = (name, bytes) => { if (!/^[0-9a-f]{64}\.json$/.test(name) || sha256(bytes) !== name.slice(0, 64)) return "name_not_content_address";
  let r; try { r = JSON.parse(bytes.toString("utf8")); } catch { return "not_json"; }
  return r?.schema === BINDING_SCHEMA && /^m-[0-9a-f]{32}$/.test(r.message_id) && HEX40.test(r.commit) && HEX64.test(r.files_sha256) && HEX64.test(r.result_sha256) ? null : "schema_invalid"; };
/** Verifier-side reader over a directory of content-addressed binding records (the recorder's store): every well-formed record of this message id. */
export function fileBindingFetcher(dir, readFile = (n) => { const st = fs.lstatSync(path.join(dir, n)); return st.isFile() && st.size <= 4096 ? fs.readFileSync(path.join(dir, n)) : null; }) {
  return async (messageId) => { if (!/^m-[0-9a-f]{32}$/.test(messageId)) return []; const out = [];
    let names = []; try { names = fs.readdirSync(dir); } catch { return []; }
    for (const n of names) { try { const b = readFile(n); if (b && !validBinding(n, b)) { const r = JSON.parse(b.toString("utf8")); if (r.message_id === messageId) out.push(r); } } catch { /* unreadable = not evidence */ } }
    return out; };
}
/** Verifier side. A CONTENT-BOUND order (with snapshot_files_sha256) needs BOTH: the attestation record written by the runner for exactly this result, AND the runner's confirmation as the single, last line.
 *  A line in the text alone is never enough (the model can write it). Orders without the files line stay on the legacy rule. */
export async function resultConfirmsBinding(body, resultText, { fetchBinding, messageId } = {}) {
  const r = requested(body); if (!r) return { ok: true, bound: false };
  if (r.invalid) return { ok: false, why: "order_binding_malformed" };
  if (r.files === undefined) return { ok: true, bound: false };
  const text = String(resultText ?? "");
  if (/BLOCKED_STALE_SNAPSHOT/.test(text)) return { ok: false, why: "review_on_stale_snapshot" };
  const want = confirmationLine(r.commit, r.files), all = text.split("\n"), lines = all.filter((l) => /^\s*snapshot_check\s*:/i.test(l));
  if (lines.length !== 1 || lines[0] !== want || all[all.length - 1] !== want) return { ok: false, why: "review_without_matching_snapshot_confirmation" };
  let recs = []; try { const got = await fetchBinding?.(messageId); recs = Array.isArray(got) ? got : got ? [got] : []; } catch { recs = []; }
  if (!recs.length) return { ok: false, why: "review_binding_not_attested" };
  let last; for (const rec of recs) { last = verifyBindingRecord(rec, { order: body, messageId, resultText: text }); if (last.ok) return { ok: true, bound: true, attested: true }; }
  return last;
}
