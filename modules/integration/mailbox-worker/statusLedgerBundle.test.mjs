// a01: the PREPARED status ledger bundle in a test root (no systemd, accounts are lines in a file), and the release gate from the H6 bundle
// answering PASS on complete evidence written by the real code paths. Nothing is installed anywhere.
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { execFileSync, spawnSync } from "node:child_process"; import { createHash } from "node:crypto";
import { ingest, ingestBindings, missingDirs, uidOf } from "./runRecorder.mjs"; import { bindingLines, snapshotGate, finalizeResult } from "./reviewBinding.mjs";
import { reviewRequestLines } from "../../governance/status-ledger/evidenceVerifiers.mjs"; import { transition as ledgerStep } from "../../governance/status-ledger/statusLedger.mjs"; import { sendMessage, loadMessage, transition as mbx } from "../agent-mailbox/agentMailboxV1.mjs";
const HERE = path.dirname(new URL(import.meta.url).pathname), g = (...a) => execFileSync("git", ["-C", HERE, ...a], { encoding: "utf8" }).trim(), REPO = g("rev-parse", "--show-toplevel"), C = g("rev-parse", "HEAD");
const sha = (b) => createHash("sha256").update(b).digest("hex"), dirs = []; const mk = () => { const d = fs.mkdtempSync(path.join(os.tmpdir(), "slg-")); dirs.push(d); return d; }; test.after(() => dirs.forEach((d) => fs.rmSync(d, { recursive: true, force: true })));
const put = (f, b) => { fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, b); };
function setup() {
  const root = mk(), p = (x) => path.join(root, x); for (const n of ["reviewBinding.mjs", "workerCore.mjs"]) put(p(`opt/nyxa-mailbox-worker/${n}`), execFileSync("git", ["-C", HERE, "show", `${C}:modules/integration/mailbox-worker/${n}`]));
  for (const d of ["etc/systemd/system", "var/lib/nyxa-admin", "var/lib/nyxa-codex-spool/results/bindings"]) fs.mkdirSync(p(d), { recursive: true }); fs.writeFileSync(p("etc/passwd"), "root:x:0:0::/root:/bin/sh\n");
  const out = p("b.sh"), b = spawnSync("python3", ["-I", path.join(HERE, "install/build_status_ledger_bundle.py"), REPO, C, out, "--test-root", root], { encoding: "utf8" }); assert.equal(b.status, 0, b.stderr);
  const run = (mode, sc = "", ...more) => { const r = spawnSync("bash", [out, mode, ...more], { encoding: "utf8", env: { ...process.env, SLG_TEST_SC: sc } }); return [r.status, r.stdout + r.stderr]; };
  // the same call from another process: a second executor run
  const other = (...a) => { const r = spawnSync("bash", ["-c", 'bash "$@"; exit $?', "x", out, ...a], { encoding: "utf8", env: { ...process.env, SLG_TEST_SC: "" } }); return [r.status, r.stdout + r.stderr]; };
  return { p, run, other, L: "var/lib/nyxa-status-ledger", S: "var/lib/nyxa-codex-spool/results/runs" };
}
const tree = (p) => execFileSync("find", [p(""), "!", "-name", "b.sh", "!", "-name", "status-ledger.lock", "!", "-path", "*rolled-back*", "-printf", "%P %m\n"], { encoding: "utf8" }).split("\n").sort().join("\n");
test("apply, verify, second apply refused, rollback leaves exactly the state before", () => {
  const c = setup(), before = tree(c.p); let [s, o] = c.run("--apply"); assert.equal(s, 0, o); assert.match(o, /SLG_APPLIED/); [s, o] = c.run("--verify"); assert.equal(s, 0, o); [s, o] = c.run("--apply"); assert.equal(s, 0, "a second apply must not fail, the executor would roll back a good installation"); assert.match(o, /ALREADY_APPLIED/);
  assert.equal(fs.statSync(c.p(c.S)).mode & 0o777, 0o750); assert.equal(fs.existsSync(c.p(`${c.L}/ledger.jsonl`)), false, "no ledger entry comes from an installer");
  [s, o] = c.run("--rollback"); assert.equal(s, 0, o); assert.equal(tree(c.p), before); assert.doesNotMatch(fs.readFileSync(c.p("etc/passwd"), "utf8"), /runrec/); });
test("drift, an existing account or an existing path is refused and nothing changes", () => {
  for (const f of [(c) => fs.appendFileSync(c.p("opt/nyxa-mailbox-worker/workerCore.mjs"), "//"), (c) => fs.appendFileSync(c.p("etc/passwd"), "nyxa-runrec:x:5:5::/:/bin/sh\n"), (c) => fs.mkdirSync(c.p(c.L)), (c) => fs.symlinkSync("/nowhere", c.p(c.S)), (c) => fs.rmdirSync(c.p("var/lib/nyxa-codex-spool/results/bindings"))]) {
    const c = setup(); f(c); const before = tree(c.p), [s, o] = c.run("--apply"); assert.equal(s, 4, o); assert.equal(tree(c.p), before); } });
test("every failing systemd step can be rolled back completely; a failed rollback can be repeated", () => {
  for (const bad of ["daemon-reload", "enable", "start"]) { const c = setup(), before = tree(c.p), x = path.join(mk(), "sc"); fs.writeFileSync(x, `#!/bin/sh\n[ "$1" != "${bad}" ]\n`, { mode: 0o755 });
    let [s, o] = c.run("--apply", x); assert.equal(s, 7, o); if (bad === "daemon-reload") assert.equal(c.run("--rollback", x)[0], 1); [s, o] = c.run("--rollback"); assert.equal(s, 0, o); assert.equal(tree(c.p), before, bad); } });
test("rollback keeps records and the user who owns them, and refuses a changed file", () => {
  const c = setup(); c.run("--apply"); fs.appendFileSync(c.p("etc/systemd/system/nyxa-run-recorder.service"), "#x"); assert.equal(c.run("--rollback")[0], 1); assert.ok(fs.existsSync(c.p("opt/nyxa-mailbox-worker/runRecorder.mjs")));
  const d = setup(); d.run("--apply"); fs.writeFileSync(d.p(`${d.L}/runs/r.json`), "{}"); const [s, o] = d.run("--rollback"); assert.equal(s, 0, o); assert.match(o, /kept as evidence/); assert.ok(fs.existsSync(d.p(`${d.L}/runs/r.json`))); assert.match(fs.readFileSync(d.p("etc/passwd"), "utf8"), /runrec/); });
test("Codex m-2a35fed0: rollback deletes nothing it did not record: foreign account, foreign spool directory, replaced file, running service", () => {
  let c = setup(); const real = fs.readFileSync(c.p("b.sh"), "utf8"); fs.writeFileSync(c.p("b.sh"), real.replace("&& mk_user \"$N\"", '&& echo "$RU:x:77:77::/:/bin/sh" >> $PW && false')); assert.equal(c.run("--apply")[0], 7);
  let [s, o] = c.run("--rollback"); assert.equal(s, 1); assert.match(o, /unknown-origin/); assert.match(fs.readFileSync(c.p("etc/passwd"), "utf8"), /runrec:x:77/, "foreign account stays");
  c = setup(); c.run("--apply"); fs.renameSync(c.p(c.S), c.p(c.S) + "-old"); fs.mkdirSync(c.p(c.S)); [s, o] = c.run("--rollback"); assert.equal(s, 0, o); assert.ok(fs.existsSync(c.p(c.S)), "foreign empty directory stays");
  c = setup(); c.run("--apply"); const f = c.p("opt/nyxa-mailbox-worker/runRecorder.mjs"), b = fs.readFileSync(f); fs.writeFileSync(f + "x", b); fs.renameSync(f + "x", f); assert.equal(c.run("--rollback")[0], 1, "same bytes, other file"); assert.ok(fs.existsSync(f));
  c = setup(); c.run("--apply"); fs.writeFileSync(c.p("busy"), ""); [s, o] = c.run("--rollback"); assert.equal(s, 1); assert.match(o, /still-active/); assert.ok(fs.existsSync(f)); fs.rmSync(c.p("busy")); assert.equal(c.run("--rollback")[0], 0);
});
test("Codex m-4c7c885c: a rollback acts only on the attempt of its own caller", () => {
  const c = setup(), before = tree(c.p); let [s, o] = c.run("--apply"); assert.equal(s, 0, o); const id = /SLG_ATTEMPT (\S+)/.exec(o)[1], full = tree(c.p);
  [s, o] = c.other("--apply"); assert.equal(s, 0, o); assert.match(o, /ALREADY/);
  [s, o] = c.other("--rollback"); assert.equal(s, 3, o); assert.match(o, /OTHER_ATTEMPT/); assert.equal(tree(c.p), full, "the late rollback of another attempt changes nothing"); assert.equal(c.run("--verify")[0], 0);
  for (const bad of [[], ["1.1.x"]]) { assert.equal(c.other("--rollback-attempt", ...bad)[0], 3); assert.equal(tree(c.p), full); }
  [s, o] = c.other("--rollback-attempt", id); assert.equal(s, 0, o); assert.equal(tree(c.p), before); });
test("Codex m-4c7c885c: an abort at any step can be rolled back to the exact state before", () => {
  const cuts = [["&& move $2 $3 && mine", "&& false && mine"], ["&& move $2 $3 && mine", "&& move $2 $3 && false && mine"], ["&& ln -T $2 $3", "&& false"], ["&& ln -T $2 $3", "&& ln -T $2 $3 && false"], ["got user \"$I\" ||", "got user \"$I\" && false ||"], ["&& place_dir spool", "&& false && place_dir spool"], ["&& place_file pth", "&& false && place_file pth"]];
  for (const [a, b] of cuts) { const c = setup(), before = tree(c.p), t = fs.readFileSync(c.p("b.sh"), "utf8"); assert.ok(t.includes(a), a); fs.writeFileSync(c.p("b.sh"), t.replace(a, () => b)); let [s, o] = c.run("--apply"); assert.equal(s, 7, o); [s, o] = c.run("--rollback"); assert.equal(s, 0, b + o); assert.equal(tree(c.p), before, b); } });
test("Codex m-4c7c885c: what is swapped in after the check is put back, never deleted", () => {
  // files: another deployment replaces the file while the units are being stopped
  for (const n of ["opt/nyxa-mailbox-worker/runRecorder.mjs", "etc/systemd/system/nyxa-run-recorder.service"]) { const c = setup(); c.run("--apply"); const x = path.join(mk(), "sc"), f = c.p(n); fs.writeFileSync(x, `#!/bin/sh\n[ "$1" != stop ] || { echo foreign > ${f}.n && mv ${f}.n ${f}; }\n`, { mode: 0o755 });
    const [s, o] = c.run("--rollback", x); assert.equal(s, 1, o); assert.match(o, /put back/); assert.equal(fs.readFileSync(f, "utf8"), "foreign\n"); }
  // directories: swapped between the check and the move
  for (const k of ["L", "S"]) { const c = setup(); c.run("--apply"); const d = c.p(c[k]), t = fs.readFileSync(c.p("b.sh"), "utf8"), a = "take() { "; assert.ok(t.includes(a)); fs.writeFileSync(c.p("b.sh"), t.replace(a, () => `${a}[ "$2" != ${d} ] || { mv ${d} ${d}-old; mkdir ${d}; echo keep > ${d}/foreign; }; `));
    const [s, o] = c.run("--rollback"); assert.equal(s, 1, o); assert.match(o, /put back/); assert.equal(fs.readFileSync(path.join(d, "foreign"), "utf8"), "keep\n"); }
  // a foreign file at a target path that this attempt never reached
  const c = setup(), t = fs.readFileSync(c.p("b.sh"), "utf8"); fs.writeFileSync(c.p("b.sh"), t.replace("place_file rec", "false && place_file rec")); assert.equal(c.run("--apply")[0], 7); const f = c.p("opt/nyxa-mailbox-worker/runRecorder.mjs"); fs.writeFileSync(f, "foreign"); assert.equal(c.run("--rollback")[0], 1); assert.equal(fs.readFileSync(f, "utf8"), "foreign"); });
test("Codex m-24d1e3d4: foreign unit links and a recreated account survive, a refused rollback leaves the installation complete", () => {
  const W = "etc/systemd/system/paths.target.wants", N = "nyxa-run-recorder.path"; let c = setup(); fs.mkdirSync(c.p(W)); fs.symlinkSync("/nowhere", c.p(`${W}/${N}`)); const before = tree(c.p); let [s, o] = c.run("--apply"); assert.equal(s, 4, o); assert.match(o, /foreign-unit-links/); assert.equal(tree(c.p), before);
  c = setup(); c.run("--apply"); fs.mkdirSync(c.p(W)); fs.symlinkSync(c.p(`etc/systemd/system/${N}`), c.p(`${W}/${N}`)); fs.mkdirSync(c.p("etc/systemd/system/other.wants")); const f = c.p(`etc/systemd/system/other.wants/${N}`); fs.symlinkSync(c.p(`etc/systemd/system/${N}`), f);
  [s, o] = c.run("--rollback"); assert.equal(s, 1, o); assert.match(o, /foreign-unit-links/); assert.ok(fs.lstatSync(f)); assert.equal(c.run("--verify")[0], 0, "still complete"); fs.rmSync(f); assert.equal(c.run("--rollback")[0], 0, "the link made by enable is no obstacle");
  c = setup(); c.run("--apply"); const pw = c.p("etc/passwd"), t = fs.readFileSync(pw, "utf8"), u = t.replace(/nyxa-slg-[0-9a-f]{32}/, "other"); assert.notEqual(t, u); fs.writeFileSync(pw, u); [s, o] = c.run("--rollback"); assert.equal(s, 1); assert.match(o, /account-changed/); assert.equal(fs.readFileSync(pw, "utf8"), u, "same numbers, other account: stays"); });
test("Codex m-d879d0b1: a record the runner account does not own is never taken in, nor a link; an unknown runner account is an error", () => {
  const d = mk(), store = mk(), rec = Buffer.from(JSON.stringify({ schema: "nyxa-test-run-v1", subject: "H6", commit: "a".repeat(40), vector: "b".repeat(64), runner: "codex", review_message: "m-" + "c".repeat(32), started_at: "x", finished_at: "x", exit_code: 0 })), n = `${sha(rec)}.json`, me = process.getuid(); fs.writeFileSync(path.join(d, n), rec);
  assert.deepEqual(ingest({ spool: d, store, owner: me + 1 }), { ingested: [], rejected: [[n, "not_written_by_runner"]] }); assert.deepEqual(fs.readdirSync(store), []); assert.deepEqual(ingest({ spool: d, store, owner: me }).ingested, [n]);
  const l = mk(), st2 = mk(); fs.symlinkSync(path.join(d, n), path.join(l, n)); assert.deepEqual(ingest({ spool: l, store: st2, owner: me }).rejected, [[n, "not_regular_or_too_large"]]);
  const pw = path.join(mk(), "pw"); fs.writeFileSync(pw, "nyxa-codex-x:x:7:7::/:/x\nnyxa-codex:x:994:984::/:/x\n"); assert.equal(uidOf("nyxa-codex", pw), 994); assert.throws(() => uidOf("nobody-here", pw), /runner_account_unknown/); });
test("Codex m-d879d0b1: a second apply says success only for an installation that still stands", () => {
  const c = setup(); c.run("--apply"); fs.appendFileSync(c.p("etc/systemd/system/nyxa-run-recorder.service"), "#x"); const t = tree(c.p), [s, o] = c.other("--apply"); assert.equal(s, 1, o); assert.match(o, /VERIFY_FAIL/); assert.equal(c.other("--rollback")[0], 3); assert.equal(tree(c.p), t); });
test("Codex m-7ec0c3c0: evidence is recognised by place and type, and a marker that cannot be written is no success", () => {
  for (const [k, n] of [["S", "runs"], ["S", "bindings"], ["L", "x"]]) { const c = setup(); c.run("--apply"); const f = c.p(`${c[k]}/${n}`); fs.writeFileSync(f, "evidence"); const [s, o] = c.run("--rollback"); assert.equal(s, 0, o); assert.match(o, /kept as evidence/); assert.equal(fs.readFileSync(f, "utf8"), "evidence"); }
  const d = setup(); d.run("--apply"); const r = d.p(`${d.L}/runs`); fs.rmdirSync(r); fs.writeFileSync(r, "evidence"); assert.match(d.run("--rollback")[1], /kept as evidence/); assert.equal(fs.readFileSync(r, "utf8"), "evidence");
  const c = setup(), before = tree(c.p), t = fs.readFileSync(c.p("b.sh"), "utf8"); assert.ok(t.includes(": > $M/complete &&")); fs.writeFileSync(c.p("b.sh"), t.replace(": > $M/complete &&", ": > $M/no/complete &&")); const [s, o] = c.run("--apply"); assert.equal(s, 7, o); assert.doesNotMatch(o, /SLG_APPLIED/); assert.equal(c.run("--rollback")[0], 0); assert.equal(tree(c.p), before); });
test("Codex m-ce4d5d8d: verify and a repeated apply see a missing or replaced spool or ledger directory, changed dependencies and a changed account", () => {
  const gone = (k) => (c) => fs.rmSync(c.p(c[k]), { recursive: true }), cases = [[gone("S"), /directory .*runs/], [(c) => { gone("S")(c); fs.mkdirSync(c.p(c.S)); fs.chmodSync(c.p(c.S), 0o2750); }, /directory .*runs/], [(c) => fs.chmodSync(c.p(c.S), 0o770), /spool-ownership/], [(c) => fs.rmdirSync(c.p("var/lib/nyxa-codex-spool/results/bindings")), /spool-without-bindings/],
    [(c) => fs.appendFileSync(c.p("opt/nyxa-mailbox-worker/workerCore.mjs"), "//"), /dependency workerCore/], [(c) => fs.appendFileSync(c.p("opt/nyxa-mailbox-worker/reviewBinding.mjs"), "//"), /dependency reviewBinding/], [(c) => { const f = c.p("etc/passwd"); fs.writeFileSync(f, fs.readFileSync(f, "utf8").replace(/nyxa-slg-[0-9a-f]{32}/, "other")); }, /account/]];
  for (const [f, why] of cases) { const c = setup(); assert.equal(c.run("--apply")[0], 0); assert.equal(c.run("--verify")[0], 0); f(c); const t = tree(c.p); for (const m of ["--verify", "--apply"]) { const [s, o] = c.run(m); assert.equal(s, 1, o); assert.match(o, why); } assert.equal(tree(c.p), t); } });
test("Codex m-466c1f50: a file or link with the right mode and owner in place of a record directory fails verify and a repeated apply", () => {
  for (const k of ["runs", "bindings", "vectors"]) for (const how of ["file", "link"]) { const c = setup(); c.run("--apply"); const d = path.join(c.p(c.L), k); fs.rmdirSync(d); if (how === "file") { fs.writeFileSync(d, ""); fs.chmodSync(d, 0o755); } else { fs.mkdirSync(c.p("elsewhere")); fs.symlinkSync(c.p("elsewhere"), d); }
    for (const m of ["--verify", "--apply"]) { const [s, o] = c.run(m); assert.equal(s, 1, o); assert.match(o, /no-directory/); } } });
test("Codex m-ce4d5d8d: an account mismatch stops the rollback before a unit is stopped or anything is moved", () => {
  const c = setup(); c.run("--apply"); const pw = c.p("etc/passwd"); fs.writeFileSync(pw, fs.readFileSync(pw, "utf8").replace(/nyxa-slg-[0-9a-f]{32}/, "other")); const log = path.join(mk(), "log"), x = path.join(mk(), "sc"); fs.writeFileSync(x, `#!/bin/sh\necho "$@" >> ${log}\n`, { mode: 0o755 });
  const t = tree(c.p), [s, o] = c.run("--rollback", x); assert.equal(s, 1, o); assert.match(o, /account-changed/); assert.equal(tree(c.p), t); assert.equal(fs.existsSync(log), false, "systemctl was not called"); });
test("an admin directory others can write to is refused", () => { const c = setup(); fs.chmodSync(c.p("var/lib/nyxa-admin"), 0o775); const before = tree(c.p), [s, o] = c.run("--apply"); assert.equal(s, 7, o); assert.match(o, /not-private/); assert.equal(tree(c.p), before); });
test("recorder unit shows both record kinds; a directory the recorder cannot see is an error", () => {
  const u = fs.readFileSync(path.join(HERE, "systemd/nyxa-run-recorder.service"), "utf8"), w = fs.readFileSync(path.join(HERE, "systemd/nyxa-run-recorder.path"), "utf8");
  for (const k of ["runs", "bindings"]) { assert.match(u, new RegExp(`^BindReadOnlyPaths=/var/lib/nyxa-codex-spool/results/${k}$`, "m")); assert.match(u, new RegExp(`^BindPaths=/var/lib/nyxa-status-ledger/${k}$`, "m")); assert.match(w, new RegExp(`^PathChanged=/var/lib/nyxa-codex-spool/results/${k}$`, "m")); }
  const d = mk(); assert.deepEqual(missingDirs([d, path.join(d, "no")]), [path.join(d, "no")]); });
// complete evidence of one review, written by the real code paths, and the H6 package with this review id; the ledger is empty and the vector is not there yet
async function scene({ high = 0, by = ["data-claude-epoch-20261106", "claude"], bound = true } = {}) {
  const r = mk(), lib = path.join(r, "lib"), L = path.join(lib, "nyxa-status-ledger"), box = path.join(lib, "nyxa-agent-mailbox"), spool = path.join(r, "spool"); for (const d of ["vectors", "runs", "bindings"]) fs.mkdirSync(path.join(L, d), { recursive: true, mode: 0o755 }); for (const d of [box, path.join(spool, "runs"), path.join(spool, "bindings")]) fs.mkdirSync(d, { recursive: true });
  // package -> gate files
  const h6 = path.join(r, "h6.sh"); execFileSync("python3", [path.join(HERE, "install/build_claude_worker_h6v3_bundle.py"), REPO, C, h6]);
  for (const m of fs.readFileSync(h6, "utf8").matchAll(/printf %s '([^']*)' \| base64 -d > \$W\/(gate\/[^;]+);/g)) put(path.join(r, m[2]), Buffer.from(m[1], "base64"));
  // vector of this commit, review order bound to commit, vector and snapshot
  const vf = path.join(r, "v.json"), V = execFileSync("python3", [path.join(REPO, "research/shared-exec/build_test_vector.py"), REPO, "H6", C, vf], { encoding: "utf8" }).trim(), pass = JSON.parse(fs.readFileSync(vf)).expected.pass, FS = "b".repeat(64);
  const map = { "data-claude-epoch-20261106": "claude", "data-codex-worker": "codex", "data-tunnel-v2": "ari" }, ctx = (channel, actor) => ({ channel, principalMap: map, decision: { outcome: "ALLOW" }, now: new Date().toISOString(), proposal: { actor, n: Math.random() } });
  const body = `${reviewRequestLines("H6", C, V)}${bound ? `\n${bindingLines(C, FS).split("\n")[1]}` : ""}`, M = (await sendMessage(box, { to: "codex", task_id: "a01", correlation_id: "gate-pass", kind: "request", body }, ctx(...by))).id;
  // records as the runner writes them, taken in by the recorder
  const rec = Buffer.from(JSON.stringify({ schema: "nyxa-test-run-v1", subject: "H6", commit: C, vector: V, runner: "codex", review_message: M, started_at: "x", finished_at: "x", exit_code: 0, pass, fail: 0, skipped: 0 })), R = sha(rec); fs.writeFileSync(path.join(spool, "runs", `${R}.json`), rec);
  const { final, bytes } = finalizeResult({ kept: `tests[H6]: vector ${V} run ${R} pass ${pass} fail 0 for commit ${C}\nopen_high[H6]: ${high} for commit ${C}`, fullSha: "x", gate: snapshotGate(body, { commit: C, files_sha256: FS }), messageId: M, maxJson: 15000 }); if (bytes) fs.writeFileSync(path.join(spool, "bindings", `${sha(bytes)}.json`), bytes);
  assert.equal(ingest({ spool: path.join(spool, "runs"), store: path.join(L, "runs"), owner: process.getuid() }).ingested.length, 1); assert.equal(ingestBindings({ spool: path.join(spool, "bindings"), store: path.join(L, "bindings"), owner: process.getuid() }).ingested.length, bound ? 1 : 0);
  for (const [state, x] of [["ACCEPTED", {}], ["RUNNING", {}], ["COMPLETED", { result: final }]]) await mbx(box, { message_id: M, state, expected_head_sha256: (await loadMessage(box, M)).head_sha256, ...x }, ctx("data-codex-worker", "codex-worker"));
  // gate at its fixed paths in a private mount namespace; the recorder account is the file owner there (uid 0), so real uid separation is NOT shown here
  fs.writeFileSync(path.join(r, "passwd"), "root:x:0:0::/root:/bin/sh\nnyxa-runrec:x:0:0::/nonexistent:/usr/sbin/nologin\n");
  const inNs = (...cmd) => spawnSync("unshare", ["-rm", "bash", "-c", `mount --bind ${lib} /var/lib && mount --bind ${path.join(r, "passwd")} /etc/passwd && exec "$@"`, "x", ...cmd], { encoding: "utf8" });
  const gate = () => { const q = inNs(process.execPath, path.join(r, "gate/modules/governance/status-ledger/releaseGate.mjs"), "H6", C); assert.ok(q.stdout, q.stderr); const v = JSON.parse(q.stdout); assert.equal(q.status, v.gate === "PASS" ? 0 : 1); return v.gate === "PASS" ? "PASS" : v.why; };
  const record = (id = M, file = path.join(r, "gate/vector.json"), commit = C) => { const q = inNs(process.execPath, path.join(r, "gate/modules/governance/status-ledger/recordEvidence.mjs"), "H6", commit, id, file); assert.ok(q.stdout, q.stderr); const v = JSON.parse(q.stdout); assert.equal(q.status, v.ok ? 0 : 1); return v; };
  return { r, L, V, M, vf, pass, inNs, gate, record, ledger: path.join(L, "ledger.jsonl") };
}
test("the gate from the H6 package says PASS on complete evidence at its fixed paths, and BLOCK as soon as one piece is missing", async () => {
  const { r, L, V, M, vf, pass, inNs, gate } = await scene(); fs.copyFileSync(vf, path.join(L, "vectors", `${V}.json`));
  assert.equal(gate(), "state:none");
  // ledger entries written by the real append, which checks the evidence itself
  const app = path.join(r, "append.mjs"); fs.writeFileSync(app, `import { appendVerified, diskSources, SOURCES } from ${JSON.stringify(path.join(r, "gate/modules/governance/status-ledger/evidenceVerifiers.mjs"))}; const b = { subject: "H6", commit: "${C}" };
await appendVerified(SOURCES.ledger, { ...b, to: "IMPLEMENTED_TESTED", actor: "claude", channel: "data-claude-epoch-20261106", evidence: { test_vector_sha256: "${V}", tests_passed: ${pass}, tests_failed: 0 } }, diskSources());
await appendVerified(SOURCES.ledger, { ...b, to: "INDEPENDENTLY_VERIFIED", actor: "codex", channel: "data-codex-worker", evidence: { review_message: "${M}", snapshot_commit: "${C}", open_high: 0 } }, diskSources());\n`);
  const a = inNs(process.execPath, app); assert.equal(a.status, 0, a.stderr); assert.equal(gate(), "PASS");
  for (const [dir, why] of [["runs", "run_record_not_found"], ["bindings", "review_binding_not_attested"], ["vectors", "test_vector_not_found"]]) { fs.renameSync(path.join(L, dir), path.join(r, dir)); assert.equal(gate(), why); fs.renameSync(path.join(r, dir), path.join(L, dir)); }
  assert.equal(gate(), "PASS"); });
const lines = (f) => fs.readFileSync(f, "utf8").trim().split("\n").map((l) => JSON.parse(l));
test("a01: recordEvidence brings vector and ledger events in, the gate then passes; a repeated or resumed call adds nothing twice", async () => {
  const s = await scene(); assert.equal(s.gate(), "state:none"); let v = s.record(); assert.deepEqual([v.evidence, v.recorded], ["RECORDED", ["IMPLEMENTED_TESTED", "INDEPENDENTLY_VERIFIED"]]); assert.equal(s.gate(), "PASS");
  const e = lines(s.ledger); assert.deepEqual(e.map((x) => [x.actor, x.channel]), [["claude", "data-claude-epoch-20261106"], ["codex", "data-codex-worker"]], "identities come from the mailbox"); assert.equal(sha(fs.readFileSync(path.join(s.L, "vectors", `${s.V}.json`))), s.V); assert.deepEqual(fs.readdirSync(path.join(s.L, "vectors")), [`${s.V}.json`]);
  v = s.record(); assert.deepEqual([v.ok, v.recorded, v.already], [true, [], true]); assert.equal(lines(s.ledger).length, 2);
  fs.writeFileSync(s.ledger, JSON.stringify(e[0]) + "\n"); assert.equal(s.gate(), "state:IMPLEMENTED_TESTED"); v = s.record(); assert.deepEqual(v.recorded, ["INDEPENDENTLY_VERIFIED"]); assert.equal(lines(s.ledger).length, 2); assert.equal(s.gate(), "PASS"); });
test("Codex m-ce4d5d8d: the packaged H6 code records nothing for an order without snapshot_files_sha256, with a real run and a favourable verdict", async () => {
  const s = await scene({ bound: false }); assert.equal(s.record().why, "review_order_not_content_bound"); assert.equal(fs.existsSync(s.ledger), false); assert.deepEqual(fs.readdirSync(path.join(s.L, "vectors")), []); assert.equal(s.gate(), "state:none"); });
test("a01: recordEvidence writes nothing when one piece is missing, wrong or changeable by others", async () => {
  const s = await scene(), clean = () => { assert.equal(fs.existsSync(s.ledger), false); assert.deepEqual(fs.readdirSync(path.join(s.L, "vectors")), []); };
  for (const [dir, why] of [["runs", "run_record_not_found"], ["bindings", "review_binding_not_attested"]]) { fs.renameSync(path.join(s.L, dir), path.join(s.r, dir)); assert.equal(s.record().why, why); clean(); fs.renameSync(path.join(s.r, dir), path.join(s.L, dir)); }
  assert.equal(s.record(`m-${"0".repeat(32)}`).ok, false); clean(); assert.equal(s.record(s.M, undefined, "0".repeat(40)).why, "review_request_not_for_subject_and_commit"); clean();
  const other = path.join(s.r, "other.json"); fs.writeFileSync(other, fs.readFileSync(s.vf, "utf8").replace('"fail":0', '"fail":0 ')); assert.equal(s.record(s.M, other).why, "review_request_not_for_canonical_vector"); clean();
  for (const d of [s.L, path.join(s.L, "vectors")]) { fs.chmodSync(d, 0o775); assert.match(s.record().why, /^not_root_only/); clean(); fs.chmodSync(d, 0o755); }
  fs.symlinkSync("/dev/null", s.ledger); assert.match(s.record().why, /^not_root_only/); fs.rmSync(s.ledger);
  fs.writeFileSync(path.join(s.L, "vectors", `${s.V}.json`), "x"); assert.equal(s.record().why, "vector_store_corrupt"); assert.equal(fs.existsSync(s.ledger), false); fs.rmSync(path.join(s.L, "vectors", `${s.V}.json`));
  assert.equal(s.record().ok, true, "positive control"); const t = await scene({ high: 1 }); assert.equal(t.record().why, "review_open_high:1"); assert.equal(fs.existsSync(t.ledger), false); });
test("Codex m-08405ab5: implementer, one locked write, and a recorded commit answers only for its own review and vector", async () => {
  const a = await scene({ by: ["data-tunnel-v2", "ari"] }); assert.equal(a.record().why, "review_not_ordered_by_implementer"); assert.equal(fs.existsSync(a.ledger), false); assert.deepEqual(fs.readdirSync(path.join(a.L, "vectors")), []);
  const s = await scene(), lock = `${s.ledger}.lock`; fs.writeFileSync(lock, ""); assert.equal(s.record().why, "ledger_locked"); assert.equal(fs.existsSync(s.ledger), false); assert.ok(fs.existsSync(lock), "a foreign lock stays"); fs.rmSync(lock);
  assert.equal(s.record().ok, true); assert.equal(fs.existsSync(lock), false); const before = fs.readFileSync(s.ledger, "utf8"), other = path.join(s.r, "other.json"); fs.writeFileSync(other, fs.readFileSync(s.vf, "utf8") + " ");
  assert.equal(s.record(s.M, other).why, "review_request_not_for_canonical_vector"); assert.equal(s.record(`m-${"0".repeat(32)}`).why, "review_unreachable"); assert.equal(fs.readFileSync(s.ledger, "utf8"), before); });
test("Codex m-cbbaaea7: a chain another writer recorded is no way around the implementer, the vector or the review", async () => {
  // complete, valid chains that the gate accepts, built with the real state machine and put at the ledger path
  const chainOf = (s, { actor = "claude", channel = "data-claude-epoch-20261106", first = [] } = {}) => [...first, { to: "IMPLEMENTED_TESTED", actor, channel, evidence: { test_vector_sha256: s.V, tests_passed: s.pass, tests_failed: 0 } }, { to: "INDEPENDENTLY_VERIFIED", actor: "codex", channel: "data-codex-worker", evidence: { review_message: s.M, snapshot_commit: C, open_high: 0 } }].reduce((c, e) => ledgerStep(c, { subject: "H6", commit: C, ...e }), []);
  const plant = (s, c) => { fs.copyFileSync(s.vf, path.join(s.L, "vectors", `${s.V}.json`)); fs.writeFileSync(s.ledger, c.map((e) => JSON.stringify(e) + "\n").join("")); assert.equal(s.gate(), "PASS", "the gate alone accepts it"); };
  const refused = (s, why) => { const b = fs.readFileSync(s.ledger, "utf8"); assert.equal(s.record().why, why); assert.equal(fs.readFileSync(s.ledger, "utf8"), b); };
  const a = await scene({ by: ["data-tunnel-v2", "ari"] }); plant(a, chainOf(a, { actor: "ari", channel: "data-tunnel-v2" })); refused(a, "review_not_ordered_by_implementer");
  const s = await scene(); plant(s, chainOf(s, { actor: "ari", channel: "data-tunnel-v2" })); refused(s, "recorded_for_other_implementer");
  plant(s, chainOf(s, { first: [{ to: "IMPLEMENTED_TESTED", actor: "ari", channel: "data-tunnel-v2", evidence: { test_vector_sha256: s.V, tests_passed: s.pass, tests_failed: 0 } }] })); refused(s, "recorded_for_other_implementer");
  plant(s, chainOf(s)); const v = s.record(); assert.deepEqual([v.ok, v.already], [true, true], "positive control"); });
