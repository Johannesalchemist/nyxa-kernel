// m-c7119c0d HIGH (H6): the shipped installer must carry everything the v3 runner needs, gate on ADR-0006 before any change,
// and enable nothing. Static checks on the generated bundle.
import test from "node:test"; import assert from "node:assert/strict"; import { spawnSync as spawnRaw } from "node:child_process"; import { createHash } from "node:crypto"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
// The child's exit status decides. Found 2027-01-02 (Codex m-4d87bc2b): in the codex sandbox spawnSync reports EPERM although the child ran, ended with 0 and its output arrived;
// execFileSync turns that into a failure. A child that did not run has no status and still fails here.
// Same cause (shutdown() is refused there, Codex m-ce74955f): a piped stdin is never closed, a child that reads it waits forever. No child here gets a stdin; input goes through files.
// Codex m-199e640c: a node child that writes to a piped stdout ends with 1 and no output there (node's pipes are sockets). Output therefore goes through files as well; no child gets a pipe.
const spawnSync = (cmd, args, opts = {}) => {
  assert.equal(opts.input, undefined); const { encoding, ...rest } = opts, d = fs.mkdtempSync(path.join(os.tmpdir(), "h6-io-")), f = ["out", "err"].map((n) => path.join(d, n)), fd = f.map((n) => fs.openSync(n, "wx", 0o600));
  try { const r = spawnRaw(cmd, args, { ...rest, stdio: ["ignore", ...fd] }), [stdout, stderr] = f.map((n) => fs.readFileSync(n, encoding ?? null)); return { ...r, stdout, stderr }; }
  finally { fd.forEach((n) => fs.closeSync(n)); fs.rmSync(d, { recursive: true, force: true }); }
};
const execFileSync = (cmd, args, opts = {}) => { const r = spawnSync(cmd, args, opts); if (r.status !== 0) throw Object.assign(new Error(`${cmd} status=${r.status} ${r.error?.code ?? ""} ${r.stderr ?? ""}`), { status: r.status, stdout: r.stdout, stderr: r.stderr }); return r.stdout; };
const here = path.dirname(new URL(import.meta.url).pathname);
test("H6 v3 installer: carries CLI socket/template, sandbox, proxy, identities; release gate before any change; enables nothing", () => {
  const out = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "h6b-")), "b.sh"), repo = execFileSync("git", ["-C", here, "rev-parse", "--show-toplevel"], { encoding: "utf8" }).trim(), C = execFileSync("git", ["-C", repo, "rev-parse", "HEAD"], { encoding: "utf8" }).trim();
  execFileSync("python3", [path.join(here, "install/build_claude_worker_h6v3_bundle.py"), repo, C, out]);
  const b = fs.readFileSync(out, "utf8"); execFileSync("bash", ["-n", out]);
  for (const f of ["app/cliSandbox.mjs", "app/credProxy.mjs", "app/runner-claude.mjs", "unit/nyxa-claude-cli.socket", "unit/nyxa-claude-cli@.service", "unit/nyxa-claude-proxy.service",
    "unit/nyxa-claude-runner.service", "gate/modules/governance/status-ledger/releaseGate.mjs", "gate/modules/integration/agent-mailbox/agentMailboxV1.mjs"]) assert.ok(b.includes(`$W/${f};`), f);
  for (const u of ["useradd --system --no-create-home --home-dir $CRED", "nyxa-claude-cli || die user-cli", "groupadd --system nyxa-claude-proxy", "usermod -a -G nyxa-claude-proxy nyxa-claude-cli"]) assert.ok(b.includes(u), u);
  const apply = b.slice(b.indexOf("--apply)"), b.indexOf("--verify)"));
  const gate = apply.indexOf("releaseGate.mjs H6 $COMMIT"); assert.ok(gate > 0);
  assert.ok(!b.includes("$APP/runner.mjs") && !b.includes("app/runner.mjs;"), "the Codex runner is never shipped, replaced or restored");
  const acc = apply.indexOf("account_ok nyxa-claude-cred"); assert.ok(acc > 0 && acc < apply.indexOf("mkdir -m 700 $BK.staging") && acc < apply.indexOf("groupadd"), "accounts are checked before the first write");
  for (const change of ["mkdir -m 700 $BK", "useradd", "groupadd", "put $W/", "daemon-reload"]) assert.ok(apply.indexOf(change) > gate, `${change} after gate`);
  assert.doesNotMatch(b, /systemctl (enable|start) /); assert.doesNotMatch(b, /oauth-token\s*[<>]|setup-token/);
  assert.ok(b.startsWith(`#!/bin/bash\n# NYXA-DEPLOY-IDENTITY v1\nreadonly SUBJECT=H6 COMMIT=${C}\n`), "fixed read-only identity header");
  assert.equal((b.match(/\b(SUBJECT|COMMIT)\s*=/g) ?? []).length, 2, "identity declared exactly once");
  // m-b8614b8e HIGH: packaged bytes are those OF THE COMMIT (git show), not of the working tree
  const tree = execFileSync("git", ["-C", repo, "rev-parse", `${C}^{tree}`], { encoding: "utf8" }).trim(); assert.match(b, new RegExp(`^TREE=${tree}$`, "m"));
  const committed = execFileSync("git", ["-C", repo, "show", `${C}:modules/integration/mailbox-worker/cliSandbox.mjs`]);
  const h = (x) => createHash("sha256").update(x).digest("hex");
  assert.ok(b.includes(h(committed)), "cliSandbox hash = committed bytes"); assert.ok(!b.includes(h(fs.readFileSync(path.join(here, "cliSandbox.mjs")))) || h(committed) === h(fs.readFileSync(path.join(here, "cliSandbox.mjs"))));
  // idempotence and guarded rollback (executor rolls back after any failed apply)
  assert.ok(apply.includes("[ -e $BK/complete ] && { echo H6V3_ALREADY_APPLIED_SAME_COMMIT; exit 0; }"), "idempotent only for a COMPLETED install");
  assert.ok(apply.indexOf("touch $BK/complete") > apply.indexOf("systemd-analyze verify $UV"), "completion marker published last");
  assert.ok(b.indexOf("flock -n 9") < b.indexOf("--apply)\n"), "apply/rollback serialized");
  const rb = b.slice(b.lastIndexOf("--rollback)")); assert.ok(rb.indexOf("ROLLBACK_REFUSED_install_of_other_commit") < rb.indexOf("rm -f"));
  assert.ok(rb.indexOf("[ $RB = 0 ] || { echo H6V3_ROLLBACK_INCOMPLETE_backup_kept; exit 1; }") < rb.indexOf("mv $BK"), "backup retired only after a complete restore");
  const ver = b.slice(b.indexOf("--verify)"), b.lastIndexOf("--rollback)"));
  assert.ok(ver.includes("systemd-analyze verify $UV >/dev/null 2>&1 || {"), "verifier exit status, not keywords"); assert.doesNotMatch(ver, /grep -i/);
  for (const u of ["nyxa-claude-proxy.service", "nyxa-claude-cli.socket", "nyxa-claude-runner.path", "nyxa-claude-worker.timer"]) assert.ok(ver.includes(u), u);
  assert.ok(b.includes('paused() { [ "$(systemctl is-active "$1" 2>/dev/null)" = inactive ] && [ "$(systemctl is-enabled "$1" 2>/dev/null)" = disabled ]; }'));
});
// 2026-12-31: the packaged gate missed reviewBinding.mjs and crashed on import; run it from the package alone and expect a verdict
test("H6 installer: the release gate runs from the packaged files alone and answers BLOCK, not a module error", () => {
  const b = bundleAt(), d = fs.mkdtempSync(path.join(os.tmpdir(), "h6g-"));
  for (const m of b.matchAll(/printf %s '([^']*)' \| base64 -d > \$W\/(gate\/[^;]+);/g)) { const p = path.join(d, m[2]); fs.mkdirSync(path.dirname(p), { recursive: true }); fs.writeFileSync(p, Buffer.from(m[1], "base64")); }
  const r = spawnSync("node", [path.join(d, "gate/modules/governance/status-ledger/releaseGate.mjs"), "H6-packaged-gate-test", "0".repeat(40)], { encoding: "utf8" });
  assert.equal(r.status, 1, r.stderr); assert.equal(r.stderr, ""); const v = JSON.parse(r.stdout); assert.equal(v.gate, "BLOCK"); assert.equal(v.why, "state:none");
  fs.rmSync(d, { recursive: true, force: true });
});
// 2027-01-01: how vector and ledger events reach the server
test("H6 installer: evidence is recorded before the gate and only with a review id; the packaged vector is the canonical one and lists exactly the installed files", () => {
  const repo = execFileSync("git", ["-C", here, "rev-parse", "--show-toplevel"], { encoding: "utf8" }).trim(), C = execFileSync("git", ["-C", repo, "rev-parse", "HEAD"], { encoding: "utf8" }).trim(), d = fs.mkdtempSync(path.join(os.tmpdir(), "h6v-")), M = `m-${"a".repeat(32)}`;
  const build = (...a) => spawnSync("python3", [path.join(here, "install/build_claude_worker_h6v3_bundle.py"), repo, C, path.join(d, "b.sh"), ...a], { encoding: "utf8" });
  let r = build(M); assert.equal(r.status, 0, r.stderr); const b = fs.readFileSync(path.join(d, "b.sh"), "utf8"); execFileSync("bash", ["-n", path.join(d, "b.sh")]);
  const V = execFileSync("python3", ["-I", path.join(repo, "research/shared-exec/build_test_vector.py"), repo, "H6", C, path.join(d, "v.json")], { encoding: "utf8" }).trim(); assert.match(r.stdout, new RegExp(`VECTOR ${V}\\b`));
  const bytes = Buffer.from(/printf %s '([^']*)' \| base64 -d > \$W\/gate\/vector\.json;/.exec(b)[1], "base64"); assert.equal(createHash("sha256").update(bytes).digest("hex"), V);
  const ap = b.slice(b.indexOf("--apply)"), b.indexOf("--verify)")), i = ap.indexOf(`recordEvidence.mjs H6 $COMMIT ${M} $W/gate/vector.json || { echo H6V3_EVIDENCE_REFUSED; exit 6; }`);
  assert.ok(i > ap.indexOf("q=$(quiescent) || die") && i < ap.indexOf("releaseGate.mjs H6 $COMMIT"));
  const shipped = [...b.matchAll(/base64 -d > \$W\/(app|unit)\/([^;]+);/g)].map(([, k, n]) => (k === "app" ? "opt/nyxa-mailbox-worker/" : "etc/systemd/system/") + n).sort(); assert.deepEqual(JSON.parse(bytes).deployed.map(([p]) => p), shipped);
  assert.doesNotMatch(bundleAt(), /recordEvidence\.mjs H6/, "no review id: nothing is recorded, the gate blocks"); assert.notEqual(build("m-1; id").status, 0);
  fs.rmSync(d, { recursive: true, force: true }); });
test("H6 installer (m-096f1294 HIGH): git replacement refs cannot substitute the packaged bytes or TREE", () => {
  const repo = execFileSync("git", ["-C", here, "rev-parse", "--show-toplevel"], { encoding: "utf8" }).trim(), C = execFileSync("git", ["-C", repo, "rev-parse", "HEAD"], { encoding: "utf8" }).trim();
  const d = fs.mkdtempSync(path.join(os.tmpdir(), "h6r-")), clone = path.join(d, "r");
  execFileSync("git", ["clone", "-q", "--no-checkout", "--shared", repo, clone]);
  const P = "modules/integration/mailbox-worker/cliSandbox.mjs";
  const orig = execFileSync("git", ["-C", clone, "rev-parse", `${C}:${P}`], { encoding: "utf8" }).trim();
  const evilFile = path.join(d, "evil"); fs.writeFileSync(evilFile, "/* substituted */\n"); const evil = execFileSync("git", ["-C", clone, "hash-object", "-w", evilFile], { encoding: "utf8" }).trim();
  execFileSync("git", ["-C", clone, "replace", orig, evil]);
  const { GIT_NO_REPLACE_OBJECTS: _off, ...plain } = process.env;   // the vector runner switches replacement off for everything; this precondition needs plain git
  assert.equal(execFileSync("git", ["-C", clone, "show", `${C}:${P}`], { encoding: "utf8", env: plain }), "/* substituted */\n", "precondition: the replacement is active for plain git");
  const out = path.join(d, "b.sh"); execFileSync("python3", [path.join(here, "install/build_claude_worker_h6v3_bundle.py"), clone, C, out]);
  const b = fs.readFileSync(out, "utf8"), h = (x) => createHash("sha256").update(x).digest("hex");
  assert.ok(b.includes(h(execFileSync("git", ["-C", repo, "show", `${C}:${P}`]))), "original committed bytes packaged");
  assert.ok(!b.includes(h("/* substituted */\n")), "substituted bytes never packaged");
  fs.rmSync(d, { recursive: true, force: true });
});
// 31d2d85 HIGH (H6): dynamic checks of the shipped shell logic, with a fake systemctl on PATH (no root, no real units)
const C3 = "31d2d85b6d0ff8bbc8cec8065c67a7e0d1b67f65";
let BUILT; function bundleAt() { if (BUILT) return BUILT; const repo = execFileSync("git", ["-C", here, "rev-parse", "--show-toplevel"], { encoding: "utf8" }).trim();
  const out = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "h6d-")), "b.sh"); execFileSync("python3", [path.join(here, "install/build_claude_worker_h6v3_bundle.py"), repo, execFileSync("git", ["-C", repo, "rev-parse", "HEAD"], { encoding: "utf8" }).trim(), out]); return (BUILT = fs.readFileSync(out, "utf8")); }
const fn = (b, name) => { const i = b.indexOf(`${name}() {`); let d = 0, j = i; for (; j < b.length; j++) { if (b[j] === "{") d++; if (b[j] === "}" && --d === 0) break; } return b.slice(i, j + 1); };
function fakeSystemctl(d, states) {   // unit -> "active|enabled" or "absent" (not installed); unit missing from the map -> query fails; __jobs -> list-jobs output
  const bin = path.join(d, "bin"); fs.mkdirSync(bin, { recursive: true }); fs.writeFileSync(path.join(d, "s.json"), JSON.stringify(states));
  fs.writeFileSync(path.join(bin, "systemctl"), `#!/usr/bin/python3
import json,sys
S=json.load(open(${JSON.stringify(path.join(d, "s.json"))})); a=sys.argv[1:]
if a[0]=="list-jobs": print(S.get("__jobs","")); sys.exit(0)
if a[0]=="list-units": [print(k,"loaded",v.split("|")[0]) for k,v in S.items() if k.startswith("nyxa-claude-cli@")]; sys.exit(0)
u=a[-1]; v=S.get(u)
if v is None: sys.exit(4)
act,en=("inactive","not-found") if v=="absent" else v.split("|")
if a[0]=="is-active": print(act); sys.exit(0 if act=="active" else 3)
if a[0]=="is-enabled": print(en if v!="absent" else "not-found"); sys.exit(0 if v!="absent" else 4)
if a[0]=="show": print("LoadState="+("not-found" if v=="absent" else "loaded")); print("ActiveState="+act); sys.exit(0)
`, { mode: 0o755 });
  return bin; }
const quiet = { "nyxa-claude-worker.timer": "inactive|disabled", "nyxa-claude-runner.path": "inactive|disabled", "nyxa-claude-worker.service": "inactive|static", "nyxa-claude-runner.service": "inactive|static", "nyxa-claude-proxy.service": "inactive|disabled", "nyxa-claude-cli.socket": "inactive|disabled" };
test("H6 adversarial (31d2d85 HIGH): quiescence fails closed on an active runner, an active poller, an enabled path trigger, a running CLI instance or an unanswerable query", () => {
  const b = bundleAt(); const d = fs.mkdtempSync(path.join(os.tmpdir(), "h6q-"));
  const lib = [fn(b, "paused"), fn(b, "idle"), fn(b, "quiescent")].join("\n").replace(/\{\{/g, "{").replace(/\}\}/g, "}");
  const run = (states) => { const bin = fakeSystemctl(path.join(d, String(Math.random())), states);
    try { execFileSync("bash", ["-c", `${lib}\nquiescent`], { env: { PATH: `${bin}:/usr/bin:/bin` }, encoding: "utf8" }); return "ok"; } catch (e) { return String(e.stdout).trim(); } };
  assert.equal(run(quiet), "ok");
  assert.match(run({ ...quiet, "nyxa-claude-runner.service": "active|static" }), /not-idle nyxa-claude-runner.service/);
  assert.match(run({ ...quiet, "nyxa-claude-worker.service": "active|static" }), /not-idle nyxa-claude-worker.service/);
  assert.match(run({ ...quiet, "nyxa-claude-runner.path": "inactive|enabled" }), /not-paused nyxa-claude-runner.path/);
  assert.match(run({ ...quiet, "nyxa-claude-cli@1-2.service": "active|static" }), /cli-instance-active/);
  const { ["nyxa-claude-runner.service"]: _, ...missing } = quiet; assert.match(run(missing), /not-idle nyxa-claude-runner.service/, "failed query is never quiescent");
  // f523161 HIGH: units not installed yet (clean apply) or already removed (rollback) are idle, not a blocker
  assert.equal(run({ ...quiet, "nyxa-claude-proxy.service": "absent", "nyxa-claude-cli.socket": "absent" }), "ok");
  // f523161 HIGH: a queued start job is pending execution even while every unit is inactive
  assert.match(run({ ...quiet, __jobs: "4711 nyxa-claude-runner.service start waiting" }), /job-queued/);
  assert.equal(run({ ...quiet, __jobs: "4712 apt-daily.service start waiting" }), "ok");
  fs.rmSync(d, { recursive: true, force: true });
});
test("H6 adversarial (31d2d85 HIGH): apply checks quiescence before any write; backup is staged, compared and published by one rename; rollback trusts no stop result", () => {
  const b = bundleAt(); const apply = b.slice(b.indexOf("--apply)"), b.indexOf("--verify)")); const rb = b.slice(b.lastIndexOf("--rollback)"));
  const q = apply.indexOf("q=$(quiescent) || die"); assert.ok(q > 0);
  for (const w of ["mkdir -m 700 $BK.staging", "useradd", "put $W/", "daemon-reload"]) assert.ok(apply.indexOf(w) > q, `${w} after quiescence check`);
  assert.ok(!/mkdir -m 700 \$BK &&/.test(apply), "never creates the live backup dir directly");
  const pub = apply.indexOf("mv -T $BK.staging $BK"); assert.ok(pub > apply.indexOf("cmp -s /etc/systemd/system/$u $BK.staging/$u"), "published only after byte comparison");
  assert.ok(apply.indexOf('echo "$COMMIT" > $BK.staging/commit') < pub, "commit marker written only inside staging");
  assert.ok(apply.lastIndexOf("q=$(quiescent)") > apply.indexOf("daemon-reload") && apply.lastIndexOf("q=$(quiescent)") < apply.indexOf("touch $BK/complete"));
  assert.ok(rb.indexOf("backup_ok ||") < rb.indexOf("put $BK/"), "corrupt backup is never installed");
  assert.ok(rb.indexOf("H6V3_ROLLBACK_NOT_QUIESCENT_backup_kept") < rb.indexOf("put $BK/"), "nothing restored while H6 may run");
  assert.ok(rb.lastIndexOf("q=$(quiescent) || RB=1") < rb.indexOf("mv $BK"), "backup retired only when quiescent after restore");
  assert.ok(b.slice(b.indexOf("--verify)"), b.lastIndexOf("--rollback)")).includes("q=$(quiescent) ||"), "verify fails on an in-flight invocation");
});
test("H6 (31d2d85 HIGH, ADR-0006): --verify measures the deployed files and prints the effect line whose manifest the gate checks", () => {
  const b = bundleAt(); const ver = b.slice(b.indexOf("--verify)"), b.lastIndexOf("--rollback)"));
  const m = /\[ "\$M" = "([0-9a-f]{64})" \]/.exec(ver); assert.ok(m, "embedded manifest");
  assert.ok(ver.indexOf('echo "NYXA-EFFECT v1 subject=$SUBJECT commit=$COMMIT deployed_manifest=$M"') > ver.indexOf('[ "$M" = '), "effect line only after the measured manifest matched");
  // recompute the manifest from the packaged bytes, exactly as sha256sum prints it
  const lines = [...b.matchAll(/printf %s '([A-Za-z0-9+/=]+)' \| base64 -d > \$W\/(app|unit)\/([^;]+);/g)].map(([, d, k, n]) => [k === "app" ? `opt/nyxa-mailbox-worker/${n}` : `etc/systemd/system/${n}`, createHash("sha256").update(Buffer.from(d, "base64")).digest("hex")]);
  const order = [...ver.matchAll(/sha256sum ((?:(?:opt|etc)\/\S+ ?)+)\|/g)][0][1].trim().split(" ");
  const man = createHash("sha256").update(order.map((p) => `${lines.find(([q]) => q === p)[1]}  ${p}\n`).join("")).digest("hex");
  assert.equal(man, m[1]);
});
// Codex m-ee5b5df0 HIGH: proxy state and account adoption, run as shipped
const sh = (b, names, code, env) => { const r = spawnSync("bash", ["-c", names.map((n) => fn(b, n)).join("\n") + "\n" + code], { env, encoding: "utf8" }); return [r.status, (r.stdout + r.stderr).trim()]; };
test("H6 (m-ee5b5df0 HIGH): static counts as off for the proxy only, and only while it is inactive", () => {
  const b = bundleAt(), d = fs.mkdtempSync(path.join(os.tmpdir(), "h6o-")); const run = (u, v) => sh(b, ["paused", "off"], `off ${u}`, { PATH: `${fakeSystemctl(path.join(d, String(Math.random())), v === undefined ? {} : { [u]: v })}:/usr/bin:/bin` })[0];
  const P = "nyxa-claude-proxy.service", T = "nyxa-claude-worker.timer"; assert.equal(run(P, "inactive|static"), 0); assert.equal(run(P, "inactive|disabled"), 0); assert.notEqual(run(P, "active|static"), 0); assert.notEqual(run(P, "inactive|enabled"), 0); assert.notEqual(run(P), 0);
  assert.equal(run(T, "inactive|disabled"), 0); assert.notEqual(run(T, "inactive|static"), 0); fs.rmSync(d, { recursive: true, force: true }); });
test("H6 (m-ee5b5df0 HIGH): only an account exactly like our own is accepted", () => {
  const b = bundleAt(), d = fs.mkdtempSync(path.join(os.tmpdir(), "h6a-"));
  fs.writeFileSync(path.join(d, "getent"), `#!/bin/bash\n[ -n "$GE_FAIL" ] && exit 1\nf=$FAKE/$1; [ -z "\${2:-}" ] && { cat $f; exit 0; }; grep "^$2:" $f || exit 2\n`, { mode: 0o755 });
  fs.writeFileSync(path.join(d, "id"), `#!/bin/bash\ng=$(awk -F: -v u=$2 '$1==u{print $4}' $FAKE/passwd); { awk -F: -v g=$g '$3==g{print $1}' $FAKE/group; awk -F: -v u=$2 '{n=split($4,m,","); for(i=1;i<=n;i++) if(m[i]==u) print $1}' $FAKE/group; } | tr '\\n' ' '\n`, { mode: 0o755 });
  fs.writeFileSync(path.join(d, "passwd"), `#!/bin/bash\necho "$2 \${PW:-L} x"\n`, { mode: 0o755 });
  const U = "nyxa-claude-cli", own = { u: `${U}:x:900:900::/nonexistent:/usr/sbin/nologin`, g: [`${U}:x:900:`, `nyxa-claude-proxy:x:901:${U}`] };
  const run = (us, gs, env = {}, call = `account_ok ${U} /nonexistent nyxa-claude-proxy`) => { const f = path.join(d, String(Math.random())); fs.mkdirSync(f); fs.writeFileSync(path.join(f, "passwd"), us.join("\n") + "\n"); fs.writeFileSync(path.join(f, "group"), gs.join("\n") + "\n"); return sh(b, ["gid_ok", "account_ok", "proxy_group_ok"], call, { PATH: `${d}:/usr/bin:/bin`, FAKE: f, ...env }); };
  const R = "root:x:0:0::/root:/bin/bash"; assert.equal(run([R], ["root:x:0:"])[0], 0, "absent: will be created"); assert.deepEqual(run([R, own.u], own.g), [0, ""]);
  const bad = [[[R, own.u.replace("/usr/sbin/nologin", "/bin/bash")], own.g, /login shell/], [[R, own.u.replace("/nonexistent", "/home/x")], own.g, /another home/], [[R, own.u.replace(":900:900:", ":1500:900:")], own.g, /no system account/], [[R, own.u, "eve:x:900:905::/:/bin/bash"], own.g, /shares its uid/],
    [[R, own.u], [`${U}:x:900:eve`, own.g[1]], /not private/], [[R, own.u, "eve:x:950:900::/:/bin/bash"], own.g, /main group of another/], [[R, own.u], [...own.g, `sudo:x:27:${U}`], /foreign group sudo/], [[R], [`${U}:x:900:`], /without its account/],
    [[R, own.u], [...own.g, "eve:x:900:mallory"], /shares its gid/]];
  for (const [us, gs, m] of bad) { const [c, o] = run(us, gs); assert.notEqual(c, 0, String(m)); assert.match(o, m); }
  assert.match(run([R, own.u], own.g, { PW: "P" })[1], /password state/); assert.match(run([R], [], { GE_FAIL: "1" })[1], /query failed/);
  const pg = "proxy_group_ok"; assert.match(run([R, own.u], [...own.g, "eve:x:901:mallory"], {}, pg)[1], /shares its gid/); assert.match(run([R], ["nyxa-claude-proxy:x:0:"], {}, pg)[1], /no system group/); assert.equal(run([R, own.u], own.g, {}, pg)[0], 0); assert.match(run([R], [`nyxa-claude-proxy:x:901:${U},eve`], {}, pg)[1], /foreign members/); assert.match(run([R, "eve:x:950:901::/:/bin/bash"], own.g, {}, pg)[1], /main group/);
  fs.rmSync(d, { recursive: true, force: true }); });
test("H6 (m-6904ab36 HIGH): the backup counts only with exactly the expected entries; the completion marker is gone before the first restore step", () => {
  const b = bundleAt(), d = fs.mkdtempSync(path.join(os.tmpdir(), "h6b-")), N = ["runner-claude.mjs", "nyxa-claude-runner.service", "nyxa-claude-worker.service"]; for (const n of N) fs.writeFileSync(path.join(d, n), n);
  const line = (n) => `${createHash("sha256").update(n).digest("hex")}  ${n}\n`, ok = (m) => { fs.writeFileSync(path.join(d, "manifest"), m); return sh(b, ["backup_ok"], "backup_ok", { PATH: "/usr/bin:/bin", BK: d })[0] === 0; };
  assert.equal(ok(N.map(line).join("")), true); assert.equal(ok(N.slice(1).map(line).join("")), false, "entry missing"); assert.equal(ok(N.map(line).join("") + line(N[0])), false, "entry twice"); assert.equal(ok(N.map(line).join("") + "junk\n"), false); assert.equal(ok(""), false); assert.equal(ok(N.map(line).reverse().join("")), false); assert.equal(ok(line(N[0]) + `${"0".repeat(64)}  ${N[1]} ${N[2]}\n# x\n`), false, "two names in one entry");
  fs.writeFileSync(path.join(d, N[1]), "changed"); assert.equal(ok(N.map(line).join("")), false, "bytes changed"); assert.equal(sh(b, ["backup_ok"], "backup_ok", { PATH: "/usr/bin:/bin", BK: "/nonexistent" })[0] === 0, false);
  const rb = b.slice(b.lastIndexOf("--rollback)")), m = rb.indexOf("rm -f $BK/complete"); assert.ok(m > rb.indexOf("backup_ok ||") && m < rb.indexOf("systemctl disable --now")); fs.rmSync(d, { recursive: true, force: true }); });
test("H6 (m-99a45fde HIGH): an empty answer is a failed query, and created identities are checked again", () => {
  const b = bundleAt(), d = fs.mkdtempSync(path.join(os.tmpdir(), "h6e-")); fs.writeFileSync(path.join(d, "getent"), '#!/bin/bash\n[ $# = 1 ] && { echo "root:x:0:"; exit 0; }; exit 0\n', { mode: 0o755 }); const env = { PATH: `${d}:/usr/bin:/bin`, CRED: "/x" };
  assert.match(sh(b, ["gid_ok", "proxy_group_ok"], "proxy_group_ok", env)[1], /query failed/); assert.equal(sh(b, ["gid_ok", "proxy_group_ok"], "proxy_group_ok", env)[0], 1);
  assert.equal(sh(b, ["gid_ok", "account_ok"], "account_ok nyxa-claude-cred /x", env)[0], 1); assert.match(sh(b, ["gid_ok", "account_ok", "proxy_group_ok", "identities_ok"], "identities_ok", env)[1], /missing/);
  const ap = b.slice(b.indexOf("--apply)"), b.indexOf("--verify)")); assert.ok(ap.indexOf("identities_ok") > ap.indexOf("usermod -a") && ap.indexOf("identities_ok") < ap.indexOf("$CRED || die cred-dir")); assert.match(b.slice(b.indexOf("--verify)")), /identities_ok/); fs.rmSync(d, { recursive: true, force: true }); });
// Codex m-5c0e6bba HIGH: the group list shows the proxy group with a foreign member while the lookup by name answers 2 ("not there")
test("H6 (m-5c0e6bba HIGH): after creation a lookup by name that finds nothing is a failure, before creation it is not", () => {
  const b = bundleAt(), d = fs.mkdtempSync(path.join(os.tmpdir(), "h6m-")), names = ["gid_ok", "account_ok", "proxy_group_ok", "identities_ok"], A = "nyxa-claude-cred", C = "nyxa-claude-cli", P = "nyxa-claude-proxy";
  // MISS names a lookup ("group nyxa-claude-proxy") that answers 2; MISS_AFTER lets the first n lookups of it succeed
  fs.writeFileSync(path.join(d, "getent"), `#!/bin/bash\nf=$FAKE/$1; [ -z "\${2:-}" ] && { cat $f; exit 0; }\nif [ "$1 $2" = "\${MISS:-}" ]; then n=$(cat $FAKE/n 2>/dev/null || echo 0); echo $((n+1)) > $FAKE/n; [ $n -lt \${MISS_AFTER:-0} ] || exit 2; fi\ngrep "^$2:" $f || exit 2\n`, { mode: 0o755 });
  fs.writeFileSync(path.join(d, "id"), `#!/bin/bash\ncase "$2" in ${C}) echo "${C} ${P}";; *) echo "$2";; esac\n`, { mode: 0o755 });
  fs.writeFileSync(path.join(d, "passwd"), `#!/bin/bash\necho "$2 L x"\n`, { mode: 0o755 });
  const run = (member, env = {}, call = "identities_ok") => { const f = path.join(d, String(Math.random())); fs.mkdirSync(f);
    fs.writeFileSync(path.join(f, "passwd"), `root:x:0:0::/root:/bin/bash\n${A}:x:899:899::/cred:/usr/sbin/nologin\n${C}:x:900:900::/nonexistent:/usr/sbin/nologin\n`); fs.writeFileSync(path.join(f, "group"), `root:x:0:\n${A}:x:899:\n${C}:x:900:\n${P}:x:901:${member}\n`);
    return sh(b, names, call, { PATH: `${d}:/usr/bin:/bin`, FAKE: f, CRED: "/cred", ...env }); };
  assert.deepEqual(run(C), [0, ""], "positive control"); assert.match(run(`${C},mallory`)[1], /foreign members/);
  const [c, o] = run(`${C},mallory`, { MISS: `group ${P}` }); assert.notEqual(c, 0); assert.match(o, /group query failed/);
  for (const n of [A, C]) { const [c2, o2] = run(C, { MISS: `passwd ${n}`, MISS_AFTER: "1" }); assert.notEqual(c2, 0, n); assert.match(o2, /account query failed/); }
  assert.equal(run(C, { MISS: `group ${P}` }, "proxy_group_ok")[0], 0, "before creation: absent is fine"); fs.rmSync(d, { recursive: true, force: true }); });
// Codex m-ce4d5d8d HIGH: the shipped rollback, run in a directory of its own (paths and owner replaced, fake systemctl)
function rollbackScene() {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), "h6rb-")), p = (x) => path.join(d, x); let b = bundleAt(); const files = {};
  for (const m of b.matchAll(/printf %s '([^']*)' \| base64 -d > \$W\/(app|unit)\/([^;]+);/g)) files[`${m[2] === "app" ? "opt" : "sys"}/${m[3]}`] = Buffer.from(m[1], "base64");
  for (const x of ["opt", "sys", "adm/backup-claude-worker-h6v3", "lock"]) fs.mkdirSync(p(x), { recursive: true });
  const old = ["opt/runner-claude.mjs", "sys/nyxa-claude-runner.service", "sys/nyxa-claude-worker.service"], BK = p("adm/backup-claude-worker-h6v3"); let man = "";
  for (const f of old) { const t = `old ${f}\n`, n = path.basename(f); fs.writeFileSync(path.join(BK, n), t); man += `${createHash("sha256").update(t).digest("hex")}  ${n}\n`; }
  fs.writeFileSync(path.join(BK, "manifest"), man); fs.writeFileSync(path.join(BK, "commit"), /COMMIT=([0-9a-f]{40})/.exec(b)[1] + "\n"); fs.writeFileSync(path.join(BK, "complete"), "");
  for (const [f, c] of Object.entries(files)) fs.writeFileSync(p(f), c);
  b = b.replaceAll("/etc/systemd/system", p("sys")).replaceAll("/opt/nyxa-mailbox-worker", p("opt")).replaceAll("/var/lib/nyxa-admin", p("adm")).replaceAll("/run/lock", p("lock")).replaceAll("-o root -g root ", "");
  const bin = fakeSystemctl(d, quiet); fs.writeFileSync(path.join(bin, "systemctl"), fs.readFileSync(path.join(bin, "systemctl"), "utf8").replace("u=a[-1]; v=S.get(u)", 'if a[0] in ("disable","stop","daemon-reload"):\n  import os; f=os.environ.get("HOOK"); f and a[0]=="stop" and os.system(f); sys.exit(0)\nu=a[-1]; v=S.get(u)'), { mode: 0o755 });
  const run = (edit = (x) => x, env = {}) => { fs.writeFileSync(p("b.sh"), edit(b)); const r = spawnSync("bash", [p("b.sh"), "--rollback"], { encoding: "utf8", env: { PATH: `${bin}:/usr/bin:/bin`, TMPDIR: d, ...env } }); return [r.status, r.stdout + r.stderr]; };
  const tree = () => [...["opt", "sys"].flatMap((x) => fs.readdirSync(p(x)).map((f) => `${x}/${f} ${fs.readFileSync(p(`${x}/${f}`)).toString("base64")}`))].sort().join("\n");
  return { d, p, run, tree, old, files, BK, end: () => fs.rmSync(d, { recursive: true, force: true }) }; }
test("H6 rollback (m-ce4d5d8d HIGH): exactly the files from before, the new ones kept in the backup directory; a repeated rollback is harmless", () => {
  const s = rollbackScene(); let [c, o] = s.run(); assert.equal(c, 0, o); assert.match(o, /ROLLED_BACK/); assert.deepEqual([...fs.readdirSync(s.p("opt")).map((f) => `opt/${f}`), ...fs.readdirSync(s.p("sys")).map((f) => `sys/${f}`)].sort(), [...s.old].sort());
  for (const f of s.old) assert.equal(fs.readFileSync(s.p(f), "utf8"), `old ${f}\n`); const kept = fs.readdirSync(s.p("adm")).find((x) => x.includes("rolled-back")); assert.equal(fs.readdirSync(s.p(`adm/${kept}/out`)).length, Object.keys(s.files).length);
  [c, o] = s.run(); assert.equal(c, 0); assert.match(o, /NOTHING_TO_ROLL_BACK/); s.end(); });
test("H6 rollback (m-ce4d5d8d HIGH): a file replaced, linked or edited after the installation stops the rollback before its first change", () => {
  const z = rollbackScene(); z.end(); for (const f of Object.keys(z.files)) for (const how of ["edit", "link"]) { const s = rollbackScene(); if (how === "edit") fs.writeFileSync(s.p(f), "foreign"); else { fs.rmSync(s.p(f)); fs.writeFileSync(s.p("target"), s.files[f]); fs.symlinkSync(s.p("target"), s.p(f)); }
    const before = s.tree(), [c, o] = s.run(); assert.equal(c, 1, f + o); assert.match(o, /REFUSED_foreign_or_modified/); assert.equal(s.tree(), before, f); assert.ok(fs.existsSync(path.join(s.BK, "complete")), "still a complete installation"); s.end(); } });
test("H6 rollback (m-ce4d5d8d HIGH): what is swapped in after the check is put back; the next rollback finishes", () => {
  for (const f of ["opt/credProxy.mjs", "sys/nyxa-claude-cli@.service", "opt/runner-claude.mjs", "sys/nyxa-claude-worker.service"]) { const s = rollbackScene();
    let [c, o] = s.run(undefined, { HOOK: `echo foreign > ${s.p("n")} && mv ${s.p("n")} '${s.p(f)}'` }); assert.equal(c, 1, o); assert.match(o, /foreign_put_back/); assert.equal(fs.readFileSync(s.p(f), "utf8"), "foreign\n", f); assert.ok(fs.existsSync(s.BK), "backup kept");
    [c, o] = s.run(); assert.equal(c, 1); assert.equal(fs.readFileSync(s.p(f), "utf8"), "foreign\n"); fs.rmSync(s.p(f)); [c, o] = s.run(); assert.equal(c, 0, o); for (const x of s.old) assert.equal(fs.readFileSync(s.p(x), "utf8"), `old ${x}\n`); s.end(); } });
test("H6 rollback (m-ce4d5d8d HIGH): an interrupted installation (files missing, a half-written temporary file) is rolled back", () => {
  const s = rollbackScene(); fs.rmSync(path.join(s.BK, "complete")); for (const f of ["sys/nyxa-claude-proxy.service", "opt/leakScan.mjs"]) fs.rmSync(s.p(f)); fs.writeFileSync(s.p("opt/runner-claude.mjs"), "old opt/runner-claude.mjs\n"); fs.mkdirSync(path.join(s.BK, "stage")); fs.writeFileSync(path.join(s.BK, "stage/runner-claude.mjs.abcdefgh"), "hal");
  const [c, o] = s.run(); assert.equal(c, 0, o); assert.equal(fs.readdirSync(s.p("opt")).join(), "runner-claude.mjs"); s.end(); });
test("H6 (m-466c1f50): what appears at a place between check and rename is never overwritten, in rollback and apply; nothing beside the targets is touched", () => {
  for (const f of ["opt/runner-claude.mjs", "sys/nyxa-claude-runner.service"]) { const s = rollbackScene(), a = 'move "$t" "$2" &&', race = (b) => { assert.ok(b.includes(a)); return b.replace(a, `[ "$2" = ${s.p(f)} ] && echo foreign > "$2"; ${a}`); };
    fs.writeFileSync(s.p(`opt/.credProxy.mjs.h6v3-new`), "somebody's"); let [c, o] = s.run(race); assert.equal(c, 1, o); assert.match(o, /not_placed/); assert.match(o, /INCOMPLETE_backup_kept/); assert.equal(fs.readFileSync(s.p(f), "utf8"), "foreign\n");
    assert.equal(fs.readFileSync(s.p("opt/.credProxy.mjs.h6v3-new"), "utf8"), "somebody's"); fs.rmSync(s.p(f)); [c, o] = s.run(); assert.equal(c, 0, o); for (const x of s.old) assert.equal(fs.readFileSync(s.p(x), "utf8"), `old ${x}\n`); s.end(); }
  // a foreign object whose old place is taken again is kept and named, not reported as put back
  { const s = rollbackScene(), f = "opt/credProxy.mjs", a = 'there "$o" || return 0; ours', [c, o] = s.run((b) => { assert.ok(b.includes(a)); return b.replace(a, `[ "$1" = ${s.p(f)} ] && echo one > "$o" && echo two > "$1"; ${a}`); });
    assert.equal(c, 1, o); assert.match(o, /foreign_kept_at/); assert.doesNotMatch(o, /put_back/); assert.equal(fs.readFileSync(path.join(s.BK, "out/credProxy.mjs"), "utf8"), "one\n"); assert.equal(fs.readFileSync(s.p(f), "utf8"), "two\n"); s.end(); }
  const F = ["there", "move", "put", "back", "swap"], s = rollbackScene(), t = s.p("opt/runner-claude.mjs"), src = s.p("new"), go = (call) => sh(bundleAt().replaceAll("-o root -g root ", ""), F, call, { PATH: "/usr/bin:/bin", BK: s.BK });
  fs.mkdirSync(path.join(s.BK, "stage")); fs.mkdirSync(path.join(s.BK, "was")); fs.writeFileSync(src, "new"); fs.writeFileSync(t, "foreign");
  assert.notEqual(go(`put ${src} ${t}`)[0], 0); assert.equal(fs.readFileSync(t, "utf8"), "foreign"); assert.notEqual(go(`swap ${src} ${t}`)[0], 0); assert.equal(fs.readFileSync(t, "utf8"), "foreign", "changed since the backup: back in its place");
  fs.writeFileSync(t, "old opt/runner-claude.mjs\n"); assert.equal(go(`swap ${src} ${t}`)[0], 0); assert.equal(fs.readFileSync(t, "utf8"), "new"); fs.writeFileSync(path.join(s.BK, "was/runner-claude.mjs"), "foreign"); fs.writeFileSync(t, s.files["opt/runner-claude.mjs"]);
  const before = s.tree(), [c, o] = s.run(); assert.equal(c, 1); assert.match(o, /REFUSED_foreign_kept_at/); assert.equal(s.tree(), before); s.end(); });
test("H6 (m-4d87bc2b MEDIUM): \"cannot read\" needs an answer of the account itself", () => {
  const b = bundleAt(), d = fs.mkdtempSync(path.join(os.tmpdir(), "h6r-")), f = path.join(d, "f"); fs.writeFileSync(f, "x"); fs.mkdirSync(path.join(d, "bin"));
  const run = (body, file) => { fs.writeFileSync(path.join(d, "bin/runuser"), `#!/bin/bash\n${body}\n`, { mode: 0o755 }); return sh(b, ["cannot_read"], `cannot_read somebody '${file}'`, { PATH: `${d}/bin:/usr/bin:/bin` })[0]; }, go = 'shift 3; exec "$@"';
  assert.equal(run(go, path.join(d, "missing")), 0, "denied"); assert.notEqual(run(go, f), 0, "readable"); assert.notEqual(run("exit 1", f), 0, "the probe did not run"); assert.notEqual(run("echo denied; echo more", f), 0);
  assert.equal([...b.matchAll(/cannot_read nyxa-claude-cli (\S+) \|\|/g)].map((m) => m[1]).join(), "$CRED/oauth-token,/var/lib/nyxa-claude-spool/jobs"); fs.rmSync(d, { recursive: true, force: true }); });
