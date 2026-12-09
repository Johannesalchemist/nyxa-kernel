// H6 runner isolation: positive + negative tests for all three layers that can be exercised without root
// (layer 1 = unit directives, asserted statically here and probed live by the bundle's --verify; layer 2 = tool deny rules +
// per-job work dir; layer 3 = credential scan). Lessons: docs/LESSONS-mailbox-worker.md (L-H6).
import test from "node:test"; import assert from "node:assert/strict";
import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { claudeArgs, denyRules, DENY_ROOTS, jobWorkdir, spawnRun, runOnce } from "./runner-claude.mjs";
const here = path.dirname(new URL(import.meta.url).pathname);
const scratch = () => fs.mkdtempSync(path.join(os.tmpdir(), "h6-"));

test("H6 layer 2 POS/NEG: tool deny rules cover credentials, /proc, /etc, spool and runtime for every allowed tool", () => {
  const rules = denyRules(); const settings = JSON.parse(claudeArgs("/tmp/x")[claudeArgs("/tmp/x").indexOf("--settings") + 1]);
  assert.deepEqual(settings.permissions.deny, rules);
  for (const t of ["Read", "Grep", "Glob"]) for (const r of ["/var/lib", "/proc", "/etc", "/run", "/root", "/home", "/opt"]) assert.ok(rules.includes(`${t}(/${r}/**)`), `${t} ${r}`);
  // the credentials file and the spool are covered by /var/lib; the work dir (PrivateTmp) is NOT denied, so the tools still work
  assert.ok(!DENY_ROOTS.some((r) => "/tmp/nyxa-claude-job-x".startsWith(r + "/")));
});
test("H6 POS: per-job work dir is fresh, empty, 0700, unique and outside the home", () => {
  const b = scratch(); const a = jobWorkdir(b), c = jobWorkdir(b);
  assert.notEqual(a, c); assert.equal(fs.readdirSync(a).length, 0); assert.equal(fs.statSync(a).mode & 0o777, 0o700);
  assert.ok(!a.startsWith("/var/lib/nyxa-claude"));
});
test("H6 NEG: symlinked base (redirect to credentials) is refused; traversal in the base is normalised away", () => {
  const b = scratch(); const target = scratch(); const link = path.join(b, "evil"); fs.symlinkSync(target, link);
  assert.throws(() => jobWorkdir(link), /symlink/);
  const d = jobWorkdir(path.join(b, "sub", "..")); assert.equal(path.dirname(d), fs.realpathSync(b));
});
test("H6 POS/NEG: runOnce gives each job its own empty work dir and removes it afterwards, also on failure", async () => {
  const root = scratch(); const cfg = { jobs: path.join(root, "j"), results: path.join(root, "r"), home: path.join(root, "h"), tmp: path.join(root, "t"),
    maxJobs: 3, keep: 100, timeoutMs: 1000, heartbeatMs: 1000 };
  for (const d of [cfg.jobs, cfg.results, cfg.home, cfg.tmp]) fs.mkdirSync(d, { recursive: true });
  const ids = ["a", "b"].map((c) => "m-" + c.repeat(32));
  ids.forEach((id, i) => fs.writeFileSync(path.join(cfg.jobs, id + ".json"), JSON.stringify({ message_id: id, nonce: "n" + i, from: "x", task_id: "t", body: "b", leased_at: String(i) })));
  const seen = [];
  await runOnce(cfg, async (args, input, env, ms, cwd) => { seen.push(cwd); assert.equal(fs.readdirSync(cwd).length, 0); assert.ok(args.includes(cwd));
    assert.deepEqual(Object.keys(env).sort(), ["DISABLE_AUTOUPDATER", "HOME", "PATH"]); if (seen.length === 2) throw new Error("crash"); return { status: 0, stdout: "ok" }; }).catch(() => undefined);
  assert.equal(seen.length, 2); assert.notEqual(seen[0], seen[1]);
  assert.equal(fs.readdirSync(cfg.tmp).length, 0, "work dirs removed even after a crash");
});
test("H6 NEG: a real child sees only stdin/stdout/stderr content and exactly the given environment", async () => {
  const s = path.join(scratch(), "secret"); fs.writeFileSync(s, "TOPSECRET-H6"); const fd = fs.openSync(s, "r");
  process.env.H6_LEAK = "TOPSECRET-ENV";
  const code = `const fs=require("fs"),b=Buffer.alloc(256);let hit=[];for(let f=3;f<128;f++){try{const n=fs.readSync(f,b,0,256,0);if(b.subarray(0,n).toString().includes("TOPSECRET"))hit.push(f)}catch{}}` +
    `process.stdout.write(JSON.stringify({hit,env:Object.keys(process.env).filter(k=>k!=="PATH")}))`;
  const r = await spawnRun(process.execPath)(["-e", code], "", { PATH: "/usr/bin:/bin" }, 10_000, scratch());
  fs.closeSync(fd); delete process.env.H6_LEAK;
  const o = JSON.parse(r.stdout); assert.deepEqual(o.hit, []); assert.deepEqual(o.env, []);
});
test("H6 layer 1 (static): runner unit enforces fs, network, socket, capability and syscall limits", () => {
  const u = fs.readFileSync(path.join(here, "systemd", "nyxa-claude-runner.service"), "utf8");
  for (const d of ["User=nyxa-claude", "NoNewPrivileges=yes", "ProtectSystem=strict", "ProtectHome=yes", "PrivateTmp=yes", "ProtectProc=invisible",
    "PrivateDevices=yes", "CapabilityBoundingSet=\n", "RestrictNamespaces=yes", "SystemCallFilter=@system-service", "RestrictAddressFamilies=AF_INET AF_INET6",
    "IPAddressDeny=localhost", "100.64.0.0/10", "TemporaryFileSystem=/var/lib:ro", "-/run/docker.sock", "-/run/dbus", "-/root", "-/etc/nyxa-agent-channels.json"])
    assert.ok(u.includes(d), d);
  assert.doesNotMatch(u, /AF_UNIX/); assert.doesNotMatch(u, /^AmbientCapabilities=\S/m);
  assert.doesNotMatch(u, /BindPaths=.*\/var\/lib\/nyxa-claude-spool\/jobs/, "jobs stay read-only");
});
test("EPIPE regression: child exits before reading a large stdin; parent survives and reports the exit status", async () => {
  const r = await spawnRun(process.execPath)(["-e", "process.exit(3)"], "x".repeat(4 * 1024 * 1024), { PATH: "/usr/bin:/bin" }, 10_000, scratch());
  assert.equal(r.status, 3);
});
