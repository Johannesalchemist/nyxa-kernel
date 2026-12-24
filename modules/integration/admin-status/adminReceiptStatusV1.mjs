// Read-only I0 capability nyxa.admin.receipt.status (deployed as dist/toolbox/adminReceiptStatusV1.js).
// Reads ONLY the root-owned four-field projection <dir>/<grant_id>.json written by admin_status_project.py.
// The caller supplies a grant ID, never a path. No raw receipts, no execution, no authority.
import fs from "node:fs";
const UUID = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/;
const HEX = /^[0-9a-f]{64}$/;
const STATUSES = new Set(["APPLIED", "FAILED", "ROLLED_BACK", "DENIED"]);
const VERIF = new Set(["PASSED", "FAILED", "UNKNOWN"]);
const KEYS = ["bundle_sha256", "grant_id", "status", "verification"];
export function readAdminReceiptStatus(dir, query, { fsImpl = fs } = {}) {
  const grantId = query && typeof query === "object" && !Array.isArray(query) && Object.keys(query).length === 1 ? query.grant_id : undefined;
  if (typeof grantId !== "string" || !UUID.test(grantId)) return { error: { code: "invalid_grant_id" } };
  let raw;
  try {
    const d = fsImpl.statSync(dir);
    if (!d.isDirectory() || d.uid !== 0 || (d.mode & 0o002)) return { error: { code: "untrusted_status_directory" } };
    const fd = fsImpl.openSync(`${dir}/${grantId}.json`, fsImpl.constants.O_RDONLY | fsImpl.constants.O_NOFOLLOW);
    try {
      const st = fsImpl.fstatSync(fd);
      if (!st.isFile() || st.uid !== 0 || (st.mode & 0o022) || st.size > 1024) return { error: { code: "invalid_status_record" } };
      raw = fsImpl.readFileSync(fd, "utf8");
    } finally { fsImpl.closeSync(fd); }
  } catch (e) { return { error: { code: e?.code === "ENOENT" ? "unknown_grant" : "status_unavailable" } }; }
  let r; try { r = JSON.parse(raw); } catch { return { error: { code: "invalid_status_record" } }; }
  if (!r || typeof r !== "object" || Array.isArray(r) || Object.keys(r).sort().join() !== KEYS.join() || r.grant_id !== grantId
    || !HEX.test(r.bundle_sha256) || !STATUSES.has(r.status) || !VERIF.has(r.verification)) return { error: { code: "invalid_status_record" } };
  return { grant_id: r.grant_id, bundle_sha256: r.bundle_sha256, status: r.status, verification: r.verification,
    source: "admin-executor receipt projection (four fields only)", note: "nyxa_authority_status covers the development lifecycle only; admin bundles are reported here." };
}

/** Caller gate for the MCP dispatch: the channel must resolve via the mailbox principalOf() logic to an allowed principal. */
export const ALLOWED_PRINCIPALS = Object.freeze(["ari", "claude"]);
export function adminStatusForCaller(dir, query, ctx, principalOf, opts) {
  const p = typeof principalOf === "function" && ctx ? principalOf(ctx.channel, ctx.principalMap) : null;
  if (!p) return { error: { code: "caller_unauthenticated" } };
  if (!ALLOWED_PRINCIPALS.includes(p)) return { error: { code: "caller_not_permitted" } };
  return readAdminReceiptStatus(dir, query, opts);
}
