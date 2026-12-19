// ADR-0006 run records (Codex m-9f0fb23c HIGH 2; P0 order 2026-12-09 item 4). The RUNNER (trusted code installed by root, not the
// reviewing model) executes the canonical test vector of a review request itself, in the per-job scratch, and writes a run record.
// The model cannot write it: the codex sandbox has the scratch as its only writable root, the record goes to the results spool.
// A separate recorder (runRecorder.mjs, own principal) content-addresses it into the store the release gate reads.
// Bounded test access for H6 (git): git, python3 and node run here under the runner unit's sandbox (ProtectSystem=strict,
// PrivateTmp, no NYXA stores), NOT inside the codex sandbox, so the codex sandbox is not widened.
// Provenance: Claude Code, 2026-12-09.
import fs from "node:fs"; import path from "node:path"; import os from "node:os"; import { spawnSync } from "node:child_process"; import { createHash } from "node:crypto";
const sha = (b) => createHash("sha256").update(b).digest("hex");
const HEX64 = /^[0-9a-f]{64}$/, HEX40 = /^[0-9a-f]{40}$/, SUBJ = /^[A-Za-z0-9._-]{1,64}$/;
/** Exactly one of each line, literal; anything else -> null (no run). */
export function reviewJob(body) {
  const one = (k) => { const m = [...String(body ?? "").matchAll(new RegExp(`^${k}: (.*)$`, "gm"))]; return m.length === 1 ? m[0][1] : null; };
  const subject = one("review_subject"), commit = one("commit"), vector = one("test_vector");
  return SUBJ.test(subject ?? "") && HEX40.test(commit ?? "") && HEX64.test(vector ?? "") ? { subject, commit, vector } : null;
}
/** node --test TAP summary -> counts; missing summary -> null (never assumed green). */
export function tapCounts(out) {
  const g = (k) => { const m = [...String(out).matchAll(new RegExp(`^# ${k} (\\d+)$`, "gm"))]; return m.length ? Number(m[m.length - 1][1]) : null; };
  const pass = g("pass"), fail = g("fail"), skipped = g("skipped") ?? 0;
  return pass === null || fail === null ? null : { pass, fail, skipped };
}
const ENV = (scratch) => ({ PATH: `${path.dirname(process.execPath)}:/usr/bin:/bin`, HOME: scratch, TMPDIR: scratch, LANG: "C.UTF-8", GIT_NO_REPLACE_OBJECTS: "1", GIT_CONFIG_NOSYSTEM: "1", GIT_CONFIG_GLOBAL: "/dev/null" });
/** Run the vector for one review job. Returns the record bytes (canonical JSON) and its hash; never throws for test failures. */
export function runVector({ job, messageId, actor, bundle, scratch, snapshotSha256, now = () => new Date().toISOString(), run = spawnSync, timeoutMs = 900_000 }) {
  const started_at = now(), env = ENV(scratch), rec = { schema: "nyxa-test-run-v1", subject: job.subject, commit: job.commit, vector: job.vector,
    runner: actor, review_message: messageId, snapshot_sha256: snapshotSha256 ?? null, started_at,
    environment: { node: process.version, platform: `${os.platform()} ${os.release()}`, arch: os.arch(), uid: process.getuid?.() ?? null } };
  const fin = (o) => { const r = { ...rec, ...o, finished_at: now() }; const b = Buffer.from(JSON.stringify(r, Object.keys(r).sort())); return { record: r, bytes: b, sha256: sha(b) }; };
  const repo = path.join(scratch, "vector-repo");
  const cl = run("git", ["clone", "-q", "--no-hardlinks", "-b", `nyxa-snapshot-${job.commit}`, bundle, repo], { env, encoding: "utf8", timeout: 120_000 });
  if (cl.status !== 0) return fin({ exit_code: null, error: "snapshot_clone_failed", stderr_tail: String(cl.stderr ?? "").slice(-300) });
  const head = run("git", ["-C", repo, "rev-parse", "HEAD"], { env, encoding: "utf8" });
  if (String(head.stdout).trim() !== job.commit) return fin({ exit_code: null, error: "snapshot_not_at_commit" });
  const vf = path.join(scratch, "vector.json");
  const bv = run("python3", ["-I", path.join(repo, "research/shared-exec/build_test_vector.py"), repo, job.subject, job.commit, vf], { env, encoding: "utf8", timeout: 120_000 });
  if (bv.status !== 0 || String(bv.stdout).trim() !== job.vector) return fin({ exit_code: null, error: "vector_differs_from_request", built_vector: String(bv.stdout).trim().slice(0, 64) || null });
  const v = JSON.parse(fs.readFileSync(vf, "utf8"));
  const t = run("/bin/sh", ["-c", v.command], { cwd: repo, env, encoding: "utf8", timeout: timeoutMs, maxBuffer: 32 * 1024 * 1024 });
  const out = `${t.stdout ?? ""}${t.stderr ?? ""}`, c = tapCounts(t.stdout ?? "");
  return fin({ exit_code: t.status, signal: t.signal ?? null, command: v.command, output_sha256: sha(out), output_tail: out.slice(-1500),
    ...(c ?? { pass: null, fail: null, skipped: null }), expected: v.expected, matches_expected: !!c && t.status === v.expected.exit && c.pass === v.expected.pass && c.fail === v.expected.fail });
}
