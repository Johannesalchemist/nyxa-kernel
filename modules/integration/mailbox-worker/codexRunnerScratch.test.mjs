// P0 owner decision 2026-12-09 (variant A): Codex may run tests, but only inside a per-job private scratch; nothing else widens.
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs";
import { codexArgs, promptHead } from "./runner.mjs";
test("Codex scratch (variant A): workspace = per-job scratch, network off, no extra writable roots, never the snapshot or home", () => {
  const a = codexArgs("/tmp/codex-job-x", "/var/lib/nyxa-codex/work/m.last.txt");
  assert.deepEqual(a.slice(0, 3), ["exec", "--sandbox", "workspace-write"]);
  assert.ok(a.includes("sandbox_workspace_write.network_access=false")); assert.ok(a.includes("sandbox_workspace_write.writable_roots=[]"));
  assert.equal(a[a.indexOf("-C") + 1], "/tmp/codex-job-x"); assert.ok(!a.includes("danger-full-access") && !a.includes("--dangerously-bypass-approvals-and-sandbox"));
  assert.ok(!a.some((x) => x === "/var/lib/nyxa-codex/work" || x.endsWith("/work/repo")), "snapshot is never the workspace");
  assert.match(promptHead("/tmp/s").join("\n"), /never modify the repository snapshot/);
});
test("Codex scratch (variant A): scratch lives under the unit's PrivateTmp, is TMPDIR, and is removed after every job even on failure", () => {
  const src = fs.readFileSync(new URL("./runner.mjs", import.meta.url), "utf8");
  assert.match(src, /fs\.mkdtempSync\(path\.join\(os\.tmpdir\(\), "codex-job-"\)\)/);
  assert.match(src, /TMPDIR: scratch/); assert.match(src, /finally \{ stopHb\(\); if \(!removeScratch\(scratch\)\) done = MAX_JOBS_PER_ACTIVATION;/);
  const unit = fs.readFileSync(new URL("./systemd/nyxa-codex-runner.service", import.meta.url), "utf8");
  assert.match(unit, /^PrivateTmp=yes$/m, "scratch is private to the run"); assert.match(unit, /^ProtectSystem=strict$/m);
});
