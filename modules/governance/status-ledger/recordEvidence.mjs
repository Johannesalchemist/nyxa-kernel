#!/usr/bin/env node
// a01: the way the canonical test vector and the two ledger events of a reviewed commit reach the status ledger. Runs as root INSIDE the bundle's
// --apply, directly before the release gate. Usage: node recordEvidence.mjs <subject> <commit> <review message id> <vector file>
// The message id is a pointer, no evidence: everything that counts is read from the systems of record at their FIXED paths, as the gate does.
//  1. under the ledger lock, in memory: both events are verified and the whole gate decision is made with the packaged vector. Not PASS = nothing is written.
//  2. still under the lock: vector (content-addressed, never replaced), then both events with ONE write.
// Implementer: declared per subject here, in the reviewed commit, and the review order must come from exactly this principal (Codex m-08405ab5 HIGH).
// Limit: no system of record authenticates who wrote a commit (commits are unsigned); the declaration is a statement the reviewer and the owner approve.
// Entries are evidence: a rollback of the package leaves them. A repeated call adds nothing. Provenance: Claude, 2027-01-01.
import fs from "node:fs"; import path from "node:path"; import { createHash } from "node:crypto";
import { loadLedger, releaseGate, withLedgerLock, nextVerified, diskSources, verifyReview, SOURCES } from "./evidenceVerifiers.mjs";
import { stateOf } from "./statusLedger.mjs";
export const IMPLEMENTERS = Object.freeze({ H6: "claude" });   // a subject without an entry cannot be recorded
const fail = (code) => { const e = new Error(code); e.code = code; throw e; };
const syncDir = (d) => { const fd = fs.openSync(d, "r"); try { fs.fsyncSync(fd); } finally { fs.closeSync(fd); } };
const sha = (b) => createHash("sha256").update(b).digest("hex");
/** a path only root can change: root-owned, not writable for others, no link */
function rootOnly(p, kind) { let st; try { st = fs.lstatSync(p); } catch (e) { if (e.code === "ENOENT") return false; throw e; }
  if (!(kind === "dir" ? st.isDirectory() : st.isFile()) || st.uid !== 0 || (st.mode & 0o022)) fail(`not_root_only:${p}`); return true; }
function placeVector(dir, name, bytes) {
  const p = path.join(dir, name), tmp = path.join(dir, `.${name}.tmp-${process.pid}`);
  if (rootOnly(p, "file")) { if (!fs.readFileSync(p).equals(bytes)) fail("vector_store_corrupt"); return; }
  const fd = fs.openSync(tmp, "wx", 0o444);   // a file that is already there is not ours: error, and it stays
  try { try { fs.writeFileSync(fd, bytes); fs.fsyncSync(fd); } finally { fs.closeSync(fd); } if (!fs.readFileSync(tmp).equals(bytes)) fail("vector_write_incomplete"); fs.linkSync(tmp, p); } finally { fs.rmSync(tmp, { force: true }); }
  syncDir(dir);
}
export async function recordEvidence({ subject, commit, review, vector }, src = SOURCES) {
  const L = path.dirname(src.ledger); for (const d of [path.dirname(L), L, src.vectors]) if (!rootOnly(d, "dir")) fail(`missing:${d}`);
  const implementer = Object.hasOwn(IMPLEMENTERS, subject) ? IMPLEMENTERS[subject] : fail("implementer_not_declared_for_subject");
  return withLedgerLock(src.ledger, async () => {
    rootOnly(src.ledger, "file");
    // the review is read once: every check below sees the same message
    const d0 = diskSources(src), m0 = await d0.fetchMessage(review).catch(() => fail("review_unreachable")), disk = { ...d0, fetchMessage: async (x) => (x === review ? m0 : d0.fetchMessage(x)) };
    const V = sha(vector), id = { subject, commit }, chain = loadLedger(src.ledger), mine = chain.filter((e) => e.subject === subject && e.commit === commit), dry = { ...disk, fetchVector: async (h) => (h === V ? vector : null) };
    // review and implementer are checked on every path, also for a commit that is recorded already (Codex m-cbbaaea7 HIGH)
    const r = await verifyReview({ review_message: review, open_high: 0 }, subject, commit, dry, V); if (!r.ok) fail(r.why);
    const { from, channel } = m0.message; if (from !== implementer) fail("review_not_ordered_by_implementer");
    const tested = mine.filter((e) => e.to === "IMPLEMENTED_TESTED"); if (tested.some((e) => e.actor !== from || e.channel !== channel)) fail("recorded_for_other_implementer");
    if (["INDEPENDENTLY_VERIFIED", "PRODUCTION_VALIDATED"].includes(stateOf(chain, subject, commit))) {
      const iv = mine.filter((e) => e.to === "INDEPENDENTLY_VERIFIED").pop();
      if (tested.at(-1)?.evidence.test_vector_sha256 !== V || iv?.evidence.review_message !== review) fail("recorded_for_other_evidence");
      const g = await releaseGate(chain, id, disk); if (!g.ok) fail(g.why); return { recorded: [], vector: V, already: true }; }
    let exp; try { exp = JSON.parse(vector.toString("utf8")).expected; } catch { fail("test_vector_invalid"); }
    const steps = [{ ...id, to: "IMPLEMENTED_TESTED", actor: from, channel, evidence: { test_vector_sha256: V, tests_passed: exp?.pass, tests_failed: exp?.fail } },
      { ...id, to: "INDEPENDENTLY_VERIFIED", actor: r.reviewer, channel: r.channel, evidence: { review_message: review, snapshot_commit: commit, open_high: 0 } }];
    // a power loss may have left only the first event: the same claim is not repeated
    const last = mine.at(-1), same = last?.to === steps[0].to && last.actor === from && last.channel === channel && JSON.stringify(last.evidence) === JSON.stringify(steps[0].evidence), todo = same ? steps.slice(1) : steps;
    let next = chain; for (const s of todo) next = await nextVerified(next, s, dry);
    const g = await releaseGate(next, id, dry); if (!g.ok) fail(g.why);
    placeVector(src.vectors, `${V}.json`, vector);
    const fd = fs.openSync(src.ledger, "a", 0o640); try { fs.writeFileSync(fd, next.slice(chain.length).map((e) => JSON.stringify(e) + "\n").join("")); fs.fsyncSync(fd); } finally { fs.closeSync(fd); } syncDir(L);
    return { recorded: todo.map((s) => s.to), vector: V };
  });
}
if (process.argv[1] && process.argv[1].endsWith("recordEvidence.mjs")) { const [subject, commit, review, file] = process.argv.slice(2);
  let r; try { r = { ok: true, ...(await recordEvidence({ subject, commit, review, vector: fs.readFileSync(file) })) }; } catch (e) { r = { ok: false, why: e.code ?? "evidence_invalid" }; }
  process.stdout.write(JSON.stringify({ evidence: r.ok ? "RECORDED" : "REFUSED", subject, commit, review, ...r }) + "\n"); process.exit(r.ok ? 0 : 1); }
