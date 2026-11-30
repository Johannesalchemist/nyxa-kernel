// Newsroom Evidence Store (runtime module, deployed as dist/toolbox/newsroomEvidenceStoreV1.js).
// The runtime captures every model contribution of nyxa_newsroom_consult BEFORE the result goes back to the caller:
// one immutable record per (newsroom task_id, participant) in a dedicated store shared by all runtime channels.
//  - atomic + durable: write tmp (O_EXCL) -> fsync -> link() to the final name (never overwrites) -> fsync dir
//  - idempotent / replay-safe: an existing record with the same record_sha256 is "duplicate"; a different one is "conflict"
//  - no truncation: a record over MAX_RECORD_BYTES is NOT stored and is reported as failed ("too_large")
//  - nothing is promoted to fact: the record states what the provider returned, srm_tag MODEL_OUTPUT for the content
// The audit receives only metadata, hashes and references (see auditObservations).
import { createHash, randomBytes } from "node:crypto";
import * as fsp from "node:fs/promises";
import { constants as C } from "node:fs";
import path from "node:path";
export const SCHEMA = "nyxa-newsroom-raw-v1";
export const MAX_RECORD_BYTES = 1_000_000;
const sha = (s) => createHash("sha256").update(s).digest("hex");
const canonical = (v) => Array.isArray(v) ? `[${v.map(canonical).join(",")}]`
  : v && typeof v === "object" ? `{${Object.keys(v).sort().map((k) => JSON.stringify(k) + ":" + canonical(v[k])).join(",")}}` : JSON.stringify(v ?? null);
const SAFE = /^[A-Za-z0-9._:@+-]{1,128}$/;
const safeName = (v) => (typeof v === "string" && SAFE.test(v) && v !== "." && v !== ".." ? v : null);
const str = (v, n = 200) => (typeof v === "string" ? v.slice(0, n) : null);

export function buildRecord(c, ctx) {
  const output = typeof c.output === "string" ? c.output : null;
  const body = { schema: SCHEMA, srm_tag_of_content: "MODEL_OUTPUT",
    experiment_id: str(ctx.provenance?.taskId), run_id: str(ctx.provenance?.runId), newsroom_task_id: str(ctx.result?.task_id),
    participant: str(c.participant, 32), provider: str(c.provider ?? c.transport, 64), requested_model: str(c.requested_model), actual_model: str(c.actual_model),
    request_id: str(c.request_id), input_sha256: sha(String(ctx.input?.prompt ?? "")), output_sha256: output === null ? null : sha(output),
    provider_output_sha256: str(c.output_sha256, 64), started_at: str(c.started_at, 40), completed_at: str(c.completed_at, 40), status: str(c.status, 32),
    error_code: str(c.error_code, 100), output,
    governance: { action: "nyxa_newsroom_consult", proposal_sha256: sha(canonical(ctx.proposal ?? {})), gamma_outcome: str(ctx.decision?.outcome, 16) ?? "ALLOW",
      gamma_domain: str(ctx.decision?.domain, 16), gamma_reason: str(ctx.decision?.reason, 100) },
    caller: { declared_actor: str(ctx.proposal?.actor, 64), requesting_identity: str(ctx.provenance?.requestingIdentity, 64), channel: str(ctx.channel, 64),
      authenticated: false, note: "actor is declared by the proposal; channel = runtime data dir of the serving process" },
    captured_at: ctx.now };
  return { ...body, record_sha256: sha(canonical(body)) };
}
export function verifyRecord(r) {
  if (!r || r.schema !== SCHEMA) return "schema";
  const { record_sha256, ...body } = r;
  if (sha(canonical(body)) !== record_sha256) return "record_hash";
  if (r.output !== null && sha(r.output) !== r.output_sha256) return "output_hash";
  if (r.output !== null && r.provider_output_sha256 && r.provider_output_sha256 !== r.output_sha256) return "provider_hash_mismatch";
  return "ok";
}
async function persistOne(dir, rec, fs) {
  const task = safeName(rec.newsroom_task_id), part = safeName(rec.participant);
  if (!task || !part) return { persisted: false, error: "invalid_identifier" };
  const data = Buffer.from(JSON.stringify(rec) + "\n", "utf8");
  if (data.length > MAX_RECORD_BYTES) return { persisted: false, error: "too_large", bytes: data.length };
  const tdir = path.join(dir, task); const final = path.join(tdir, `${part}.json`); const tmp = path.join(tdir, `.tmp-${part}-${randomBytes(6).toString("hex")}`);
  try {
    await fs.mkdir(tdir, { recursive: false, mode: 0o750 }).catch((e) => { if (e.code !== "EEXIST") throw e; });
    const fh = await fs.open(tmp, C.O_WRONLY | C.O_CREAT | C.O_EXCL, 0o440);
    try { await fh.writeFile(data); await fh.sync(); } finally { await fh.close(); }
    try { await fs.link(tmp, final); }
    catch (e) {
      if (e.code !== "EEXIST") throw e;
      const prev = JSON.parse(await fs.readFile(final, "utf8"));
      return { persisted: prev.record_sha256 === rec.record_sha256, duplicate: true, conflict: prev.record_sha256 !== rec.record_sha256, ref: `${task}/${part}` };
    } finally { await fs.unlink(tmp).catch(() => undefined); }
    const dh = await fs.open(tdir, C.O_RDONLY); try { await dh.sync(); } finally { await dh.close(); }
    return { persisted: true, ref: `${task}/${part}` };
  } catch (e) { return { persisted: false, error: `io:${e.code ?? "error"}` }; }
}
/** Never throws. Returns {status: "complete"|"incomplete", records:[...]} for the caller and the audit. */
export async function persistNewsroomEvidence(result, input, proposal, decision, opts = {}) {
  const fs = opts.fs ?? fsp; const dir = opts.dir; const now = opts.now ?? new Date().toISOString();
  try {
    const cs = (Array.isArray(result?.contributions) ? result.contributions : []).filter((c) => c && typeof c === "object").slice(0, 5);
    if (!dir) return { status: "incomplete", reason: "store_not_configured", records: [] };
    const out = [];
    for (const c of cs) {
      const rec = buildRecord(c, { result, input, proposal, decision, provenance: proposal?.provenance, channel: opts.channel, now });
      out.push({ participant: rec.participant, status: rec.status, request_id: rec.request_id, actual_model: rec.actual_model, output_sha256: rec.output_sha256,
        record_sha256: rec.record_sha256, ...(await persistOne(dir, rec, fs)) });
    }
    // provenance completeness: an "ok" contribution without request_id / actual_model / output hash is stored but NOT complete
    for (const r of out) if (r.status === "ok" && (!r.request_id || !r.actual_model || !r.output_sha256)) r.provenance_incomplete = true;
    const complete = out.length > 0 && out.every((r) => r.persisted && !r.conflict && !r.provenance_incomplete);
    return { status: complete ? "complete" : "incomplete", records: out };
  } catch { return { status: "incomplete", reason: "internal", records: [] }; }
}
/** Audit observations: metadata, hashes and references only (never output or prompt). */
export function auditObservations(result, persistence, proposal) {
  const id = (v) => (typeof v === "string" && /^[A-Za-z0-9._:\/@+-]{1,64}$/.test(v) ? v : "-");
  return [`newsroom task_id=${id(result?.task_id)} experiment=${id(proposal?.provenance?.taskId)} run=${id(proposal?.provenance?.runId)} evidence=${persistence.status}`,
    ...persistence.records.map((r) => `participant=${id(r.participant)} status=${id(r.status)} model=${id(r.actual_model)} request_id=${id(r.request_id)} output_sha256=${r.output_sha256 ?? "-"} record_sha256=${r.record_sha256} ref=${r.ref ?? "-"} persisted=${r.persisted}${r.error ? " error=" + id(r.error) : ""}${r.conflict ? " CONFLICT" : ""}`)];
}
/** Read-back for the experimenter: verifies every record; returns at most `limit` records. */
export async function readNewsroomEvidence(dir, query, opts = {}) {
  const fs = opts.fs ?? fsp; const q = query ?? {};
  if (typeof q !== "object" || Array.isArray(q) || Object.keys(q).some((k) => !["newsroomTaskId", "experimentId", "runId", "limit"].includes(k))) throw Error("query_invalid");
  const limit = Math.min(Math.max(Number.isInteger(q.limit) ? q.limit : 20, 1), 60);
  let tasks = q.newsroomTaskId ? [safeName(q.newsroomTaskId)].filter(Boolean) : (await fs.readdir(dir).catch(() => [])).filter((n) => safeName(n));
  const out = [];
  for (const t of tasks.sort()) {
    for (const f of (await fs.readdir(path.join(dir, t)).catch(() => [])).filter((n) => n.endsWith(".json") && !n.startsWith(".")).sort()) {
      let r; try { r = JSON.parse(await fs.readFile(path.join(dir, t, f), "utf8")); } catch { out.push({ ref: `${t}/${f}`, integrity: "unreadable" }); continue; }
      if (q.experimentId && r.experiment_id !== q.experimentId) continue; if (q.runId && r.run_id !== q.runId) continue;
      out.push({ ref: `${t}/${f.slice(0, -5)}`, integrity: verifyRecord(r), record: r }); if (out.length >= limit) return { count: out.length, truncated: true, records: out };
    }
  }
  return { count: out.length, truncated: false, records: out };
}
