// ADR-0006 run-record recorder (P0 item 4). Own principal (nyxa-runrec), triggered by a path unit on the runner's spool.
// Moves run records written by the Codex runner into the store the release gate reads, content-addressed and write-once:
// file name == sha256 of the bytes, schema checked, never overwritten (O_EXCL), store not writable by the runner, the
// reviewing model, the mailbox worker or the implementer. Invalid records are quarantined, never ingested.
// Provenance: Claude Code, 2026-12-09.
import fs from "node:fs"; import path from "node:path"; import { createHash } from "node:crypto";
import { validBinding } from "./reviewBinding.mjs";
export const SPOOL = "/var/lib/nyxa-codex-spool/results/runs", STORE = "/var/lib/nyxa-status-ledger/runs";
// review-binding attestations (INV-MAILBOX-01): same pipeline, second kind. Written by the runner process only (never part of the model output), ingested content-addressed and write-once.
export const SPOOL_BIND = "/var/lib/nyxa-codex-spool/results/bindings", STORE_BIND = "/var/lib/nyxa-status-ledger/bindings";
const HEX64 = /^[0-9a-f]{64}$/, KEYS = ["schema", "subject", "commit", "vector", "runner", "review_message", "started_at", "finished_at", "exit_code"];
export function validRecord(name, bytes) {
  if (!/^[0-9a-f]{64}\.json$/.test(name) || createHash("sha256").update(bytes).digest("hex") !== name.slice(0, 64)) return "name_not_content_address";
  let r; try { r = JSON.parse(bytes.toString("utf8")); } catch { return "not_json"; }
  if (r?.schema !== "nyxa-test-run-v1" || !KEYS.every((k) => k in r) || !HEX64.test(r.vector) || !/^[0-9a-f]{40}$/.test(r.commit) || !/^m-[0-9a-f]{32}$/.test(r.review_message)) return "schema_invalid";
  return null;
}
/** uid of the runner account. results/ is writable for the group nyxamcp, which could swap a whole spool directory (Codex m-d879d0b1): only files the runner itself owns are evidence */
export const RUNNER = "nyxa-codex";
export function uidOf(name = RUNNER, file = "/etc/passwd") { const l = fs.readFileSync(file, "utf8").split("\n").filter((x) => x.startsWith(`${name}:`)); const u = l.length === 1 ? l[0].split(":")[2] : ""; if (!/^[1-9]\d*$/.test(u)) throw new Error("runner_account_unknown"); return Number(u); }
/** read through one descriptor: type, size and owner belong to the bytes that are read, a link is never followed */
function readOwned(p, owner) { let fd; try { fd = fs.openSync(p, fs.constants.O_RDONLY | fs.constants.O_NOFOLLOW | fs.constants.O_NONBLOCK); } catch (e) { return [null, e.code === "ELOOP" ? "not_regular_or_too_large" : "unreadable"]; }
  try { const st = fs.fstatSync(fd); if (!st.isFile() || st.size > 256 * 1024) return [null, "not_regular_or_too_large"]; if (st.uid !== owner) return [null, "not_written_by_runner"]; const b = fs.readFileSync(fd); return b.length > 256 * 1024 ? [null, "not_regular_or_too_large"] : [b, null]; } finally { fs.closeSync(fd); } }
export function ingest({ spool = SPOOL, store = STORE, valid = validRecord, owner = uidOf() } = {}) {
  const res = { ingested: [], rejected: [] }; let names = []; try { names = fs.readdirSync(spool); } catch { return res; }
  for (const n of names) {
    const [b, bad] = readOwned(path.join(spool, n), owner), why = bad ?? valid(n, b);
    if (why) { res.rejected.push([n, why]); continue; }
    const tmp = path.join(store, `.${n}.tmp-${process.pid}`);
    try { fs.writeFileSync(tmp, b, { mode: 0o444, flag: "wx" }); fs.linkSync(tmp, path.join(store, n)); res.ingested.push(n); }
    catch (e) { if (e.code === "EEXIST") res.ingested.push(n); else { res.rejected.push([n, e.code ?? "write_failed"]); continue; } }
    finally { fs.rmSync(tmp, { force: true }); }
  }
  return res;
}
export const ingestBindings = (o = {}) => ingest({ spool: SPOOL_BIND, store: STORE_BIND, valid: validBinding, ...o });
/** a directory the unit does not show must be an error, not "nothing to do" (31.12.: the bindings spool was never bound into the unit and ingest() stayed silent) */
export const missingDirs = (dirs = [SPOOL, SPOOL_BIND, STORE, STORE_BIND]) => dirs.filter((d) => { try { fs.readdirSync(d); return false; } catch { return true; } });
if (process.argv[1] && process.argv[1].endsWith("runRecorder.mjs")) { const missing = missingDirs();
  console.log(JSON.stringify({ runs: ingest(), bindings: ingestBindings(), missing })); if (missing.length) process.exitCode = 1; }
