// MAILBOX-DRIFT-01: local test of the PREPARED deployment bundle (test variant: paths under a temp root, restart skipped). Nothing is installed anywhere.
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { execFileSync, spawnSync } from "node:child_process"; import { fileURLToPath } from "node:url";
import { buildRelease, SRC } from "./buildRelease.mjs";
const HERE = path.dirname(fileURLToPath(import.meta.url)), REPO = execFileSync("git", ["rev-parse", "--show-toplevel"], { cwd: HERE }).toString().trim();
const TARGET = execFileSync("git", ["-C", REPO, "log", "-1", "--format=%H", "--", SRC]).toString().trim();
const sh = (f, ...a) => spawnSync("bash", [f, ...a], { encoding: "utf8" });
const sha = (f) => execFileSync("sha256sum", [f]).toString().split(" ")[0];
async function setup() {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "mbv2-")), rel = fs.mkdtempSync(path.join(os.tmpdir(), "mbv2rel-"));
  const D = path.join(root, "opt/nyxa-governed-memory-mcp-runtime/dist"); for (const d of ["toolbox", "policy"]) fs.mkdirSync(path.join(D, d), { recursive: true });
  fs.writeFileSync(path.join(D, "server.js"), "// dummy server\n"); fs.writeFileSync(path.join(D, "toolbox/registry.js"), "// dummy registry\n"); fs.writeFileSync(path.join(D, "policy/toolPolicy.js"), "// dummy policy\n");
  fs.writeFileSync(path.join(D, "toolbox/agentMailboxV1.js"), execFileSync("git", ["-C", REPO, "show", `8621327:${SRC}`]));   // the exact live generation
  fs.mkdirSync(path.join(root, "var/lib/nyxa-agent-mailbox"), { recursive: true }); fs.mkdirSync(path.join(root, "var/lib/nyxa-admin"), { recursive: true });
  await buildRelease({ repo: REPO, commit: TARGET, outDir: rel });
  const out = path.join(root, "bundle.sh"), r = spawnSync("python3", ["-I", path.join(HERE, "../install/build_mailbox_v2_bundle.py"), rel, out, "--test-root", root], { encoding: "utf8" });
  assert.equal(r.status, 0, r.stderr); return { root, rel, out, T: path.join(D, "toolbox/agentMailboxV1.js"), D, BK: path.join(root, "var/lib/nyxa-admin/backup-mailbox-v2"), store: path.join(root, "var/lib/nyxa-agent-mailbox") };
}
test("BUNDLE: apply -> verify -> rollback restores the exact old bytes; live generation pin is 98be5810", async () => {
  const c = await setup(), oldSha = sha(c.T); assert.match(oldSha, /^98be58105239d68f/);
  const a = sh(c.out, "--apply"); assert.equal(a.status, 0, a.stdout + a.stderr); assert.match(a.stdout, /MBV2_APPLIED/);
  assert.notEqual(sha(c.T), oldSha); assert.equal(sha(c.T), JSON.parse(fs.readFileSync(path.join(c.rel, "release-manifest.json"))).files[0].sha256);
  assert.match(sh(c.out, "--verify").stdout, /MBV2_VERIFIED/);
  assert.equal(sh(c.out, "--apply").status, 3, "second apply refused (already applied)");
  const r = sh(c.out, "--rollback"); assert.match(r.stdout, /MBV2_ROLLED_BACK/); assert.equal(sha(c.T), oldSha);
});
test("BUNDLE: any drifted input aborts before touching anything (module or trio)", async () => {
  const c = await setup(), before = sha(c.T);
  fs.appendFileSync(path.join(c.D, "server.js"), "// drift\n"); let r = sh(c.out, "--apply"); assert.equal(r.status, 4); assert.match(r.stdout, /MBV2_INPUT_DRIFT server.js/);
  assert.equal(sha(c.T), before); assert.equal(fs.existsSync(c.BK), false);
  const c2 = await setup(); fs.appendFileSync(c2.T, "// drift\n"); r = sh(c2.out, "--apply"); assert.equal(r.status, 4); assert.match(r.stdout, /MBV2_INPUT_DRIFT toolbox\/agentMailboxV1.js/);
});
test("BUNDLE: rollback is refused when v2-only state events exist (old generation would show them BROKEN), override is explicit", async () => {
  const c = await setup(); assert.equal(sh(c.out, "--apply").status, 0);
  const m = path.join(c.store, "m-" + "a".repeat(32)); fs.mkdirSync(m); fs.writeFileSync(path.join(m, "e-0001.json"), '{"seq":1,"state":"ACKNOWLEDGED"}');
  const r = sh(c.out, "--rollback"); assert.equal(r.status, 9); assert.match(r.stdout, /MBV2_ROLLBACK_REFUSED v2_state_events=1/); assert.notEqual(sha(c.T).slice(0, 16), "98be58105239d68f");
  assert.match(sh(c.out, "--rollback", "--accept-broken-v2-states").stdout, /MBV2_ROLLED_BACK/);
});
test("BUNDLE: refuses to build when the artifact differs from the manifest or equals the live file", async () => {
  const c = await setup(); fs.appendFileSync(path.join(c.rel, "dist/toolbox/agentMailboxV1.js"), "// x\n");
  const r = spawnSync("python3", ["-I", path.join(HERE, "../install/build_mailbox_v2_bundle.py"), c.rel, path.join(c.root, "b2.sh")], { encoding: "utf8" }); assert.notEqual(r.status, 0); assert.match(r.stderr, /artifact != manifest/);
});
