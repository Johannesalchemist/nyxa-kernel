#!/usr/bin/env node
// a01: the way the canonical test vector and the two ledger events of a reviewed commit reach the status ledger. Runs as root INSIDE the bundle's
// --apply, directly before the release gate. Usage: node recordEvidence.mjs <subject> <commit> <review message id> <vector file>
// The message id is a pointer, no evidence: everything that counts is read from the systems of record at their FIXED paths, as the gate does.
//  1. dry run: the whole gate decision is made on a chain in memory, with the packaged vector. If it is not PASS, nothing is written.
//  2. only then: vector (content-addressed, never replaced), IMPLEMENTED_TESTED, INDEPENDENTLY_VERIFIED through appendVerified, which checks again.
// The implementer is not named by the package: it is the sender of the review order, principal and channel as the mailbox derived them.
// Entries are evidence: a rollback of the package leaves them. A repeated call adds nothing. Provenance: Claude, 2027-01-01.
import fs from "node:fs"; import path from "node:path"; import { createHash } from "node:crypto";
import { loadLedger, releaseGate, appendVerified, diskSources, verifyReview, SOURCES } from "./evidenceVerifiers.mjs";
import { transition, stateOf } from "./statusLedger.mjs";
const fail = (code) => { const e = new Error(code); e.code = code; throw e; };
const sha = (b) => createHash("sha256").update(b).digest("hex");
/** a path only root can change: root-owned, not writable for others, no link */
function rootOnly(p, kind) { let st; try { st = fs.lstatSync(p); } catch (e) { if (e.code === "ENOENT") return false; throw e; }
  if (!(kind === "dir" ? st.isDirectory() : st.isFile()) || st.uid !== 0 || (st.mode & 0o022)) fail(`not_root_only:${p}`); return true; }
function placeVector(dir, name, bytes) {
  const p = path.join(dir, name), tmp = path.join(dir, `.${name}.tmp-${process.pid}`);
  if (rootOnly(p, "file")) { if (!fs.readFileSync(p).equals(bytes)) fail("vector_store_corrupt"); return false; }
  try { const fd = fs.openSync(tmp, "wx", 0o444); try { fs.writeSync(fd, bytes); fs.fsyncSync(fd); } finally { fs.closeSync(fd); } fs.linkSync(tmp, p); } finally { fs.rmSync(tmp, { force: true }); }
  return true; }
export async function recordEvidence({ subject, commit, review, vector }, src = SOURCES) {
  for (const d of [path.dirname(src.ledger), src.vectors]) if (!rootOnly(d, "dir")) fail(`missing:${d}`);
  rootOnly(src.ledger, "file");
  const disk = diskSources(src), V = sha(vector), id = { subject, commit }, chain = loadLedger(src.ledger);
  if (["INDEPENDENTLY_VERIFIED", "PRODUCTION_VALIDATED"].includes(stateOf(chain, subject, commit))) { const g = await releaseGate(chain, id, disk); if (!g.ok) fail(g.why); return { recorded: [], vector: V, already: true }; }
  const dry = { ...disk, fetchVector: async (h) => (h === V ? vector : null) };
  const r = await verifyReview({ review_message: review, open_high: 0 }, subject, commit, dry, V); if (!r.ok) fail(r.why);
  const { from, channel } = (await disk.fetchMessage(review)).message; let exp; try { exp = JSON.parse(vector.toString("utf8")).expected; } catch { fail("test_vector_invalid"); }
  const steps = [{ ...id, to: "IMPLEMENTED_TESTED", actor: from, channel, evidence: { test_vector_sha256: V, tests_passed: exp?.pass, tests_failed: exp?.fail } },
    { ...id, to: "INDEPENDENTLY_VERIFIED", actor: r.reviewer, channel: r.channel, evidence: { review_message: review, snapshot_commit: commit, open_high: 0 } }];
  // an interrupted earlier call may have left the first event: the same claim is not repeated
  const last = chain.filter((e) => e.subject === subject && e.commit === commit).pop(), same = last?.to === steps[0].to && last.actor === from && last.channel === channel && JSON.stringify(last.evidence) === JSON.stringify(steps[0].evidence);
  const todo = same ? steps.slice(1) : steps, g = await releaseGate(todo.reduce(transition, chain), id, dry); if (!g.ok) fail(g.why);
  placeVector(src.vectors, `${V}.json`, vector);
  for (const s of todo) await appendVerified(src.ledger, s, disk);
  return { recorded: todo.map((s) => s.to), vector: V };
}
if (process.argv[1] && process.argv[1].endsWith("recordEvidence.mjs")) { const [subject, commit, review, file] = process.argv.slice(2);
  let r; try { r = { ok: true, ...(await recordEvidence({ subject, commit, review, vector: fs.readFileSync(file) })) }; } catch (e) { r = { ok: false, why: e.code ?? "evidence_invalid" }; }
  process.stdout.write(JSON.stringify({ evidence: r.ok ? "RECORDED" : "REFUSED", subject, commit, review, ...r }) + "\n"); process.exit(r.ok ? 0 : 1); }
