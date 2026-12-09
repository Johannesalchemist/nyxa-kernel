// H6 runner isolation: positive + negative tests for all three layers that can be exercised without root
// (layer 1 = unit directives, asserted statically here and probed live by the bundle's --verify; layer 2 = tool deny rules +
// per-job work dir; layer 3 = credential scan). Lessons: docs/LESSONS-mailbox-worker.md (L-H6).
import test from "node:test"; import assert from "node:assert/strict";
import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { claudeArgs, denyRules, DENY_ROOTS, jobWorkdir, spawnRun, runOnce, PLACEHOLDER_TOKEN, leaksAny, startForwarder } from "./runner-claude.mjs";
import net from "node:net";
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
    assert.equal(env.CLAUDE_CODE_OAUTH_TOKEN, PLACEHOLDER_TOKEN); assert.match(env.ANTHROPIC_BASE_URL, /^http:\/\/127\.0\.0\.1:\d+$/);
    assert.ok(!env.HOME.startsWith(cfg.home) && env.HOME !== cwd, "per-job HOME, not the service home"); for (const k of Object.keys(env)) assert.ok(!/KEY|SECRET|PASSWORD/.test(k) || k === "CLAUDE_CODE_OAUTH_TOKEN", k); if (seen.length === 2) throw new Error("crash"); return { status: 0, stdout: "ok" }; }).catch(() => undefined);
  assert.equal(seen.length, 2); assert.notEqual(seen[0], seen[1]);
  assert.equal(fs.readdirSync(cfg.tmp).length, 0, "work and home dirs removed even after a crash");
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
test("H6 layer 1 (static): runner unit has no network, no credential, no home; only spool, results and the proxy socket", () => {
  const u = fs.readFileSync(path.join(here, "systemd", "nyxa-claude-runner.service"), "utf8");
  for (const d of ["User=nyxa-claude", "NoNewPrivileges=yes", "ProtectSystem=strict", "ProtectHome=yes", "PrivateTmp=yes", "ProtectProc=invisible",
    "PrivateDevices=yes", "CapabilityBoundingSet=\n", "RestrictNamespaces=yes", "SystemCallFilter=@system-service", "PrivateNetwork=yes", "IPAddressDeny=any",
    "TemporaryFileSystem=/var/lib:ro", "TemporaryFileSystem=/run:ro", "BindPaths=/var/lib/nyxa-claude-spool/results /run/nyxa-claude-proxy",
    "BindReadOnlyPaths=/var/lib/nyxa-claude-spool/jobs", "Requires=nyxa-claude-proxy.service", "-/etc/nyxa-agent-channels.json"])
    assert.ok(u.includes(d), d);
  assert.doesNotMatch(u, /^BindPaths=.*\/var\/lib\/nyxa-claude(\s|$)/m, "service home (credentials) not mounted");
  assert.doesNotMatch(u, /nyxa-claude-cred/, "runner never sees the credential store"); assert.doesNotMatch(u, /^AmbientCapabilities=\S/m);
});
test("H6 layer 1 (static): proxy unit is a different UID, sees only its token, cannot reach loopback/LAN/tailnet", () => {
  const u = fs.readFileSync(path.join(here, "systemd", "nyxa-claude-proxy.service"), "utf8");
  for (const d of ["User=nyxa-claude-cred", "Group=nyxa-claude-proxy", "RuntimeDirectoryMode=0750", "BindReadOnlyPaths=/var/lib/nyxa-claude-cred/oauth-token",
    "TemporaryFileSystem=/var/lib:ro", "IPAddressDeny=localhost", "100.64.0.0/10", "CapabilityBoundingSet=\n", "NoNewPrivileges=yes", "ProtectSystem=strict"])
    assert.ok(u.includes(d), d);
  assert.doesNotMatch(u, /User=nyxa-claude\n/); assert.doesNotMatch(u, /nyxa-claude-spool/, "proxy never sees jobs or results");
});
test("EPIPE regression: child exits before reading a large stdin; parent survives and reports the exit status", async () => {
  const r = await spawnRun(process.execPath)(["-e", "process.exit(3)"], "x".repeat(4 * 1024 * 1024), { PATH: "/usr/bin:/bin" }, 10_000, scratch());
  assert.equal(r.status, 3);
});

const S = "sk-ant-oat01-" + "Q".repeat(40);
test("H6 v2 NEG: encoded credentials (base64, base64url, hex, URL) and secrets inside base64 runs are detected", () => {
  for (const t of [S, Buffer.from(S).toString("base64"), Buffer.from(S).toString("base64url"), Buffer.from(S).toString("hex"), encodeURIComponent(S),
    "x " + Buffer.from("token=" + S).toString("base64") + " y"]) assert.ok(leaksAny(t, [S]), t.slice(0, 30));
  assert.ok(leaksAny(Buffer.from("sk-ant-oat01-ABCDEFGHIJKLMNOPQRSTUVWX").toString("base64"), []), "pattern inside base64 without a known secret");
  assert.ok(!leaksAny("harmless answer with sha 0123456789abcdef0123456789abcdef", [S]));
});
test("H6 v2 NEG: a credential on stderr withholds even a SUCCESSFUL result; no proxy -> no model call", async () => {
  const root = scratch(); const cfg = { jobs: path.join(root, "j"), results: path.join(root, "r"), home: path.join(root, "h"), tmp: path.join(root, "t"), maxJobs: 3, keep: 100, timeoutMs: 1000, heartbeatMs: 1000 };
  for (const d of [cfg.jobs, cfg.results, cfg.home, cfg.tmp]) fs.mkdirSync(d, { recursive: true });
  const id = "m-" + "c".repeat(32), id2 = "m-" + "d".repeat(32);
  fs.writeFileSync(path.join(cfg.jobs, id + ".json"), JSON.stringify({ message_id: id, nonce: "n", from: "x", task_id: "t", body: "b", leased_at: "1" }));
  const fakeFw = async () => ({ port: 1, close: async () => undefined });
  await runOnce(cfg, async () => ({ status: 0, stdout: "fine", stderr: "debug " + Buffer.from(S).toString("base64") }), fakeFw);
  const r = fs.readFileSync(path.join(cfg.results, id + ".json"), "utf8"); assert.match(r, /withheld/); assert.ok(!r.includes("fine") && !r.includes("Q".repeat(20)));
  fs.writeFileSync(path.join(cfg.jobs, id2 + ".json"), JSON.stringify({ message_id: id2, nonce: "n2", from: "x", task_id: "t", body: "b", leased_at: "2" }));
  let called = false; await runOnce(cfg, async () => { called = true; return { status: 0, stdout: "x" }; }, async () => { throw new Error("ENOENT"); });
  assert.equal(called, false); assert.match(fs.readFileSync(path.join(cfg.results, id2 + ".json"), "utf8"), /proxy_unavailable/);
});
test("H6 v2 POS: the loopback forwarder relays to the proxy Unix socket only", async () => {
  const d = scratch(); const sock = path.join(d, "api.sock");
  const srv = net.createServer((c) => c.end("PROXY-OK")); await new Promise((r) => srv.listen(sock, r));
  const fw = await startForwarder(sock);
  const got = await new Promise((resolve) => { const c = net.connect(fw.port, "127.0.0.1"); let b = ""; c.on("data", (x) => { b += x; }); c.on("close", () => resolve(b)); });
  assert.equal(got, "PROXY-OK"); await fw.close(); srv.close();
});
