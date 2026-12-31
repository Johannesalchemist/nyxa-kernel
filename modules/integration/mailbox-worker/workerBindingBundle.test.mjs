// MAILBOX-DRIFT-01 worker bundle phase 1: local test of the PREPARED bundle (test root, no systemd). Nothing is installed anywhere.
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { execFileSync, spawnSync } from "node:child_process"; import { fileURLToPath } from "node:url";
const HERE = path.dirname(fileURLToPath(import.meta.url)), REPO = execFileSync("git", ["rev-parse", "--show-toplevel"], { cwd: HERE }).toString().trim();
const COMMIT = execFileSync("git", ["-C", REPO, "rev-parse", "HEAD"]).toString().trim();
const blob = (c, n) => execFileSync("git", ["-C", REPO, "show", `${c}:modules/integration/mailbox-worker/${n}`]);
const sha = (f) => execFileSync("sha256sum", [f]).toString().split(" ")[0], sh = (f, ...a) => spawnSync("bash", [f, ...a], { encoding: "utf8" });
function setup() {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "cxb-")), D = path.join(root, "opt/nyxa-mailbox-worker"); fs.mkdirSync(D, { recursive: true }); fs.mkdirSync(path.join(root, "var/lib/nyxa-admin"), { recursive: true }); fs.mkdirSync(path.join(root, "etc/systemd/system"), { recursive: true }); fs.mkdirSync(path.join(root, "var/lib/nyxa-codex-spool/results"), { recursive: true }); fs.chmodSync(path.join(root, "var/lib/nyxa-codex-spool/results"), 0o2770);   // as on server B: new directories inherit the setgid bit
  fs.writeFileSync(path.join(D, "runner.mjs"), blob("6295076", "runner.mjs")); fs.writeFileSync(path.join(D, "workerCore.mjs"), blob(COMMIT, "workerCore.mjs")); fs.writeFileSync(path.join(D, "worker.mjs"), blob(COMMIT, "worker.mjs"));
  const out = path.join(root, "bundle.sh"), g = spawnSync("python3", ["-I", path.join(HERE, "install/build_codex_binding_bundle.py"), REPO, COMMIT, out, "--test-root", root], { encoding: "utf8" });
  assert.equal(g.status, 0, g.stderr); return { root, D, out, spool: path.join(root, "var/lib/nyxa-codex-spool/results/bindings"), old: sha(path.join(D, "runner.mjs")) };
}
test("WORKER BUNDLE phase 1: apply installs runner + reviewBinding + vectorRun and the spool dir; verify passes; second apply refused; rollback restores the exact old runner", () => {
  const c = setup(), a = sh(c.out, "--apply"); assert.equal(a.status, 0, a.stdout + a.stderr); assert.match(a.stdout, /CXB_APPLIED/);
  assert.notEqual(sha(path.join(c.D, "runner.mjs")), c.old); assert.ok(fs.existsSync(path.join(c.D, "reviewBinding.mjs")) && fs.existsSync(path.join(c.D, "vectorRun.mjs"))); assert.ok(fs.statSync(c.spool).isDirectory());
  const tf = path.join(c.root, "etc/systemd/system/nyxa-codex-runner.timer"); assert.match(fs.readFileSync(tf, "utf8"), /^OnCalendar=minutely$/m);
  assert.match(sh(c.out, "--verify").stdout, /CXB_VERIFIED/); assert.equal(sh(c.out, "--apply").status, 3);
  assert.match(sh(c.out, "--rollback").stdout, /CXB_ROLLED_BACK/); assert.equal(sha(path.join(c.D, "runner.mjs")), c.old);
  assert.equal(fs.existsSync(path.join(c.D, "reviewBinding.mjs")) || fs.existsSync(path.join(c.D, "vectorRun.mjs")), false); assert.equal(fs.existsSync(c.spool), false, "empty spool dir removed"); assert.equal(fs.existsSync(tf), false, "timer removed");
});
test("WORKER BUNDLE: drift in a pinned file aborts before anything is touched; a modified new file blocks the rollback instead of being deleted; records in the spool are never deleted", () => {
  const c = setup(); fs.appendFileSync(path.join(c.D, "workerCore.mjs"), "// drift\n"); const r = sh(c.out, "--apply"); assert.equal(r.status, 4); assert.match(r.stdout, /CXB_INPUT_DRIFT workerCore.mjs/); assert.equal(sha(path.join(c.D, "runner.mjs")), c.old);
  const c2 = setup(); assert.equal(sh(c2.out, "--apply").status, 0); fs.writeFileSync(path.join(c2.spool, "rec.json"), "{}");
  const rb = sh(c2.out, "--rollback"); assert.match(rb.stdout, /CXB_ROLLED_BACK/); assert.match(rb.stdout, /spool dir kept/); assert.ok(fs.existsSync(path.join(c2.spool, "rec.json")), "evidence kept");
  const c3 = setup(); assert.equal(sh(c3.out, "--apply").status, 0); fs.appendFileSync(path.join(c3.D, "reviewBinding.mjs"), "// local edit\n"); assert.equal(sh(c3.out, "--rollback").status, 1);
});
test("WORKER BUNDLE: same inputs give identical bundle bytes", () => {
  const c = setup(), o2 = path.join(c.root, "b2.sh"); assert.equal(spawnSync("python3", ["-I", path.join(HERE, "install/build_codex_binding_bundle.py"), REPO, COMMIT, o2, "--test-root", c.root]).status, 0);
  assert.equal(fs.readFileSync(o2, "utf8"), fs.readFileSync(c.out, "utf8"));
});
test("rolling back the timer can be repeated after every partial failure, and the reload is never skipped (Codex m-3bb3e804)", () => {
  const c = setup(), tf = path.join(c.root, "etc/systemd/system/nyxa-codex-runner.timer"), log = path.join(c.root, "sc.log"), sc = path.join(c.root, "sc.sh"); assert.equal(sh(c.out, "--apply").status, 0);
  const run = (fail) => { fs.writeFileSync(sc, `#!/bin/sh\necho "$1" >> ${log}\n[ "$1" = "${fail}" ] && exit 1\nexit 0\n`, { mode: 0o755 }); fs.writeFileSync(log, ""); const r = spawnSync("bash", [c.out, "--rollback"], { encoding: "utf8", env: { ...process.env, CXB_TEST_SC: sc } }); return [r.status, r.stdout, fs.readFileSync(log, "utf8")]; };
  fs.writeFileSync(tf + ".cxb-new", "partial");
  let [s, o] = run("disable"); assert.equal(s, 1); assert.match(o, /timer-not-switched-off/); assert.ok(fs.existsSync(tf), "file kept for the next attempt"); assert.equal(fs.existsSync(tf + ".cxb-new"), false);
  let l; [s, o, l] = run("daemon-reload"); assert.equal(s, 1); assert.match(o, /INCOMPLETE daemon-reload/); assert.equal(fs.existsSync(tf), false);
  [s, o, l] = run("none"); assert.equal(s, 0, o); assert.match(l, /daemon-reload/, "reload runs although the file is already gone"); assert.match(o, /CXB_ROLLED_BACK/); });
test("a file under the temporary timer name that is not ours is refused before anything changes; one that cannot be removed fails the rollback (Codex m-01db2a59)", () => {
  const c = setup(), tmp = path.join(c.root, "etc/systemd/system/nyxa-codex-runner.timer.cxb-new"); fs.writeFileSync(tmp, "FOREIGN"); const a = sh(c.out, "--apply");
  assert.equal(a.status, 4); assert.match(a.stdout, /already-present/); assert.equal(fs.readFileSync(tmp, "utf8"), "FOREIGN"); assert.equal(sha(path.join(c.D, "runner.mjs")), c.old);
  fs.rmSync(tmp); assert.equal(sh(c.out, "--apply").status, 0); fs.mkdirSync(tmp); const r = sh(c.out, "--rollback"); assert.equal(r.status, 1); assert.match(r.stdout, /timer-temporary-file/);
  fs.rmdirSync(tmp); assert.match(sh(c.out, "--rollback").stdout, /CXB_ROLLED_BACK/); });
test("the spool directory inherits setgid from its parent as on server B: verify accepts exactly 0750 with or without it, nothing wider (rollback of 31.12.2026)", () => {
  const c = setup(), mode = () => fs.statSync(c.spool).mode & 0o7777; assert.equal(sh(c.out, "--apply").status, 0); assert.equal(mode(), 0o2750); assert.match(sh(c.out, "--verify").stdout, /CXB_VERIFIED/);
  fs.chmodSync(c.spool, 0o750); assert.match(sh(c.out, "--verify").stdout, /CXB_VERIFIED/);
  for (const m of [0o770, 0o2770, 0o755, 0o4750, 0o1750, 0o700]) { fs.chmodSync(c.spool, m); const v = sh(c.out, "--verify"); assert.equal(v.status, 1, m.toString(8)); assert.match(v.stdout, /CXB_VERIFY_FAIL spool/); } });
