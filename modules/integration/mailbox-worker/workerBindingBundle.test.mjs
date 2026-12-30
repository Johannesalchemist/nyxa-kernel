// MAILBOX-DRIFT-01 worker bundle phase 1: local test of the PREPARED bundle (test root, no systemd). Nothing is installed anywhere.
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { execFileSync, spawnSync } from "node:child_process"; import { fileURLToPath } from "node:url";
const HERE = path.dirname(fileURLToPath(import.meta.url)), REPO = execFileSync("git", ["rev-parse", "--show-toplevel"], { cwd: HERE }).toString().trim();
const COMMIT = execFileSync("git", ["-C", REPO, "rev-parse", "HEAD"]).toString().trim();
const blob = (c, n) => execFileSync("git", ["-C", REPO, "show", `${c}:modules/integration/mailbox-worker/${n}`]);
const sha = (f) => execFileSync("sha256sum", [f]).toString().split(" ")[0], sh = (f, ...a) => spawnSync("bash", [f, ...a], { encoding: "utf8" });
function setup() {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "cxb-")), D = path.join(root, "opt/nyxa-mailbox-worker"); fs.mkdirSync(D, { recursive: true }); fs.mkdirSync(path.join(root, "var/lib/nyxa-admin"), { recursive: true }); fs.mkdirSync(path.join(root, "etc/systemd/system"), { recursive: true }); fs.mkdirSync(path.join(root, "var/lib/nyxa-codex-spool/results"), { recursive: true });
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
