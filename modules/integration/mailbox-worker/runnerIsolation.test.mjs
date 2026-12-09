// H6 runner isolation: positive + negative tests for all three layers that can be exercised without root
// (layer 1 = unit directives, asserted statically here and probed live by the bundle's --verify; layer 2 = tool deny rules +
// per-job work dir; layer 3 = credential scan). Lessons: docs/LESSONS-mailbox-worker.md (L-H6).
import test from "node:test"; import assert from "node:assert/strict";
import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { claudeArgs, denyRules, DENY_ROOTS, jobWorkdir, spawnRun, runOnce, socketRun, PLACEHOLDER_TOKEN, leaksAny, startForwarder } from "./runner-claude.mjs";
import { runCli, streamScanner, CLI } from "./cliSandbox.mjs"; import { spawn } from "node:child_process";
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
test("H6 POS/NEG: the CLI unit gives each job its own empty work dir + HOME, placeholder token, and removes both, also on failure", async () => {
  const tmp = scratch(); const seen = []; const fw = async () => ({ port: 4242, close: async () => undefined });
  const fake = (code, stdoutText = "ok") => (bin, args, o) => { seen.push(o); assert.equal(fs.readdirSync(o.cwd).length, 0); assert.ok(args.includes(o.cwd));
    assert.equal(o.env.CLAUDE_CODE_OAUTH_TOKEN, PLACEHOLDER_TOKEN); assert.equal(o.env.ANTHROPIC_BASE_URL, "http://127.0.0.1:4242"); assert.notEqual(o.env.HOME, o.cwd);
    const c = spawn(process.execPath, ["-e", `process.stdout.write(${JSON.stringify(stdoutText)});process.exit(${code})`], { stdio: ["pipe", "pipe", "pipe"] }); return c; };
  const r1 = await runCli({ prompt: "p", timeoutMs: 5000 }, { cfg: { ...CLI }, spawnFn: fake(0), forward: fw, tmp }); assert.equal(r1.status, 0); assert.equal(r1.stdout, "ok");
  const r2 = await runCli({ prompt: "p", timeoutMs: 5000 }, { cfg: { ...CLI }, spawnFn: fake(3), forward: fw, tmp }); assert.equal(r2.status, 3);
  assert.notEqual(seen[0].cwd, seen[1].cwd); assert.equal(fs.readdirSync(tmp).length, 0, "work and home dirs removed");
  const r3 = await runCli({ prompt: "p" }, { cfg: { ...CLI }, spawnFn: fake(0), forward: async () => { throw new Error("ENOENT"); }, tmp });
  assert.equal(r3.stderr, "proxy_unavailable"); assert.equal(seen.length, 2, "no proxy -> CLI never started");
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
test("H6 layer 1 (static): runner unit has no network, no credential, no home, no proxy; only spool, results and the CLI socket", () => {
  const u = fs.readFileSync(path.join(here, "systemd", "nyxa-claude-runner.service"), "utf8");
  for (const d of ["User=nyxa-claude", "NoNewPrivileges=yes", "ProtectSystem=strict", "ProtectHome=yes", "PrivateTmp=yes", "ProtectProc=invisible",
    "PrivateDevices=yes", "CapabilityBoundingSet=\n", "RestrictNamespaces=yes", "SystemCallFilter=@system-service", "PrivateNetwork=yes", "IPAddressDeny=any",
    "RestrictAddressFamilies=AF_UNIX\n", "TemporaryFileSystem=/var/lib:ro", "TemporaryFileSystem=/run:ro", "BindPaths=/var/lib/nyxa-claude-spool/results /run/nyxa-claude-cli",
    "BindReadOnlyPaths=/var/lib/nyxa-claude-spool/jobs", "Requires=nyxa-claude-cli.socket", "-/etc/nyxa-agent-channels.json"])
    assert.ok(u.includes(d), d);
  assert.doesNotMatch(u, /^BindPaths=.*\/var\/lib\/nyxa-claude(\s|$)/m); assert.doesNotMatch(u, /nyxa-claude-cred|nyxa-claude-proxy/); assert.doesNotMatch(u, /^AmbientCapabilities=\S/m);
});
test("H6 v3 layer 1 (static): CLI unit = own UID per connection; sees neither spool, results nor credentials; only the proxy socket", () => {
  const u = fs.readFileSync(path.join(here, "systemd", "nyxa-claude-cli@.service"), "utf8"), k = fs.readFileSync(path.join(here, "systemd", "nyxa-claude-cli.socket"), "utf8");
  for (const d of ["User=nyxa-claude-cli", "SupplementaryGroups=nyxa-claude-proxy", "StandardInput=socket", "StandardOutput=socket", "StandardError=null", "PrivateNetwork=yes",
    "IPAddressDeny=any", "TemporaryFileSystem=/var/lib:ro", "TemporaryFileSystem=/run:ro", "BindPaths=/run/nyxa-claude-proxy\n", "KillMode=control-group", "RuntimeMaxSec=", "CapabilityBoundingSet=\n"])
    assert.ok(u.includes(d), d);
  assert.doesNotMatch(u, /nyxa-claude-spool|nyxa-claude-cred|User=nyxa-claude\n/);
  for (const d of ["Accept=yes", "SocketGroup=nyxa-claude", "SocketMode=0660", "ListenStream=/run/nyxa-claude-cli/run.sock"]) assert.ok(k.includes(d), d);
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
test("H6 v3 NEG: a leak flagged by the CLI side, or found on stderr, withholds even a SUCCESSFUL result; CLI down -> no result text", async () => {
  const root = scratch(); const cfg = { jobs: path.join(root, "j"), results: path.join(root, "r"), home: path.join(root, "h"), maxJobs: 3, keep: 100, timeoutMs: 1000, heartbeatMs: 1000 };
  for (const d of [cfg.jobs, cfg.results, cfg.home]) fs.mkdirSync(d, { recursive: true });
  const job = (c, n) => { const id = "m-" + c.repeat(32); fs.writeFileSync(path.join(cfg.jobs, id + ".json"), JSON.stringify({ message_id: id, nonce: n, from: "x", task_id: "t", body: "b", leased_at: n })); return id; };
  const a = job("c", "1"); await runOnce(cfg, async () => ({ status: 0, stdout: "fine", stderr: "", leak: true }));
  const b = job("d", "2"); await runOnce(cfg, async () => ({ status: 0, stdout: "fine", stderr: "debug " + Buffer.from(S).toString("base64") }));
  for (const id of [a, b]) { const r = fs.readFileSync(path.join(cfg.results, id + ".json"), "utf8"); assert.match(r, /withheld/); assert.ok(!r.includes("fine")); }
  const c = job("e", "3"); await runOnce(cfg, socketRun(path.join(root, "no.sock")));
  assert.match(fs.readFileSync(path.join(cfg.results, c + ".json"), "utf8"), /cli_unavailable/);
});
test("H6 v3 NEG (m-c7119c0d): an encoded marker split at ANY chunk boundary is still found (all base64/hex alignments, partial %XX)", () => {
  const tok = "sk-ant-oat01-" + "Q".repeat(40);
  for (const enc of [Buffer.from("zz" + tok).toString("base64"), Buffer.from("z" + tok).toString("hex"), [...tok].map((c) => "%" + c.charCodeAt(0).toString(16)).join("")]) {
    const text = "x".repeat(3000) + enc + "y".repeat(50);
    for (let cut = 2990; cut <= 3000 + enc.length + 5; cut++) {   // m-b8614b8e LOW: every cut position, not a sample
      const sc = streamScanner(10); sc.push(text.slice(0, cut)); sc.push(text.slice(cut)); assert.equal(sc.hit, true, `cut ${cut} ${enc.slice(0, 8)}`);
    }
  }
});
test("H6 v3 NEG (Codex MEDIUM): a marker AFTER the stderr/stdout keep limit is still detected (full-stream scan, also hex/URL/base64)", () => {
  for (const enc of [(x) => x, (x) => Buffer.from(x).toString("base64"), (x) => Buffer.from(x).toString("hex"), (x) => encodeURIComponent(x)]) {
    const sc = streamScanner(1024); for (let i = 0; i < 200; i++) sc.push("noise ".repeat(20)); sc.push("late " + enc(S));
    assert.ok(sc.hit, "late marker"); assert.ok(sc.truncated); assert.equal(sc.kept.length, 1024); }
  const split = streamScanner(64); split.push("xx " + S.slice(0, 20)); split.push(S.slice(20)); assert.ok(split.hit, "marker split across chunks");
  const clean = streamScanner(64); clean.push("harmless ".repeat(100)); assert.ok(!clean.hit);
});
test("H6 v2 POS: the loopback forwarder relays to the proxy Unix socket only", async () => {
  const d = scratch(); const sock = path.join(d, "api.sock");
  const srv = net.createServer((c) => c.end("PROXY-OK")); await new Promise((r) => srv.listen(sock, r));
  const fw = await startForwarder(sock);
  const got = await new Promise((resolve) => { const c = net.connect(fw.port, "127.0.0.1"); let b = ""; c.on("data", (x) => { b += x; }); c.on("close", () => resolve(b)); });
  assert.equal(got, "PROXY-OK"); await fw.close(); srv.close();
});
