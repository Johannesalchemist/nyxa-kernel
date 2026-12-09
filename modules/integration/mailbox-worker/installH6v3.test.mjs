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
