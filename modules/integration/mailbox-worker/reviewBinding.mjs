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
/** Verifier side: for a CONTENT-BOUND order the result must carry exactly one literal confirmation line and no stale marker. Orders without the files line stay on the legacy rule. */
export function resultConfirmsBinding(body, resultText) {
  const r = requested(body); if (!r) return { ok: true, bound: false };
  if (r.invalid) return { ok: false, why: "order_binding_malformed" };
  if (r.files === undefined) return { ok: true, bound: false };
  if (/BLOCKED_STALE_SNAPSHOT/.test(resultText ?? "")) return { ok: false, why: "review_on_stale_snapshot" };
  const want = confirmationLine(r.commit, r.files), lines = String(resultText ?? "").split("\n").filter((l) => /^snapshot_check:/.test(l));
  return lines.length === 1 && lines[0] === want ? { ok: true, bound: true } : { ok: false, why: "review_without_matching_snapshot_confirmation" };
}
