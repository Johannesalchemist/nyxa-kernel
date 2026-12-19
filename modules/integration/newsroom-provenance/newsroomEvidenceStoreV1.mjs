// Newsroom Evidence Store (runtime module, deployed as dist/toolbox/newsroomEvidenceStoreV1.js).
// The runtime captures every model contribution of nyxa_newsroom_consult BEFORE the result goes back to the caller:
// one immutable record per (newsroom task_id, participant) in a dedicated store shared by all runtime channels.
//  - atomic + durable: tmp (O_EXCL|O_NOFOLLOW) -> fsync -> link() to the final name (never overwrites) -> fsync dir + parent
//  - idempotent: identity = content_sha256 over provider-returned content only; same content = duplicate, other = conflict
//  - no truncation: oversize records/fields are NOT stored silently but reported (too_large / oversize marker + incomplete)
//  - no symlinks: task dirs must be real directories owned by this uid; files are opened O_NOFOLLOW and must be regular
//  - nothing is promoted to fact: srm_tag_of_content MODEL_OUTPUT; governance must be present (ALLOW) or the record is incomplete
// The audit receives only metadata, hashes and references (auditObservations).
import { createHash, randomBytes } from "node:crypto";
import * as fsp from "node:fs/promises";
import { constants as C } from "node:fs";
import path from "node:path";
export const SCHEMA = "nyxa-newsroom-raw-v1";
export const MAX_RECORD_BYTES = 1_000_000, MAX_CONTRIBUTIONS = 16, MAX_READBACK_BYTES = 4_000_000, STORE_TIMEOUT_MS = 5000;
const sha = (s) => createHash("sha256").update(s).digest("hex");
const canonical = (v) => Array.isArray(v) ? `[${v.map(canonical).join(",")}]`
  : v && typeof v === "object" ? `{${Object.keys(v).sort().map((k) => JSON.stringify(k) + ":" + canonical(v[k])).join(",")}}` : JSON.stringify(v ?? null);
const SAFE = /^[A-Za-z0-9._:@+-]{1,128}$/;
const safeName = (v) => (typeof v === "string" && SAFE.test(v) && v !== "." && v !== ".." ? v : null);
const OVERSIZE = (v) => `<oversize:${v.length}>`;
const field = (v, n, flags) => { if (typeof v !== "string") return null; if (v.length > n) { flags.add("oversize_field"); return OVERSIZE(v); } return v; };
const CONTENT_KEYS = ["newsroom_task_id", "participant", "provider", "requested_model", "actual_model", "request_id", "provider_output_sha256", "started_at", "completed_at", "status", "error_code", "output"];

export function buildRecord(c, ctx) {
  const flags = new Set(); const output = typeof c.output === "string" ? c.output : null;
  const body = { schema: SCHEMA, srm_tag_of_content: "MODEL_OUTPUT",
    experiment_id: field(ctx.provenance?.taskId, 200, flags), run_id: field(ctx.provenance?.runId, 200, flags), newsroom_task_id: field(ctx.result?.task_id, 128, flags),
    participant: field(c.participant, 64, flags), provider: field(c.provider ?? c.transport, 64, flags), requested_model: field(c.requested_model, 256, flags),
    actual_model: field(c.actual_model, 256, flags), request_id: field(c.request_id, 512, flags), input_sha256: sha(String(ctx.input?.prompt ?? "")),
    output_sha256: output === null ? null : sha(output), provider_output_sha256: field(c.output_sha256, 64, flags), started_at: field(c.started_at, 40, flags),
    completed_at: field(c.completed_at, 40, flags), status: field(c.status, 32, flags), error_code: field(c.error_code, 200, flags), output,
    governance: { action: "nyxa_newsroom_consult", proposal_sha256: sha(canonical(ctx.proposal ?? {})),
      gamma_outcome: typeof ctx.decision?.outcome === "string" ? ctx.decision.outcome.slice(0, 16) : null,
      gamma_domain: typeof ctx.decision?.domain === "string" ? ctx.decision.domain.slice(0, 16) : null, gamma_reason: typeof ctx.decision?.reason === "string" ? ctx.decision.reason.slice(0, 100) : null },
    caller: { declared_actor: field(ctx.proposal?.actor, 64, flags), requesting_identity: field(ctx.provenance?.requestingIdentity, 64, flags), channel: field(ctx.channel, 64, flags),
      authenticated: false, note: "actor is declared by the proposal; channel = runtime data dir of the serving process" },
    captured_at: ctx.now };
  // provenance problems are recorded, never hidden (red team M6/M7, H1)
  if (body.governance.gamma_outcome !== "ALLOW") flags.add("governance_missing");
  if (output !== null && (!body.request_id || !body.actual_model || !body.status)) flags.add("provenance_incomplete");
  if (output !== null && body.provider_output_sha256 && body.provider_output_sha256 !== body.output_sha256) flags.add("provider_hash_mismatch");
  if (body.requested_model && body.actual_model && body.requested_model !== body.actual_model) flags.add("model_identity_mismatch");
  body.flags = [...flags].sort();
  body.content_sha256 = sha(canonical(Object.fromEntries(CONTENT_KEYS.map((k) => [k, body[k]]))));
  return { ...body, record_sha256: sha(canonical(body)) };
}
export function verifyRecord(r) {
  if (!r || r.schema !== SCHEMA) return "schema";
  const { record_sha256, ...body } = r;
  if (sha(canonical(body)) !== record_sha256) return "record_hash";
  if (sha(canonical(Object.fromEntries(CONTENT_KEYS.map((k) => [k, r[k]])))) !== r.content_sha256) return "content_hash";
  if (r.output !== null && sha(r.output) !== r.output_sha256) return "output_hash";
  if (r.output !== null && r.provider_output_sha256 && r.provider_output_sha256 !== r.output_sha256) return "provider_hash_mismatch";
  return "ok";
}
const myUid = () => (typeof process.getuid === "function" ? process.getuid() : null);
async function realDir(fs, p) { const st = await fs.lstat(p); if (!st.isDirectory() || st.isSymbolicLink() || (myUid() !== null && st.uid !== myUid())) throw Object.assign(new Error("unsafe_dir"), { code: "UNSAFE_DIR" }); }
async function readRegular(fs, p) {
  const fh = await fs.open(p, C.O_RDONLY | C.O_NOFOLLOW);
  try { const st = await fh.stat(); if (!st.isFile()) throw Object.assign(new Error("not_regular"), { code: "NOT_REGULAR" }); if (st.size > MAX_RECORD_BYTES + 4096) throw Object.assign(new Error("too_large"), { code: "TOO_LARGE" }); return await fh.readFile("utf8"); }
  finally { await fh.close(); }
}
async function fsyncDir(fs, p) { const dh = await fs.open(p, C.O_RDONLY | C.O_DIRECTORY | C.O_NOFOLLOW); try { await dh.sync(); } finally { await dh.close(); } }
async function persistOne(dir, rec, fs) {
  const task = safeName(rec.newsroom_task_id), part = safeName(rec.participant);
  if (!task || !part) return { persisted: false, error: "invalid_identifier" };
  const data = Buffer.from(JSON.stringify(rec) + "\n", "utf8");
  if (data.length > MAX_RECORD_BYTES) return { persisted: false, error: "too_large", bytes: data.length };
  const tdir = path.join(dir, task); const final = path.join(tdir, `${part}.json`); const tmp = path.join(tdir, `.tmp-${part}-${randomBytes(6).toString("hex")}`);
  try {
    await realDir(fs, dir);
    let created = false;
    try { await fs.mkdir(tdir, { mode: 0o750 }); created = true; } catch (e) { if (e.code !== "EEXIST") throw e; }
    await realDir(fs, tdir); if (created) { await fs.chmod(tdir, 0o750); await fsyncDir(fs, dir); }
    const fh = await fs.open(tmp, C.O_WRONLY | C.O_CREAT | C.O_EXCL | C.O_NOFOLLOW, 0o440);
    try { await fh.writeFile(data); await fh.chmod(0o440); await fh.sync(); } finally { await fh.close(); }
    try { await fs.link(tmp, final); }
    catch (e) {
      if (e.code !== "EEXIST") throw e;
      const prev = JSON.parse(await readRegular(fs, final));
      const same = prev.content_sha256 === rec.content_sha256;
      return { persisted: same, duplicate: true, conflict: !same, ref: `${task}/${part}` };
    } finally { await fs.unlink(tmp).catch(() => undefined); }
    await fsyncDir(fs, tdir);
    return { persisted: true, ref: `${task}/${part}` };
  } catch (e) { return { persisted: false, error: `io:${e.code ?? "error"}` }; }
}
async function persistAll(result, input, proposal, decision, opts) {
  const fs = opts.fs ?? fsp; const now = opts.now ?? new Date().toISOString();
  const all = (Array.isArray(result?.contributions) ? result.contributions : []).filter((c) => c && typeof c === "object");
  if (!opts.dir) return { status: "incomplete", reason: "store_not_configured", records: [] };
  const out = [];
  for (const c of all.slice(0, MAX_CONTRIBUTIONS)) {
    const rec = buildRecord(c, { result, input, proposal, decision, provenance: proposal?.provenance, channel: opts.channel, now });
    out.push({ participant: rec.participant, status: rec.status, request_id: rec.request_id, actual_model: rec.actual_model, output_sha256: rec.output_sha256,
      content_sha256: rec.content_sha256, record_sha256: rec.record_sha256, flags: rec.flags, ...(await persistOne(opts.dir, rec, fs)) });
  }
  const reasons = [];
  if (all.length > MAX_CONTRIBUTIONS) reasons.push("contributions_truncated");
  if (out.length === 0) reasons.push("no_contributions");
  if (out.some((r) => !r.persisted)) reasons.push("not_persisted");
  if (out.some((r) => r.conflict)) reasons.push("conflict");
  if (out.some((r) => r.flags.length)) reasons.push("flagged_provenance");
  return { status: reasons.length ? "incomplete" : "complete", reasons, records: out };
}
/** Never throws; bounded by STORE_TIMEOUT_MS. Returns {status: "complete"|"incomplete", reasons, records}. */
export async function persistNewsroomEvidence(result, input, proposal, decision, opts = {}) {
  let timer;
  try {
    return await Promise.race([persistAll(result, input, proposal, decision, opts),
      new Promise((res) => { timer = setTimeout(() => res({ status: "incomplete", reasons: ["timeout"], records: [] }), opts.timeoutMs ?? STORE_TIMEOUT_MS); })]);
  } catch { return { status: "incomplete", reasons: ["internal"], records: [] }; }
  finally { clearTimeout(timer); }
}
/** Audit observations: metadata, hashes and references only (never output or prompt). */
export function auditObservations(result, persistence, proposal) {
  const id = (v) => (typeof v === "string" && /^[A-Za-z0-9._:\/@+-]{1,64}$/.test(v) ? v : "-");
  return [`newsroom task_id=${id(result?.task_id)} experiment=${id(proposal?.provenance?.taskId)} run=${id(proposal?.provenance?.runId)} evidence=${persistence.status}${persistence.reasons?.length ? " reasons=" + persistence.reasons.join(",") : ""}`,
    ...persistence.records.slice(0, MAX_CONTRIBUTIONS).map((r) => `participant=${id(r.participant)} status=${id(r.status)} model=${id(r.actual_model)} request_id=${id(r.request_id)} output_sha256=${r.output_sha256 ?? "-"} record_sha256=${r.record_sha256} ref=${r.ref ?? "-"} persisted=${r.persisted}${r.error ? " error=" + id(r.error) : ""}${r.conflict ? " CONFLICT" : ""}${r.flags?.length ? " flags=" + r.flags.join(",") : ""}`)];
}
export const READBACK_KEYS = ["newsroomTaskId", "experimentId", "runId", "limit"];
/** Read-back for the experimenter: verifies every record; bounded by count and bytes (truncation is reported).
 * Never throws: errors are explicit so a caller can tell a bad query from a store/permission/adapter problem. */
export async function readNewsroomEvidence(dir, query, opts = {}) {
  const fs = opts.fs ?? fsp; const q = query ?? {};
  if (typeof q !== "object" || Array.isArray(q)) return { error: { code: "query_invalid", detail: "query must be an object", allowed_keys: READBACK_KEYS } };
  const unknown = Object.keys(q).filter((k) => !READBACK_KEYS.includes(k));
  if (unknown.length) return { error: { code: "query_invalid", detail: "unknown keys", unknown_keys: unknown.slice(0, 10), allowed_keys: READBACK_KEYS,
    ...(unknown.includes("taskId") ? { hint: "use experimentId for the experiment (provenance taskId) or newsroomTaskId for the newsroom task" } : {}) } };
  for (const k of ["newsroomTaskId", "experimentId", "runId"]) if (q[k] !== undefined && (typeof q[k] !== "string" || q[k].length > 200)) return { error: { code: "query_invalid", detail: `${k} must be a string <= 200`, allowed_keys: READBACK_KEYS } };
  try {
    const limit = Math.min(Math.max(Number.isInteger(q.limit) ? q.limit : 20, 1), 60);
    let names;
    try { await realDir(fs, dir); names = await fs.readdir(dir); }
    catch (e) { return { error: { code: e.code === "EACCES" || e.code === "EPERM" ? "store_permission_denied" : e.code === "ENOENT" ? "store_missing" : e.code === "UNSAFE_DIR" ? "store_unsafe" : "store_unreadable", errno: e.code ?? null } }; }
    const tasks = q.newsroomTaskId ? [safeName(q.newsroomTaskId)].filter(Boolean) : names.filter((n) => safeName(n));
    const out = []; let bytes = 0;
    for (const t of tasks.sort()) {
      try { await realDir(fs, path.join(dir, t)); } catch { continue; }
      for (const f of (await fs.readdir(path.join(dir, t)).catch(() => [])).filter((n) => n.endsWith(".json") && !n.startsWith(".")).sort()) {
        let raw; try { raw = await readRegular(fs, path.join(dir, t, f)); } catch (e) { out.push({ ref: `${t}/${f}`, integrity: e.code === "NOT_REGULAR" || e.code === "ELOOP" ? "not_regular" : e.code === "EACCES" ? "permission_denied" : "unreadable" }); continue; }
        let r; try { r = JSON.parse(raw); } catch { out.push({ ref: `${t}/${f}`, integrity: "unparsable" }); continue; }
        if (q.experimentId && r.experiment_id !== q.experimentId) continue; if (q.runId && r.run_id !== q.runId) continue;
        if (out.length >= limit || bytes + raw.length > MAX_READBACK_BYTES) return { count: out.length, truncated: true, records: out };
        bytes += raw.length; out.push({ ref: `${t}/${f.slice(0, -5)}`, integrity: verifyRecord(r), record: r });
      }
    }
    return { count: out.length, truncated: false, records: out };
  } catch (e) { return { error: { code: "adapter_error", errno: e?.code ?? null } }; }
}
