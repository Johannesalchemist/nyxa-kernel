// m-c7119c0d HIGH (H6): the shipped installer must carry everything the v3 runner needs, gate on ADR-0006 before any change,
// and enable nothing. Static checks on the generated bundle.
import test from "node:test"; import assert from "node:assert/strict"; import { execFileSync } from "node:child_process"; import { createHash } from "node:crypto"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
const here = path.dirname(new URL(import.meta.url).pathname);
test("H6 v3 installer: carries CLI socket/template, sandbox, proxy, identities; release gate before any change; enables nothing", () => {
  const out = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "h6b-")), "b.sh"), C = "ebb91e4dcdbe63b14fa3bf9336ac7941a62ea433";
  const repo = execFileSync("git", ["-C", here, "rev-parse", "--show-toplevel"], { encoding: "utf8" }).trim();
  execFileSync("python3", [path.join(here, "install/build_claude_worker_h6v3_bundle.py"), repo, C, out]);
  const b = fs.readFileSync(out, "utf8"); execFileSync("bash", ["-n", out]);
  for (const f of ["app/cliSandbox.mjs", "app/credProxy.mjs", "app/runner-claude.mjs", "unit/nyxa-claude-cli.socket", "unit/nyxa-claude-cli@.service", "unit/nyxa-claude-proxy.service",
    "unit/nyxa-claude-runner.service", "gate/modules/governance/status-ledger/releaseGate.mjs", "gate/modules/integration/agent-mailbox/agentMailboxV1.mjs"]) assert.ok(b.includes(`$W/${f};`), f);
  for (const u of ["useradd --system --no-create-home --home-dir $CRED", "nyxa-claude-cli || die user-cli", "groupadd --system nyxa-claude-proxy", "usermod -a -G nyxa-claude-proxy nyxa-claude-cli"]) assert.ok(b.includes(u), u);
  const apply = b.slice(b.indexOf("--apply)"), b.indexOf("--verify)"));
  const gate = apply.indexOf("releaseGate.mjs H6 $COMMIT"); assert.ok(gate > 0);
  for (const change of ["mkdir -m 700 $BK", "useradd", "groupadd", "install -o root", "daemon-reload"]) assert.ok(apply.indexOf(change) > gate, `${change} after gate`);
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
test("H6 installer (m-096f1294 HIGH): git replacement refs cannot substitute the packaged bytes or TREE", () => {
  const repo = execFileSync("git", ["-C", here, "rev-parse", "--show-toplevel"], { encoding: "utf8" }).trim(), C = "ee8d5b053f7b0a59069e48f09c3833b225a87d57";
  const d = fs.mkdtempSync(path.join(os.tmpdir(), "h6r-")), clone = path.join(d, "r");
  execFileSync("git", ["clone", "-q", "--no-checkout", "--shared", repo, clone]);
  const P = "modules/integration/mailbox-worker/cliSandbox.mjs";
  const orig = execFileSync("git", ["-C", clone, "rev-parse", `${C}:${P}`], { encoding: "utf8" }).trim();
  const evil = execFileSync("git", ["-C", clone, "hash-object", "-w", "--stdin"], { input: "/* substituted */\n", encoding: "utf8" }).trim();
  execFileSync("git", ["-C", clone, "replace", orig, evil]);
  assert.equal(execFileSync("git", ["-C", clone, "show", `${C}:${P}`], { encoding: "utf8" }), "/* substituted */\n", "precondition: the replacement is active for plain git");
  const out = path.join(d, "b.sh"); execFileSync("python3", [path.join(here, "install/build_claude_worker_h6v3_bundle.py"), clone, C, out]);
  const b = fs.readFileSync(out, "utf8"), h = (x) => createHash("sha256").update(x).digest("hex");
  assert.ok(b.includes(h(execFileSync("git", ["-C", repo, "show", `${C}:${P}`]))), "original committed bytes packaged");
  assert.ok(!b.includes(h("/* substituted */\n")), "substituted bytes never packaged");
  fs.rmSync(d, { recursive: true, force: true });
});
// 31d2d85 HIGH (H6): dynamic checks of the shipped shell logic, with a fake systemctl on PATH (no root, no real units)
const C3 = "31d2d85b6d0ff8bbc8cec8065c67a7e0d1b67f65";
function bundleAt(C) { const repo = execFileSync("git", ["-C", here, "rev-parse", "--show-toplevel"], { encoding: "utf8" }).trim();
  const out = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "h6d-")), "b.sh"); execFileSync("python3", [path.join(here, "install/build_claude_worker_h6v3_bundle.py"), repo, execFileSync("git", ["-C", repo, "rev-parse", "HEAD"], { encoding: "utf8" }).trim(), out]); return fs.readFileSync(out, "utf8"); }
const fn = (b, name) => { const i = b.indexOf(`${name}() {`); let d = 0, j = i; for (; j < b.length; j++) { if (b[j] === "{") d++; if (b[j] === "}" && --d === 0) break; } return b.slice(i, j + 1); };
function fakeSystemctl(d, states) {   // states: unit -> "active|enabled" ; unknown unit -> query fails
  const bin = path.join(d, "bin"); fs.mkdirSync(bin, { recursive: true });
  fs.writeFileSync(path.join(bin, "systemctl"), `#!/bin/bash\nS='${JSON.stringify(states)}'\ncase "$1" in is-active) v=$(printf %s "$S" | python3 -c "import json,sys;print(json.load(sys.stdin).get(sys.argv[1],'ERR').split('|')[0])" "$2"); [ "$v" = ERR ] && exit 4; echo $v; [ "$v" = active ] && exit 0 || exit 3;;\n is-enabled) v=$(printf %s "$S" | python3 -c "import json,sys;print(json.load(sys.stdin).get(sys.argv[1],'ERR|ERR').split('|')[1])" "$2"); [ "$v" = ERR ] && exit 4; echo $v;;\n list-units) printf %s "$S" | python3 -c "import json,sys;[print(k,'loaded',v.split('|')[0]) for k,v in json.load(sys.stdin).items() if k.startswith('nyxa-claude-cli@')]";;\n esac\n`, { mode: 0o755 });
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
  fs.rmSync(d, { recursive: true, force: true });
});
test("H6 adversarial (31d2d85 HIGH): apply checks quiescence before any write; backup is staged, compared and published by one rename; rollback trusts no stop result", () => {
  const b = bundleAt(); const apply = b.slice(b.indexOf("--apply)"), b.indexOf("--verify)")); const rb = b.slice(b.lastIndexOf("--rollback)"));
  const q = apply.indexOf("q=$(quiescent) || die"); assert.ok(q > 0);
  for (const w of ["mkdir -m 700 $BK.staging", "useradd", "install -o root", "daemon-reload"]) assert.ok(apply.indexOf(w) > q, `${w} after quiescence check`);
  assert.ok(!/mkdir -m 700 \$BK &&/.test(apply), "never creates the live backup dir directly");
  const pub = apply.indexOf("mv -T $BK.staging $BK"); assert.ok(pub > apply.indexOf("cmp -s /etc/systemd/system/nyxa-claude-runner.service $BK.staging"), "published only after byte comparison");
  assert.ok(apply.indexOf('echo "$COMMIT" > $BK.staging/commit') < pub, "commit marker written only inside staging");
  assert.ok(apply.lastIndexOf("q=$(quiescent)") > apply.indexOf("daemon-reload") && apply.lastIndexOf("q=$(quiescent)") < apply.indexOf("touch $BK/complete"));
  assert.ok(rb.indexOf("sha256sum -c --quiet manifest") < rb.indexOf("install -o root"), "corrupt backup is never installed");
  assert.ok(rb.indexOf("H6V3_ROLLBACK_NOT_QUIESCENT_backup_kept") < rb.indexOf("install -o root"), "nothing restored while H6 may run");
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
