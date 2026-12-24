// WP3a (ADR-0003): one append-only, hash-chained research store. Legacy append-only records (strategy digests,
// mailbox state chains, newsroom captures) are imported with their ORIGINAL hashes kept verbatim in `origin`,
// so historical evidence stays verifiable. Research/shadow only. Provenance: Claude Code, 2026-12-02.
import { createHash } from "node:crypto";
import fs from "node:fs";
const sha = (s) => createHash("sha256").update(s).digest("hex");
const stable = (v) => v === null || typeof v !== "object" ? JSON.stringify(v) : Array.isArray(v) ? `[${v.map(stable).join(",")}]`
  : `{${Object.keys(v).sort().map((k) => JSON.stringify(k) + ":" + stable(v[k])).join(",")}}`;
export const GENESIS = "0".repeat(64);
export const KINDS = Object.freeze(["episode", "decision", "outcome", "attribution", "candidate", "evaluation", "self_model", "legacy", "prediction", "prediction_score", "migration", "note", "relation", "axiom", "relevance_overlay"]);
const PERSONAL = /\b[\w.+-]+@[\w-]+\.[\w.]+\b|\b(?:\d{1,3}\.){3}\d{1,3}\b|(?:sk|pk|ghp|xox[bp])[-_][A-Za-z0-9]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY/;

export function entryHash(e) { return sha(stable({ seq: e.seq, prev: e.prev, kind: e.kind, body: e.body, provenance: e.provenance })); }
export function append(log, { kind, body, provenance }) {
  if (!KINDS.includes(kind)) throw Error(`kind_invalid:${kind}`);
  if (!provenance?.by || !provenance?.at) throw Error("provenance_required");
  if (PERSONAL.test(stable(body))) throw Error("sensitive_content_refused");
  const prev = log.length ? log.at(-1).hash : GENESIS;
  const e = { seq: log.length, prev, kind, body, provenance };
  return [...log, Object.freeze({ ...e, hash: entryHash(e) })];
}
export function verify(log) {
  let prev = GENESIS;
  for (const [i, e] of log.entries()) {
    if (e.seq !== i) return { ok: false, at: i, why: "seq" };
    if (e.prev !== prev) return { ok: false, at: i, why: "chain" };
    if (entryHash(e) !== e.hash) return { ok: false, at: i, why: "hash" };
    if (e.kind === "legacy" && e.body.origin?.verify && !e.body.origin.verified) return { ok: false, at: i, why: "legacy_unverified" };
    prev = e.hash;
  }
  return { ok: true, length: log.length, head: prev };
}
/** Import legacy records. `recompute(record)` must reproduce the record's own original digest; mismatch is refused. */
export function importLegacy(log, records, { source, digestField, recompute, by, at }) {
  let out = log;
  for (const r of records) {
    const original = r[digestField];
    const ok = typeof recompute === "function" ? recompute(r) === original : null;
    if (ok === false) throw Error(`legacy_digest_mismatch:${source}`);
    out = append(out, { kind: "legacy", body: { origin: { source, digestField, digest: original, verify: ok !== null, verified: ok === true }, record: r }, provenance: { by, at, importedFrom: source } });
  }
  return out;
}
export const select = (log, kind, pred = () => true) => log.filter((e) => e.kind === kind && pred(e.body));
export function save(file, log) { fs.writeFileSync(file, log.map((e) => JSON.stringify(e)).join("\n") + "\n"); }
export function load(file) { const t = fs.readFileSync(file, "utf8").trim(); const log = t ? t.split("\n").map((l) => JSON.parse(l)) : []; const v = verify(log); if (!v.ok) throw Error(`store_corrupt:${v.at}:${v.why}`); return log; }
