// 27.12. and 30.12.2026: finished reviews were lost because removing the scratch failed. The runner no longer removes anything itself; the unit's PrivateTmp does.
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs";
const src = (f) => fs.readFileSync(new URL(f, import.meta.url), "utf8");
test("the runner never deletes or chmods below the scratch, and runs one job per activation", () => { const s = src("./runner.mjs");
  assert.match(s, /MAX_JOBS_PER_ACTIVATION = 1[,;]/); assert.doesNotMatch(s, /recursive: true, force|chmodSync|removeScratch/); assert.ok(![...s.matchAll(/rmSync\(([^,]+),/g)].some(([, a]) => /scratch/.test(a))); });
test("the unit gives every activation its own temporary directory", () => { const u = src("./systemd/nyxa-codex-runner.service"); assert.match(u, /^PrivateTmp=yes$/m); assert.match(u, /^Type=oneshot$/m); assert.doesNotMatch(u, /KillMode=(none|process)/); });
