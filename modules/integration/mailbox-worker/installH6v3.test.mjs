// m-c7119c0d HIGH (H6): the shipped installer must carry everything the v3 runner needs, gate on ADR-0006 before any change,
// and enable nothing. Static checks on the generated bundle.
import test from "node:test"; import assert from "node:assert/strict"; import { execFileSync } from "node:child_process"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
const here = path.dirname(new URL(import.meta.url).pathname);
test("H6 v3 installer: carries CLI socket/template, sandbox, proxy, identities; release gate before any change; enables nothing", () => {
  const out = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "h6b-")), "b.sh"), C = "b3d51e18d6c90e676b5f10e9227baebadc82a8b4";
  execFileSync("python3", [path.join(here, "install/build_claude_worker_h6v3_bundle.py"), C, out]);
  const b = fs.readFileSync(out, "utf8"); execFileSync("bash", ["-n", out]);
  for (const f of ["app/cliSandbox.mjs", "app/credProxy.mjs", "app/runner-claude.mjs", "unit/nyxa-claude-cli.socket", "unit/nyxa-claude-cli@.service", "unit/nyxa-claude-proxy.service",
    "unit/nyxa-claude-runner.service", "gate/modules/governance/status-ledger/releaseGate.mjs", "gate/modules/integration/agent-mailbox/agentMailboxV1.mjs"]) assert.ok(b.includes(`$W/${f};`), f);
  for (const u of ["useradd --system --no-create-home --home-dir $CRED", "nyxa-claude-cli || die user-cli", "groupadd --system nyxa-claude-proxy", "usermod -a -G nyxa-claude-proxy nyxa-claude-cli"]) assert.ok(b.includes(u), u);
  const apply = b.slice(b.indexOf("--apply)"), b.indexOf("--verify)"));
  const gate = apply.indexOf("releaseGate.mjs H6 $COMMIT"); assert.ok(gate > 0);
  for (const change of ["mkdir -m 700 $BK", "useradd", "groupadd", "install -o root", "daemon-reload"]) assert.ok(apply.indexOf(change) > gate, `${change} after gate`);
  assert.doesNotMatch(b, /systemctl (enable|start) /); assert.doesNotMatch(b, /oauth-token\s*[<>]|setup-token/);
  assert.ok(b.includes(`COMMIT=${C}`));
});
