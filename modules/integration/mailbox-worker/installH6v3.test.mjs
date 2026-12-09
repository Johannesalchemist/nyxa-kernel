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
  assert.match(b, new RegExp(`^SUBJECT=H6$`, "m")); assert.match(b, new RegExp(`^COMMIT=${C}$`, "m"));
  // m-b8614b8e HIGH: packaged bytes are those OF THE COMMIT (git show), not of the working tree
  const tree = execFileSync("git", ["-C", repo, "rev-parse", `${C}^{tree}`], { encoding: "utf8" }).trim(); assert.match(b, new RegExp(`^TREE=${tree}$`, "m"));
  const committed = execFileSync("git", ["-C", repo, "show", `${C}:modules/integration/mailbox-worker/cliSandbox.mjs`]);
  const h = (x) => createHash("sha256").update(x).digest("hex");
  assert.ok(b.includes(h(committed)), "cliSandbox hash = committed bytes"); assert.ok(!b.includes(h(fs.readFileSync(path.join(here, "cliSandbox.mjs")))) || h(committed) === h(fs.readFileSync(path.join(here, "cliSandbox.mjs"))));
  // idempotence and guarded rollback (executor rolls back after any failed apply)
  assert.ok(apply.includes("H6V3_ALREADY_APPLIED_SAME_COMMIT; exit 0"));
  const rb = b.slice(b.indexOf("--rollback)")); assert.ok(rb.indexOf("ROLLBACK_REFUSED_install_of_other_commit") < rb.indexOf("rm -f"));
  const ver = b.slice(b.indexOf("--verify)"), b.indexOf("--rollback)")); assert.ok(ver.includes("systemd-analyze verify") && ver.includes("= inactive ] && [") && ver.includes("= disabled ]"));
});
