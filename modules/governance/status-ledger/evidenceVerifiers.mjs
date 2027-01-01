// ADR-0006, Codex m-4a4e8a1f + m-c7119c0d HIGH: ledger entries are CLAIMS. Nothing is released on a claim: the release gate reads
// every piece of evidence itself, from its system of record, in that record's real format, and compares it with the ledger.
//   review_message -> agent mailbox on disk, loaded through agentMailboxV1.loadMessage (hash chain + state machine verified):
//                     request to the reviewer, a COMPLETED event BY the reviewer on the reviewer's channel, whose result names the
//                     exact commit and states an explicit `open_high: 0`.
//   receipt_id     -> admin executor receipt file (root-owned dir): grant_id bound, `--verify` step rc 0, its stdout_sha256.
// The CLI (releaseGate.mjs) has fixed source paths: a caller cannot hand it evidence. Lessons: docs/lessons (L-EVIDENCE).
// Provenance: Claude Code, 2026-12-09.
import fs from "node:fs"; import path from "node:path"; import { createHash } from "node:crypto";
import { verifyChain, stateOf, transition, STATES } from "./statusLedger.mjs";
import { loadMessage } from "../../integration/agent-mailbox/agentMailboxV1.mjs";
import { resultConfirmsBinding, fileBindingFetcher } from "../../integration/mailbox-worker/reviewBinding.mjs";
export const REVIEWERS = Object.freeze({ codex: "data-codex-worker" });   // principal -> the only channel it may complete reviews on
export const SOURCES = Object.freeze({ mailbox: "/var/lib/nyxa-agent-mailbox", receipts: "/var/lib/nyxa-admin/receipts", bundles: "/var/lib/nyxa-admin/bundles", ledger: "/var/lib/nyxa-status-ledger/ledger.jsonl", vectors: "/var/lib/nyxa-status-ledger/vectors", runs: "/var/lib/nyxa-status-ledger/runs", bindings: "/var/lib/nyxa-status-ledger/bindings" });
// 31d2d85 (parser): subjects are a closed alphabet; anything else is refused instead of being stripped or used as a pattern
export const RECORDER = "nyxa-runrec";
const uidOf = (name) => { try { const l = fs.readFileSync("/etc/passwd", "utf8").split("\n").find((x) => x.split(":")[0] === name); return l ? Number(l.split(":")[2]) : -1; } catch { return -1; } };
export const SUBJECT_RE = /^[A-Za-z0-9._-]{1,64}$/;
const reEsc = (x) => x.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const HEX64 = /^[0-9a-f]{64}$/, HEX40 = /^[0-9a-f]{40}$/;
const sha256 = (b) => createHash("sha256").update(b).digest("hex");
const no = (why) => ({ ok: false, why });
/** Review protocol (m-b8614b8e HIGH): the REQUEST names one subject and the commit; the reviewer's verdict is exactly one line
 *    open_high[<subject>]: <N> for commit <40-hex>
 * A verdict for another subject, another commit, or a loose `open_high` anywhere in prose never counts. */
// 6295076 HIGH 1: the request names the CANONICAL test vector document (by its own hash, at SOURCES.vectors), which binds the
// test files and the command; the reviewer runs exactly that document, never a test file the implementer picked.
export const reviewRequestLines = (subject, commit, vector) => `review_subject: ${subject}\ncommit: ${commit}\ntest_vector: ${vector}`;
export function openHighOf(text, subject, commit) {
  if (!SUBJECT_RE.test(subject ?? "") || !HEX40.test(commit ?? "")) return null;
  const re = new RegExp(`^\\s*open_high\\[${reEsc(subject)}\\]:\\s*(\\d+) for commit ${commit}\\s*$`, "gm");
  const m = [...String(text).matchAll(re)]; return m.length === 1 ? Number(m[0][1]) : null;
}
/** 31d2d85 HIGH (ADR-0006): the reviewer RAN the tests. Exactly one line (f523161 HIGH: vector and run record are separate fields)
 *    tests[<subject>]: vector <vector sha256> run <run-record sha256> pass <N> fail <F> for commit <40-hex>
 * A reviewer without authorized test access writes `tests[<subject>]: UNVERIFIABLE ...`, which never matches. */
export function testsOf(text, subject, commit) {
  if (!SUBJECT_RE.test(subject ?? "") || !HEX40.test(commit ?? "")) return null;
  const re = new RegExp(`^\\s*tests\\[${reEsc(subject)}\\]:\\s*vector ([0-9a-f]{64}) run ([0-9a-f]{64}) pass (\\d+) fail (\\d+) for commit ${commit}\\s*$`, "gm");
  const m = [...String(text).matchAll(re)]; return m.length === 1 ? { vector: m[0][1], run: m[0][2], pass: Number(m[0][3]), fail: Number(m[0][4]) } : null;
}
/** Deployed-payload manifest: sha256 over `sha256sum`-format lines "<hash>  <path>\n" in the given order (paths relative to /). */
export const deployManifest = (entries) => sha256(entries.map(([p, h]) => `${h}  ${p}\n`).join(""));
/** Real-format fetchers over the systems of record. */
export function diskSources({ mailbox = SOURCES.mailbox, receipts = SOURCES.receipts, bundles = SOURCES.bundles, vectors = SOURCES.vectors, runs = SOURCES.runs, bindings = SOURCES.bindings } = {}) {
  const rootFile = (p) => { try { const st = fs.lstatSync(p); return st.isFile() && st.uid === 0 ? fs.readFileSync(p) : null; } catch { return null; } };
  // P0 item 4: run records are written once by the recorder principal (nyxa-runrec) into a store only it can write;
  // the file must be read-only, owned by the store's owner, and that owner must be the recorder (resolved from /etc/passwd)
  const recorderFile = (dir, n) => { try { const d = fs.lstatSync(dir), st = fs.lstatSync(path.join(dir, n));
    if (!d.isDirectory() || (d.mode & 0o022) || d.uid !== uidOf(RECORDER)) return null;
    return st.isFile() && st.uid === d.uid && !(st.mode & 0o222) ? fs.readFileSync(path.join(dir, n)) : null; } catch { return null; } };
  const rootMtime = (p) => { try { const st = fs.lstatSync(p); return st.isFile() && st.uid === 0 ? st.mtimeMs : null; } catch { return null; } };
  return {
    fetchMessage: (id) => loadMessage(mailbox, id),
    /** review-binding attestations from the recorder-owned store (same ownership rules as the run records); [] when the store is absent/untrusted */
    fetchBinding: fileBindingFetcher(bindings, (n) => recorderFile(bindings, n)),
    /** all receipts of this grant (applied AND later denials of the same grant); the verifier picks, never "first file wins" */
    fetchReceipts: async (grant) => {
      if (!/^[0-9a-f-]{36}$/.test(grant ?? "")) return [];
      return fs.readdirSync(receipts).filter((n) => n.includes(`-${grant}-`) && !n.includes("-started-") && n.endsWith(".json"))
        .map((n) => { const p = path.join(receipts, n), b = rootFile(p); if (!b) return null;
          // 6295076 HIGH 3: completion time is measured by the GATE (mtime of the root-owned receipt, written after --verify ran),
          // never taken from the receipt's content; any `completed_ms` field in the JSON is overwritten
          try { return { ...JSON.parse(b.toString("utf8")), completed_ms: rootMtime(p) }; } catch { return null; } }).filter(Boolean);
    },
    fetchBundle: async (sha) => (HEX64.test(sha ?? "") ? rootFile(path.join(bundles, `${sha}.sh`)) : null),
    /** f523161 HIGH: the GATE measures deployed files itself (root-owned, absolute system paths, no traversal) */
    fetchDeployed: async (p) => (/^(opt|etc|usr|var)\/[A-Za-z0-9._@\/-]{1,300}$/.test(p ?? "") && !p.split("/").includes("..") ? rootFile("/" + p) : null),
    fetchVector: async (sha) => (HEX64.test(sha ?? "") ? rootFile(path.join(vectors, `${sha}.json`)) : null),
    /** 6295076 HIGH 2: run records persisted by the root-run test runner, addressed by their own hash */
    fetchRun: async (sha) => (HEX64.test(sha ?? "") ? recorderFile(runs, `${sha}.json`) : null),
  };
}
export async function verifyReview(ev, subject, commit, { fetchMessage, fetchBinding }, vector) {
  let m; try { m = await fetchMessage(ev.review_message); } catch { return no("review_unreachable"); }
  if (!m?.message || m.message.id !== ev.review_message) return no("review_not_found");
  const reviewer = m.message.to;
  if (!REVIEWERS[reviewer]) return no("review_not_from_independent_reviewer");
  if (m.message.kind !== "request" || m.message.from === reviewer) return no("review_request_invalid");
  // m-5344f3e5 HIGH: exactly one standalone line of each, compared literally; prose, suffixes or conflicting lines never match
  const body = String(m.message.body ?? "");
  const subs = [...body.matchAll(/^review_subject:(.*)$/gm)].map((x) => x[1]), coms = [...body.matchAll(/^commit:(.*)$/gm)].map((x) => x[1]);
  if (subs.length !== 1 || coms.length !== 1 || subs[0] !== ` ${subject}` || coms[0] !== ` ${commit}`) return no("review_request_not_for_subject_and_commit");
  const vs = [...body.matchAll(/^test_vector:(.*)$/gm)].map((x) => x[1]);
  if (!HEX64.test(vector ?? "") || vs.length !== 1 || vs[0] !== ` ${vector}`) return no("review_request_not_for_canonical_vector");
  if (m.state !== "COMPLETED" && m.state !== "VERIFIED") return no(`review_state:${m.state}`);
  const done = m.events.filter((e) => e.state === "COMPLETED").pop();
  if (!done || done.by !== reviewer || done.channel !== REVIEWERS[reviewer]) return no("review_not_completed_by_reviewer");
  const text = String(done.result ?? "");
  if (/BLOCKED_STALE_SNAPSHOT/.test(text)) return no("review_on_stale_snapshot");
  const bound = await resultConfirmsBinding(body, text, { fetchBinding, messageId: ev.review_message }); if (!bound.ok) return no(bound.why);   // content-bound orders need the runner's confirmation line (INV-MAILBOX-01)
  // Codex m-ce4d5d8d HIGH: without snapshot_files_sha256 nothing attests the verdict, the worker alone could have written it. A release needs the attested form.
  if (bound.bound !== true || bound.attested !== true) return no("review_order_not_content_bound");
  const high = openHighOf(text, subject, commit); if (high === null) return no("review_without_subject_verdict");
  if (high !== 0) return no(`review_open_high:${high}`);
  if (ev.open_high !== high) return no("ledger_claim_differs_from_review");
  return { ok: true, reviewer, channel: done.channel, text };
}
/** Test vector at its system of record (root-owned, addressed by its own hash), bound to subject+commit, green. */
export async function verifyVector(sha, subject, commit, { fetchVector }) {
  let b; try { b = await fetchVector?.(sha); } catch { b = null; }
  if (!b || sha256(b) !== sha) return no("test_vector_not_found");
  let v; try { v = JSON.parse(b.toString("utf8")); } catch { return no("test_vector_invalid"); }
  if (v?.schema !== "nyxa-shared-test-vector-v1" || v.subject !== subject || v.commit !== commit) return no("test_vector_not_bound_to_subject_commit");
  const e = v.expected ?? {}; if (!(Number.isInteger(e.pass) && e.pass > 0 && e.fail === 0)) return no("test_vector_not_green");
  return { ok: true, vector: v };
}
async function verifyOneReceipt(ev, bundleSubject, commit, { fetchReceipts, fetchBundle }) {
  if (ev.receipt_id !== ev.grant_id) return no("receipt_grant_mismatch");
  let all; try { all = await fetchReceipts(ev.grant_id); } catch { return no("receipt_unreachable"); }
  // m-b8614b8e: a later denial with the same grant is ignored; only receipts of THIS bundle that applied count
  const ok = (all ?? []).filter((r) => r?.schema === "nyxa-admin-receipt-v1" && r.grant_id === ev.grant_id && r.bundle_sha256 === ev.bundle_sha256 && r.result?.ok === true);
  if (ok.length === 0) return no("receipt_not_found");
  if (ok.length > 1) return no("receipt_ambiguous");
  const steps = ok[0].result.steps ?? [];
  if (!steps.some((s) => s.mode === "--apply" && s.rc === 0)) return no("receipt_not_applied");
  const v = steps.find((s) => s.mode === "--verify");
  if (!v || v.rc !== 0) return no("receipt_verify_failed");
  if (v.stdout_sha256 !== ev.verify_stdout_sha256) return no("receipt_verify_hash_mismatch");
  // the deployed artifact itself must be bound to this subject and commit
  let b; try { b = await fetchBundle(ev.bundle_sha256); } catch { b = null; }
  if (!b || createHash("sha256").update(b).digest("hex") !== ev.bundle_sha256) return no("bundle_not_found");
  if (bundleIdentity(b) === null) return no("bundle_identity_invalid");
  const id = bundleIdentity(b); if (id.subject !== bundleSubject || id.commit !== commit) return no("bundle_not_bound_to_subject_commit");
  if (!Number.isFinite(ok[0].completed_ms)) return no("receipt_completion_time_unknown");
  return { ok: true, completed_ms: ok[0].completed_ms };
}
const lineOnce = (text, re) => { const m = [...String(text).matchAll(re)]; return m.length === 1 ? m[0] : null; };
/** Live-effect probers: subject -> the worker principal and channel whose COMPLETED mailbox event is the observed behaviour.
 * A subject without a defined prober can never reach PRODUCTION_VALIDATED (fail closed). Not caller-supplied: fixed here. */
// P0 item 5: the prober is its own principal on its own runtime channel (never the implementer "claude" nor the reviewer "codex");
// its probes are deterministic code (modules/integration/mailbox-worker/effectProber.mjs CONTRACTS), no model.
export const PROBERS = Object.freeze({ H6: Object.freeze({ principal: "prober", channel: "data-prober" }) });
/** f523161 HIGH (ADR-0006): nothing a bundle prints is a measurement. PRODUCTION_VALIDATED needs
 *  (1) the applied+verified receipt of THIS bundle (binding only),
 *  (2) the GATE's own measurement of every deployed file listed in the independently tested vector (bytes on disk == tested bytes),
 *  (3) a live probe observed in the mailbox (a system of record with server-derived identities): a request
 *      `probe_subject: <S>` / `commit: <C>` to the subject's prober, COMPLETED by that prober on its channel AFTER the receipt,
 *      with exactly one result line `probe[<S>]: PASS for commit <C>`. */
export async function verifyReceipt(ev, subject, commit, fetchers, vector, probers = PROBERS) {
  const a = await verifyOneReceipt(ev, subject, commit, fetchers); if (!a.ok) return a;
  const dep = vector?.deployed;
  if (!Array.isArray(dep) || dep.length === 0 || deployManifest(dep) !== vector.deploy_manifest_sha256) return no("vector_without_deployed_manifest");
  for (const [p, h] of dep) { let b; try { b = await fetchers.fetchDeployed?.(p); } catch { b = null; }
    if (!b || sha256(b) !== h) return no("deployed_payload_differs_from_tested_commit"); }
  const pr = probers[subject]; if (!pr) return no("effect_probe_not_defined_for_subject");
  let m; try { m = await fetchers.fetchMessage(ev.effect_probe_message); } catch { return no("effect_probe_unreachable"); }
  if (!m?.message || m.message.id !== ev.effect_probe_message || m.message.kind !== "request" || m.message.to !== pr.principal) return no("effect_probe_invalid");
  const body = String(m.message.body ?? "");
  // 6295076 HIGH 3: the probe names THIS receipt and THIS bundle, and is REQUESTED (not only completed) after deployment completed
  const rl = [...body.matchAll(/^receipt:(.*)$/gm)].map((x) => x[1]), bl = [...body.matchAll(/^bundle:(.*)$/gm)].map((x) => x[1]);
  if (rl.length !== 1 || bl.length !== 1 || rl[0] !== ` ${ev.grant_id}` || bl[0] !== ` ${ev.bundle_sha256}`) return no("effect_probe_not_bound_to_receipt");
  const tv = [...body.matchAll(/^test_vector:(.*)$/gm)].map((x) => x[1]);
  if (tv.length !== 1 || !HEX64.test(vector?.__sha256 ?? "") || tv[0] !== ` ${vector.__sha256}`) return no("effect_probe_not_bound_to_vector");
  const sent = Date.parse((m.events ?? [])[0]?.at);
  if (!(sent > a.completed_ms)) return no("effect_probe_before_deployment");
  const ps = [...body.matchAll(/^probe_subject:(.*)$/gm)].map((x) => x[1]), cs = [...body.matchAll(/^commit:(.*)$/gm)].map((x) => x[1]);
  if (ps.length !== 1 || cs.length !== 1 || ps[0] !== ` ${subject}` || cs[0] !== ` ${commit}`) return no("effect_probe_not_for_subject_and_commit");
  const done = (m.events ?? []).filter((e) => e.state === "COMPLETED").pop();
  if (!done || done.by !== pr.principal || done.channel !== pr.channel) return no("effect_probe_not_completed_by_prober");
  if (!(Date.parse(done.at) > a.completed_ms)) return no("effect_probe_before_deployment");
  if (!lineOnce(done.result ?? "", new RegExp(`^probe\\[${reEsc(subject)}\\]: PASS for commit ${commit}$`, "gm"))) return no("effect_probe_not_passed");
  return { ok: true };
}
/** m-5344f3e5 HIGH: deployment identity = a FIXED header at the very start of the hashed bundle, made read-only before any other
 * line runs; any other SUBJECT=/COMMIT= assignment or declaration anywhere in the file makes the identity invalid. */
export const IDENTITY_HEADER = (subject, commit) => `#!/bin/bash\n# NYXA-DEPLOY-IDENTITY v1\nreadonly SUBJECT=${subject} COMMIT=${commit}\n`;
export function bundleIdentity(buf) {
  const t = Buffer.isBuffer(buf) ? buf.toString("utf8") : String(buf);
  const m = /^#!\/bin\/bash\n# NYXA-DEPLOY-IDENTITY v1\nreadonly SUBJECT=([A-Za-z0-9._-]{1,64}) COMMIT=([0-9a-f]{40})\n/.exec(t); if (!m) return null;
  if ((t.match(/\b(SUBJECT|COMMIT)\s*=/g) ?? []).length !== 2) return null;   // exactly the two in the header, nowhere else
  return { subject: m[1], commit: m[2] };
}
/** Release gate: chain intact AND replayable through the state machine, commit reached `need`, every claim re-verified at source. */
export async function releaseGate(chain, { subject, commit, need = "INDEPENDENTLY_VERIFIED" }, fetchers) {
  if (!STATES.includes(need)) return no("need_unknown");   // m-5344f3e5 MEDIUM: a typo never weakens the gate
  try { replay(chain); } catch (e) { return no(e.code ?? "chain_invalid"); }
  const cur = stateOf(chain, subject, commit);
  if (!cur || STATES.indexOf(cur) < STATES.indexOf(need)) return no(`state:${cur ?? "none"}`);
  const evs = chain.filter((x) => x.subject === subject && x.commit === commit);
  const iv = evs.filter((e) => e.to === "INDEPENDENTLY_VERIFIED").pop();
  if (!iv) return no("state:no_verification_event");
  const it = evs.filter((e) => e.to === "IMPLEMENTED_TESTED").pop();
  const r = await verifyIndependent(iv, it, subject, commit, fetchers); if (!r.ok) return r;
  if (need === "PRODUCTION_VALIDATED") { const pv = evs.filter((e) => e.to === "PRODUCTION_VALIDATED").pop(); const q = await verifyReceipt(pv.evidence, subject, commit, fetchers, r.vector); if (!q.ok) return q; }
  return { ok: true, state: cur };
}
/** 31d2d85 HIGH (ADR-0006): the IV ledger event is bound to the reviewer's authenticated principal AND channel, and to an
 * independent test run of exactly the test vector the implementer claimed, which itself is bound to subject+commit and green. */
export async function verifyIndependent(iv, it, subject, commit, fetchers) {
  if (!SUBJECT_RE.test(subject ?? "")) return no("subject_invalid");
  const r = await verifyReview(iv?.evidence ?? {}, subject, commit, fetchers, it?.evidence?.test_vector_sha256); if (!r.ok) return r;
  if (r.reviewer !== iv.actor) return no("ledger_actor_differs_from_reviewer");
  if (r.channel !== iv.channel) return no("ledger_channel_differs_from_reviewer");
  if (!it) return no("state:no_test_event");
  const t = testsOf(r.text, subject, commit); if (!t) return no("review_without_independent_test_run");
  if (t.vector !== it.evidence?.test_vector_sha256) return no("independent_run_on_other_vector");
  if (t.run === t.vector) return no("run_record_not_distinct");
  if (t.fail !== 0 || t.pass <= 0) return no("independent_run_not_green");
  const v = await verifyVector(t.vector, subject, commit, fetchers); if (!v.ok) return v;
  if (v.vector.expected.pass !== t.pass || it.evidence.tests_passed !== t.pass || it.evidence.tests_failed !== 0) return no("test_counts_differ");
  const q = await verifyRun(t, subject, commit, r.reviewer, iv.evidence.review_message, fetchers); if (!q.ok) return q;
  return { ok: true, vector: { ...v.vector, __sha256: t.vector } };   // the vector's identity travels with it (probe binding)
}
/** 6295076 HIGH 2: the run record named in the verdict exists at its system of record (root-owned, written by the test runner,
 * addressed by its own hash) and is bound to vector, subject, commit, the reviewer, this review request and the reported result. */
export async function verifyRun(t, subject, commit, reviewer, reviewMessage, { fetchRun }) {
  let b; try { b = await fetchRun?.(t.run); } catch { b = null; }
  if (!b || sha256(b) !== t.run) return no("run_record_not_found");
  let x; try { x = JSON.parse(b.toString("utf8")); } catch { return no("run_record_invalid"); }
  if (x?.schema !== "nyxa-test-run-v1" || x.vector !== t.vector || x.subject !== subject || x.commit !== commit) return no("run_record_not_bound_to_vector");
  if (x.runner !== reviewer || x.review_message !== reviewMessage) return no("run_record_not_bound_to_review");
  if (x.exit_code !== 0 || x.pass !== t.pass || x.fail !== t.fail) return no("run_record_result_differs");
  return { ok: true };
}
/** Rebuild the chain event by event through transition(): hash links AND every state-machine rule must hold. */
export function replay(chain) {
  verifyChain(chain); let re = [];
  for (const e of chain) {
    re = transition(re, { subject: e.subject, commit: e.commit, to: e.to, actor: e.actor, channel: e.channel, evidence: e.evidence, at: e.at });
    if (re[re.length - 1].event_sha256 !== e.event_sha256) { const x = new Error("chain_replay_mismatch"); x.code = "chain_replay_mismatch"; throw x; }
  }
  return true;
}
export function loadLedger(file) {
  if (!fs.existsSync(file)) return [];
  const chain = fs.readFileSync(file, "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l)); replay(chain); return chain;
}
/** Exclusive lock (O_EXCL lock file) around any read-decide-append on the ledger: no other writer can change the head in between. */
export async function withLedgerLock(file, fn, { lockWaitMs = 5000 } = {}) {
  const lock = `${file}.lock`; const t0 = Date.now(); let fd;
  for (;;) { try { fd = fs.openSync(lock, "wx", 0o600); break; } catch (e) { if (e.code !== "EEXIST" || Date.now() - t0 > lockWaitMs) { const x = new Error("ledger_locked"); x.code = "ledger_locked"; throw x; } await new Promise((r) => setTimeout(r, 20)); } }
  try { return await fn(); } finally { fs.closeSync(fd); fs.rmSync(lock, { force: true }); }
}
/** The chain extended by one event whose evidence was verified at its source; writes nothing. */
export async function nextVerified(chain, input, fetchers) {
  const bad = (r) => { const e = new Error(r.why); e.code = r.why; throw e; };
  const it = chain.filter((x) => x.subject === input.subject && x.commit === input.commit && x.to === "IMPLEMENTED_TESTED").pop();
  // 31d2d85 HIGH: persisted IV identity must equal the identity that completed the review (principal AND channel)
  if (input.to === "INDEPENDENTLY_VERIFIED") { const r = await verifyIndependent(input, it, input.subject, input.commit, fetchers); if (!r.ok) bad(r); }
  if (input.to === "PRODUCTION_VALIDATED") {
    const iv = chain.filter((x) => x.subject === input.subject && x.commit === input.commit && x.to === "INDEPENDENTLY_VERIFIED").pop();
    const r = await verifyIndependent(iv, it, input.subject, input.commit, fetchers); if (!r.ok) bad(r);
    const q = await verifyReceipt(input.evidence ?? {}, input.subject, input.commit, fetchers, r.vector); if (!q.ok) bad(q); }
  return transition(chain, input);
}
/** Append under the lock: the head is read and extended atomically w.r.t. other writers. */
export const appendVerified = (file, input, fetchers, opts = {}) => withLedgerLock(file, async () => {
  const next = await nextVerified(loadLedger(file), input, fetchers); fs.appendFileSync(file, JSON.stringify(next[next.length - 1]) + "\n", { mode: 0o640 }); return next; }, opts);
