// ADR-0006 / P0 items 3+4: canonical vectors are generated from committed bytes; the RUNNER runs exactly that vector and writes a
// content-addressed run record; the recorder ingests write-once. Adversarial cases: other vector, ambiguous request lines,
// missing test summary, tampered/renamed record, overwrite, wrong schema.
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { execFileSync } from "node:child_process"; import { createHash } from "node:crypto";
import { reviewJob, tapCounts, runVector } from "./vectorRun.mjs";
import { ingest, validRecord } from "./runRecorder.mjs";
const here = path.dirname(new URL(import.meta.url).pathname), top = path.resolve(here, "../../..");
const sha = (b) => createHash("sha256").update(b).digest("hex");
const dirs = []; const mk = () => { const d = fs.mkdtempSync(path.join(os.tmpdir(), "vr-")); dirs.push(d); return d; }; test.after(() => dirs.forEach((d) => fs.rmSync(d, { recursive: true, force: true })));
const G = { GIT_AUTHOR_NAME: "t", GIT_AUTHOR_EMAIL: "t@x", GIT_COMMITTER_NAME: "t", GIT_COMMITTER_EMAIL: "t@x", GIT_CONFIG_GLOBAL: "/dev/null", PATH: process.env.PATH };
const git = (cwd, ...a) => execFileSync("git", a, { cwd, env: G, encoding: "utf8" }).trim();
function fixture(pass = true) {
  const r = mk(); git(r, "init", "-q");
  fs.mkdirSync(path.join(r, "research/shared-exec"), { recursive: true });
  fs.copyFileSync(path.join(top, "research/shared-exec/build_test_vector.py"), path.join(r, "research/shared-exec/build_test_vector.py"));
  fs.writeFileSync(path.join(r, "t.test.mjs"), `import test from "node:test"; import assert from "node:assert"; test("x", () => assert.ok(${pass}));\n`);
  fs.writeFileSync(path.join(r, "research/shared-exec/vector-specs.json"), JSON.stringify({ subjects: { S1: { version: 1, command: "node --test t.test.mjs", requires: ["node"], files: ["t.test.mjs"], deployed: {}, expected: { exit: 0, pass: 1, fail: 0, skipped: 0 } } } }));
  git(r, "add", "-A"); git(r, "commit", "-qm", "c"); const C = git(r, "rev-parse", "HEAD");
  git(r, "branch", `nyxa-snapshot-${C}`); const bundle = path.join(mk(), "b.bundle"); git(r, "bundle", "create", bundle, `nyxa-snapshot-${C}`);
  const vf = path.join(mk(), "v.json"); const V = execFileSync("python3", [path.join(r, "research/shared-exec/build_test_vector.py"), r, "S1", C, vf], { encoding: "utf8" }).trim();
  return { r, C, bundle, V, vf };
}
test("vector: generated from committed bytes, deterministic, independent of the working tree", () => {
  const { r, C, V, vf } = fixture(); const v = JSON.parse(fs.readFileSync(vf, "utf8"));
  assert.equal(sha(fs.readFileSync(vf)), V); assert.equal(v.commit, C); assert.equal(v.files_sha256["t.test.mjs"], sha(fs.readFileSync(path.join(r, "t.test.mjs"))));
  fs.writeFileSync(path.join(r, "t.test.mjs"), "// dirty working tree\n");
  const again = execFileSync("python3", [path.join(r, "research/shared-exec/build_test_vector.py"), r, "S1", C, path.join(mk(), "v2.json")], { encoding: "utf8" }).trim();
  assert.equal(again, V, "same commit -> same vector, whatever the working tree holds");
});
test("runner run record: exactly the requested vector, bound to subject/commit/request/actor, counts from the real run", () => {
  const { C, bundle, V } = fixture(); const job = { subject: "S1", commit: C, vector: V };
  const vr = runVector({ job, messageId: "m-" + "a".repeat(32), actor: "codex", bundle, scratch: mk(), snapshotSha256: "s".repeat(64) });
  assert.equal(vr.sha256, sha(vr.bytes)); const x = vr.record;
  assert.deepEqual([x.exit_code, x.pass, x.fail, x.vector, x.subject, x.commit, x.runner, x.review_message, x.matches_expected], [0, 1, 0, V, "S1", C, "codex", "m-" + "a".repeat(32), true]);
  assert.ok(x.started_at && x.finished_at && x.environment.node && x.output_sha256);
  assert.equal(validRecord(`${vr.sha256}.json`, vr.bytes), null);
});
test("NEG runner: other vector, red tests, unknown commit never produce a green record", () => {
  const { C, bundle, V } = fixture(false);
  const red = runVector({ job: { subject: "S1", commit: C, vector: V }, messageId: "m-" + "b".repeat(32), actor: "codex", bundle, scratch: mk() }).record;
  assert.equal(red.fail, 1); assert.notEqual(red.exit_code, 0); assert.equal(red.matches_expected, false);
  assert.equal(runVector({ job: { subject: "S1", commit: C, vector: "d".repeat(64) }, messageId: "m-" + "b".repeat(32), actor: "codex", bundle, scratch: mk() }).record.error, "vector_differs_from_request");
  assert.equal(runVector({ job: { subject: "S1", commit: "f".repeat(40), vector: V }, messageId: "m-" + "b".repeat(32), actor: "codex", bundle, scratch: mk() }).record.error, "snapshot_clone_failed");
});
test("NEG parsing: request lines exactly once and literal; no TAP summary is no result", () => {
  const ok = `review_subject: H6\ncommit: ${"a".repeat(40)}\ntest_vector: ${"b".repeat(64)}`;
  assert.deepEqual(reviewJob(ok), { subject: "H6", commit: "a".repeat(40), vector: "b".repeat(64) });
  assert.equal(reviewJob(`${ok}\ntest_vector: ${"c".repeat(64)}`), null, "two vectors");
  assert.equal(reviewJob(ok.replace("H6", "H(6")), null); assert.equal(reviewJob(`review_subject: H6\ncommit: ${"a".repeat(40)}`), null, "no vector -> no run");
  assert.equal(tapCounts("all fine"), null); assert.deepEqual(tapCounts("# pass 3\n# fail 0\n# skipped 1"), { pass: 3, fail: 0, skipped: 1 });
});
test("recorder: content-addressed write-once ingest; renamed, tampered, foreign-schema records are rejected; no overwrite", () => {
  const { C, bundle, V } = fixture(); const vr = runVector({ job: { subject: "S1", commit: C, vector: V }, messageId: "m-" + "c".repeat(32), actor: "codex", bundle, scratch: mk() });
  const spool = mk(), store = mk(); fs.writeFileSync(path.join(spool, `${vr.sha256}.json`), vr.bytes);
  fs.writeFileSync(path.join(spool, `${"e".repeat(64)}.json`), vr.bytes);   // renamed
  const forged = Buffer.from(JSON.stringify({ schema: "other" })); fs.writeFileSync(path.join(spool, `${sha(forged)}.json`), forged);
  const r = ingest({ spool, store, owner: process.getuid() });
  assert.deepEqual(r.ingested, [`${vr.sha256}.json`]); assert.deepEqual(r.rejected.map((x) => x[1]).sort(), ["name_not_content_address", "schema_invalid"]);
  assert.equal(fs.statSync(path.join(store, `${vr.sha256}.json`)).mode & 0o222, 0, "stored read-only");
  assert.deepEqual(ingest({ spool, store, owner: process.getuid() }).ingested, [`${vr.sha256}.json`], "re-ingest is idempotent, never rewrites");
  assert.deepEqual(fs.readFileSync(path.join(store, `${vr.sha256}.json`)), vr.bytes);
});
test("units: recorder is its own principal, no network, only the store writable; runner records outside the codex sandbox", () => {
  const u = fs.readFileSync(path.join(here, "systemd/nyxa-run-recorder.service"), "utf8");
  for (const l of ["User=nyxa-runrec", "PrivateNetwork=yes", "ProtectSystem=strict", "BindPaths=/var/lib/nyxa-status-ledger/runs", "BindReadOnlyPaths=/var/lib/nyxa-codex-spool/results/runs"]) assert.match(u, new RegExp(`^${l}$`, "m"));
  const src = fs.readFileSync(path.join(here, "runner.mjs"), "utf8");
  assert.match(src, /runVector\(\{ job: rj, messageId: id, actor: "codex"/); assert.match(src, /flag: "wx"/);
  assert.ok(src.indexOf("runVector(") < src.indexOf("spawnSync(CODEX"), "record exists before the model runs");
});
