import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import { runOnce } from "./runner-claude.mjs"; import os from "node:os"; import path from "node:path";
const src = (f) => fs.readFileSync(new URL(f, import.meta.url), "utf8"), pick = (t, s) => t.split("\n").find((l) => l.startsWith(s));
test("both copies of the credential scan are identical", () => { for (const s of ["const PATTERNS =", "export function leaks("]) { assert.ok(pick(src("./leakScan.mjs"), s)); assert.equal(pick(src("./leakScan.mjs"), s), pick(src("./runner.mjs"), s)); } });
test("nothing the Claude side runs imports the Codex runner; every relative import is packaged", () => {
  const py = src("./install/build_claude_worker_h6v3_bundle.py"), app = (/^NEWF = (.*)$/m.exec(py)[1] + /^APPF = (.*)$/m.exec(py)[1]).match(/[\w-]+\.mjs/g); assert.equal(app.length, 4); assert.ok(!app.includes("runner.mjs"));
  for (const f of app) for (const [, i] of src(`./${f}`).matchAll(/from "\.\/([^"]+)"/g)) assert.ok(app.includes(i), `${f} needs ${i}`);
});
test("a truncated answer is an error, never a complete result", async () => {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), "tr-")), id = "m-" + "a".repeat(32); for (const x of ["jobs", "results", "home"]) fs.mkdirSync(path.join(d, x));
  fs.writeFileSync(path.join(d, "jobs", `${id}.json`), JSON.stringify({ message_id: id, nonce: "n", from: "ari", task_id: "t", body: "b", leased_at: "1" }));
  const cfg = { jobs: path.join(d, "jobs"), results: path.join(d, "results"), home: path.join(d, "home"), maxJobs: 1, keep: 100, timeoutMs: 1000, heartbeatMs: 1000 };
  await runOnce(cfg, async () => ({ status: 0, signal: null, stdout: "part", stderr: "", leak: false, stdout_truncated: true }));
  const r = JSON.parse(fs.readFileSync(path.join(d, "results", `${id}.json`), "utf8")); assert.equal(r.ok, false); assert.match(r.error, /truncated/); assert.equal(r.result, undefined); fs.rmSync(d, { recursive: true });
});
