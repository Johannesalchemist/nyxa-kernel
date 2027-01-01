// MAILBOX-DRIFT-01: local test of the three PREPARED bundles (deploy / enable / recovery). Test variants: paths under a temp root, restart skipped.
// Nothing is installed anywhere. Needs root only for the enable bundle's root-owned marker (skipped otherwise).
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { execFileSync, spawnSync } from "node:child_process"; import { fileURLToPath } from "node:url";
import { buildRelease, SRC } from "./buildRelease.mjs";
const HERE = path.dirname(fileURLToPath(import.meta.url)), REPO = execFileSync("git", ["rev-parse", "--show-toplevel"], { cwd: HERE }).toString().trim();
const TARGET = execFileSync("git", ["-C", REPO, "log", "-1", "--format=%H", "--", SRC]).toString().trim();
const sh = (f, ...a) => spawnSync("bash", [f, ...a], { encoding: "utf8" });
const sha = (f) => execFileSync("sha256sum", [f]).toString().split(" ")[0];
const ROOT = process.getuid() === 0;
const gen = (kind, rel, out, root) => spawnSync("python3", ["-I", path.join(HERE, "../install/build_mailbox_v2_bundle.py"), kind, rel, out, ...(root ? ["--test-root", root] : [])], { encoding: "utf8" });
async function setup() {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "mbv2-")), rel = fs.mkdtempSync(path.join(os.tmpdir(), "mbv2rel-"));
  const D = path.join(root, "opt/nyxa-governed-memory-mcp-runtime/dist"); for (const d of ["toolbox", "policy"]) fs.mkdirSync(path.join(D, d), { recursive: true });
  fs.writeFileSync(path.join(D, "server.js"), "// dummy server\n"); fs.writeFileSync(path.join(D, "toolbox/registry.js"), "// dummy registry\n"); fs.writeFileSync(path.join(D, "policy/toolPolicy.js"), "// dummy policy\n");
  fs.writeFileSync(path.join(D, "toolbox/agentMailboxV1.js"), execFileSync("git", ["-C", REPO, "show", `8621327:${SRC}`]));   // the exact live generation
  const store = path.join(root, "var/lib/nyxa-agent-mailbox"); fs.mkdirSync(store, { recursive: true }); fs.mkdirSync(path.join(root, "var/lib/nyxa-admin"), { recursive: true });
  for (let i = 0; i < 3; i++) { const m = path.join(store, "m-" + String(i).repeat(32)); fs.mkdirSync(m); fs.writeFileSync(path.join(m, "message.json"), `{"n":${i}}`); fs.writeFileSync(path.join(m, "e-0001.json"), `{"seq":1,"state":"ACCEPTED"}`); }
  await buildRelease({ repo: REPO, commit: TARGET, outDir: rel });
  const b = {}; for (const k of ["deploy", "enable", "recovery"]) { b[k] = path.join(root, `${k}.sh`); const r = gen(k, rel, b[k], root); assert.equal(r.status, 0, r.stderr); }
  return { root, rel, b, T: path.join(D, "toolbox/agentMailboxV1.js"), D, store, BK: path.join(root, "var/lib/nyxa-admin/backup-mailbox-v2"), MARK: path.join(store, ".v2-states-enabled"), newSha: JSON.parse(fs.readFileSync(path.join(rel, "release-manifest.json"))).files[0].sha256 };
}
const addV2Event = (c, name = "a") => { const m = path.join(c.store, "m-" + name.repeat(32)); fs.mkdirSync(m, { recursive: true }); fs.writeFileSync(path.join(m, "e-0001.json"), '{"seq":1,"state":"ACKNOWLEDGED"}'); };

test("DEPLOY: apply takes a restorable full store snapshot, installs the release (v2 states OFF), verify + first-acceptance clean, rollback restores exact old bytes", async () => {
  const c = await setup(), oldSha = sha(c.T); assert.match(oldSha, /^98be58105239d68f/);
  const a = sh(c.b.deploy, "--apply"); assert.equal(a.status, 0, a.stdout + a.stderr); assert.match(a.stdout, /SNAPSHOT_OK files=6 /); assert.match(a.stdout, /MBV2_APPLIED/);
  assert.equal(sha(c.T), c.newSha); assert.ok(fs.existsSync(path.join(c.BK, "store.tar")) && fs.existsSync(path.join(c.BK, "store.manifest")));
  assert.match(sh(c.b.deploy, "--verify").stdout, /MBV2_VERIFIED v2_state_events=0 marker=absent/);
  assert.match(sh(c.b.deploy, "--verify-first-acceptance").stdout, /MBV2_FIRST_ACCEPTANCE_CLEAN/);
  assert.equal(sh(c.b.deploy, "--apply").status, 3, "second apply refused");
  assert.match(sh(c.b.deploy, "--rollback").stdout, /MBV2_ROLLED_BACK/); assert.equal(sha(c.T), oldSha);
});
test("DEPLOY: a damaged snapshot is detected by verify; a drifted input aborts before anything is touched", async () => {
  const c = await setup(); assert.equal(sh(c.b.deploy, "--apply").status, 0);
  fs.appendFileSync(path.join(c.BK, "store.tar"), "x"); assert.match(sh(c.b.deploy, "--verify").stdout, /MBV2_SNAPSHOT_BROKEN/);
  const c2 = await setup(), before = sha(c2.T); fs.appendFileSync(path.join(c2.D, "server.js"), "// drift\n");
  const r = sh(c2.b.deploy, "--apply"); assert.equal(r.status, 4); assert.match(r.stdout, /MBV2_INPUT_DRIFT server.js/); assert.equal(sha(c2.T), before); assert.equal(fs.existsSync(c2.BK), false);
  const c3 = await setup(); fs.appendFileSync(c3.T, "// drift\n"); assert.match(sh(c3.b.deploy, "--apply").stdout, /MBV2_INPUT_DRIFT toolbox\/agentMailboxV1.js/);
  const c4 = await setup(); addV2Event(c4); assert.match(sh(c4.b.deploy, "--apply").stdout, /v2 state events present/);
});
test("DEPLOY: automatic rollback has NO override: refused (exit 9) as soon as a v2 state event exists or the marker is present", async () => {
  const c = await setup(); assert.equal(sh(c.b.deploy, "--apply").status, 0);
  addV2Event(c); const r = sh(c.b.deploy, "--rollback"); assert.equal(r.status, 9); assert.match(r.stdout, /v2_state_events=1.*recovery bundle/); assert.equal(sha(c.T), c.newSha);
  assert.equal(sh(c.b.deploy, "--rollback", "--accept-broken-v2-states").status, 9, "the old override flag does not exist any more");
  assert.match(sh(c.b.deploy, "--verify-first-acceptance").stdout, /NOT_CLEAN/);
  const c2 = await setup(); assert.equal(sh(c2.b.deploy, "--apply").status, 0); fs.writeFileSync(c2.MARK, "x"); assert.equal(sh(c2.b.deploy, "--rollback").status, 9);
});
test("ENABLE: needs the deployed release + a valid snapshot, takes a fresh snapshot, creates the root-owned marker; its rollback switches v2 off again", { skip: !ROOT && "needs root for the root-owned marker" }, async () => {
  const c = await setup(); assert.equal(sh(c.b.enable, "--apply").status, 4, "enable before deploy refused");
  assert.equal(sh(c.b.deploy, "--apply").status, 0);
  const e = sh(c.b.enable, "--apply"); assert.equal(e.status, 0, e.stdout + e.stderr); assert.match(e.stdout, /label=before-enable/); assert.match(e.stdout, /MBV2_V2_ENABLED/);
  assert.match(sh(c.b.enable, "--verify").stdout, /MBV2_V2_VERIFIED/); assert.equal(fs.statSync(c.MARK).uid, 0);
  assert.equal(sh(c.b.enable, "--apply").status, 3, "already enabled");
  assert.equal(sh(c.b.deploy, "--rollback").status, 9, "with the marker present the module rollback is refused");
  assert.match(sh(c.b.enable, "--rollback").stdout, /MBV2_V2_DISABLED/); assert.equal(fs.existsSync(c.MARK), false);
  assert.match(sh(c.b.deploy, "--rollback").stdout, /MBV2_ROLLED_BACK/);
});
test("RECOVERY: separate bundle restores the old module although v2 events exist; records and keeps every event file; marker off", { skip: !ROOT && "needs root" }, async () => {
  const c = await setup(), oldSha = sha(c.T); assert.equal(sh(c.b.deploy, "--apply").status, 0); assert.equal(sh(c.b.enable, "--apply").status, 0); addV2Event(c, "b");
  assert.equal(sh(c.b.deploy, "--rollback").status, 9);
  const r = sh(c.b.recovery, "--apply"); assert.equal(r.status, 0, r.stdout + r.stderr); assert.match(r.stdout, /MBV2_RECOVERED v2_event_files=1/);
  assert.equal(sha(c.T), oldSha); assert.equal(fs.existsSync(c.MARK), false);
  assert.ok(fs.existsSync(path.join(c.store, "m-" + "b".repeat(32), "e-0001.json")), "nothing deleted");
  assert.match(fs.readFileSync(path.join(c.BK, "recovery-record"), "utf8"), /^v2_state_event_files=1\n[0-9a-f]{64}  .*e-0001\.json/);
  assert.match(sh(c.b.recovery, "--verify").stdout, /MBV2_RECOVERY_VERIFIED/); assert.equal(sh(c.b.recovery, "--apply").status, 3);
});
test("BUNDLE GENERATOR: refuses when the artifact differs from the manifest; same inputs give identical bundles", async () => {
  const c = await setup(); const o1 = path.join(c.root, "x1.sh"), o2 = path.join(c.root, "x2.sh");
  assert.equal(gen("deploy", c.rel, o1, c.root).status, 0); assert.equal(gen("deploy", c.rel, o2, c.root).status, 0); assert.equal(sha(o1), sha(o2));
  fs.appendFileSync(path.join(c.rel, "dist/toolbox/agentMailboxV1.js"), "// x\n"); const r = gen("deploy", c.rel, path.join(c.root, "b2.sh"), c.root); assert.notEqual(r.status, 0); assert.match(r.stderr, /artifact != manifest/);
});

// ---- Codex review MAILBOX-DRIFT-01 (m-e64d024e): regression tests for the three HIGH bundle findings ----
const withShim = (name, script) => { const d = fs.mkdtempSync(path.join(os.tmpdir(), "shim-")); fs.writeFileSync(path.join(d, name), `#!/bin/bash\n${script}\n`, { mode: 0o755 }); return { PATH: `${d}:${process.env.PATH}` }; };
const shE = (f, env, ...a) => spawnSync("bash", [f, ...a], { encoding: "utf8", env: { ...process.env, ...env } });
test("CODEX HIGH snapshot completeness: a message written AFTER the tar run makes the snapshot fail (both directions compared), nothing is installed", async () => {
  const c = await setup(), before = sha(c.T);
  const env = withShim("tar", `/usr/bin/tar "$@"; rc=$?; case " $* " in *" -cf "*) mkdir -p "${"${STORE}"}/m-ffffffffffffffffffffffffffffffff" && echo '{"late":1}' > "${"${STORE}"}/m-ffffffffffffffffffffffffffffffff/message.json";; esac; exit $rc`.replaceAll("${STORE}", c.store));
  const r = shE(c.b.deploy, env, "--apply"); assert.notEqual(r.status, 0); assert.match(r.stdout, /snapshot differs from the live store/); assert.equal(sha(c.T), before, "module untouched"); assert.equal(fs.existsSync(c.BK), true, "backup dir may remain but no install happened");
  assert.match(r.stdout, /STOP /, "consumers were stopped (quiesced) before the snapshot"); assert.match(r.stdout, /MBV2_RESUME/, "and are resumed on the failure path");
});
test("CODEX HIGH fail closed: an unreadable event is NOT zero events (rollback refused, deploy precondition fails)", async () => {
  const c = await setup(); assert.equal(sh(c.b.deploy, "--apply").status, 0);
  const env = withShim("grep", `if [[ "$*" == *"ACKNOWLEDGED|SUPERSEDED"* ]]; then exit 2; fi; exec /usr/bin/grep "$@"`);
  const r = shE(c.b.deploy, env, "--rollback"); assert.equal(r.status, 9); assert.match(r.stdout, /v2_state_events=ERR/); assert.equal(sha(c.T), c.newSha);
  const c2 = await setup(); const r2 = shE(c2.b.deploy, env, "--apply"); assert.notEqual(r2.status, 0); assert.equal(fs.existsSync(c2.BK), false, "scan failure before any backup");
});
test("CODEX HIGH rollback is quiesced: consumers are stopped BEFORE the scan, and resumed after a refusal", async () => {
  const c = await setup(); assert.equal(sh(c.b.deploy, "--apply").status, 0); addV2Event(c);
  const r = sh(c.b.deploy, "--rollback"); assert.equal(r.status, 9); assert.ok(r.stdout.indexOf("STOP ") >= 0 && r.stdout.indexOf("STOP ") < r.stdout.indexOf("MBV2_ROLLBACK_REFUSED"), "stop precedes the decision"); assert.match(r.stdout, /MBV2_RESUME/);
});
test("CODEX HIGH recovery: record is verified by content (tamper and late v2 event are detected) and the apply is resumable", { skip: !ROOT && "needs root" }, async () => {
  const c = await setup(); assert.equal(sh(c.b.deploy, "--apply").status, 0); assert.equal(sh(c.b.enable, "--apply").status, 0); addV2Event(c, "b");
  const r = sh(c.b.recovery, "--apply"); assert.equal(r.status, 0, r.stdout + r.stderr); assert.match(r.stdout, /STOP /); assert.match(sh(c.b.recovery, "--verify").stdout, /MBV2_RECOVERY_VERIFIED/);
  assert.equal(sh(c.b.recovery, "--apply").status, 3, "done marker: second run refused");
  addV2Event(c, "c"); const late = sh(c.b.recovery, "--verify"); assert.equal(late.status, 1); assert.match(late.stdout, /MBV2_RECORD_INCOMPLETE/);
  fs.rmSync(path.join(c.store, "m-" + "c".repeat(32)), { recursive: true }); assert.match(sh(c.b.recovery, "--verify").stdout, /MBV2_RECOVERY_VERIFIED/);
  fs.writeFileSync(path.join(c.store, "m-" + "b".repeat(32), "e-0001.json"), '{"seq":1,"state":"SUPERSEDED"}'); const t = sh(c.b.recovery, "--verify"); assert.equal(t.status, 1); assert.match(t.stdout, /MBV2_RECORD_HASH_MISMATCH/);
  const c2 = await setup(); assert.equal(sh(c2.b.deploy, "--apply").status, 0); assert.equal(sh(c2.b.enable, "--apply").status, 0); addV2Event(c2, "b");
  fs.mkdirSync(c2.BK, { recursive: true }); assert.equal(sh(c2.b.recovery, "--apply").status, 0);
  fs.rmSync(path.join(c2.BK, "recovery-done")); fs.writeFileSync(c2.T, fs.readFileSync(path.join(c2.BK, "agentMailboxV1.js")));   // simulated: restore done, restart failed before "done"
  const resume = sh(c2.b.recovery, "--apply"); assert.equal(resume.status, 0, resume.stdout); assert.match(resume.stdout, /MBV2_RECOVERY_RESUME/); assert.ok(fs.existsSync(path.join(c2.BK, "recovery-done")));
});
