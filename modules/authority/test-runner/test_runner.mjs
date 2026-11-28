/**
 * NYXA isolated post-patch test runner (R10 variant A), 2026-11-28 Europe/Berlin. Owner: Johannes Suess. Generated with Claude Code.
 * One process per connection (systemd socket activation, Accept=yes; the connection is stdin/stdout).
 * The ONLY unit allowed to create the namespaces the existing sandbox script needs (user, mount, pid);
 * agent processes keep RestrictNamespaces=yes and can only REQUEST an approved test target by id.
 * Request: one JSON line {"targetId": "<id>"}. Nothing else is accepted (no executable, args, cwd or env from the caller).
 * The target is resolved from the root-provisioned connector config, integrity-checked, and executed with the
 * runtime's own runSandboxedProcess (identical sandbox semantics). Response: one JSON line.
 * usage: node test_runner.mjs <connector-config.json> <runtime processRunner.js> <scratch-root>
 */
import { createHash, randomUUID } from "node:crypto";
import { readFile, mkdir, rm } from "node:fs/promises";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const ID = /^[a-z0-9][a-z0-9._-]{0,63}$/;
const sha256 = (b) => createHash("sha256").update(b).digest("hex");

export async function handle(line, { configPath, runSandboxedProcess, scratchRoot }) {
  let req; try { req = JSON.parse(line); } catch { return { ok: false, code: "request_invalid" }; }
  if (!req || typeof req !== "object" || Array.isArray(req) || Object.keys(req).join() !== "targetId" || !ID.test(String(req.targetId))) return { ok: false, code: "request_invalid" };
  const config = JSON.parse(await readFile(configPath, "utf8"));
  if (!config.enabled || !config.devEnabled) return { ok: false, code: "dev_mode_disabled" };
  const target = (config.testTargets ?? []).find((t) => t.id === req.targetId);
  if (!target) return { ok: false, code: "test_target_not_allowed" };
  for (const f of target.integrityFiles ?? []) { if (sha256(await readFile(f.path)) !== f.sha256) return { ok: false, code: "test_integrity_mismatch" }; }
  if (typeof target.network !== "boolean" || !(target.memoryLimitKb > 0) || !(target.nprocLimit > 0) || !(target.scratchSizeKb > 0)) return { ok: false, code: "test_target_capabilities_invalid" };
  const scratchDir = join(scratchRoot, `${Date.now()}-${randomUUID()}`); await mkdir(scratchDir, { recursive: true, mode: 0o700 });
  try {
    const r = await runSandboxedProcess({ executable: target.executable, args: target.args, cwd: target.cwd, timeoutMs: target.timeoutMs,
      maxOutputChars: config.limits?.maxOutputChars ?? 50000,
      sandbox: { network: target.network, memoryLimitKb: target.memoryLimitKb, nprocLimit: target.nprocLimit, scratchSizeKb: target.scratchSizeKb, scratchDir, extraReadOnlyPath: target.cwd } });
    return { ok: true, targetId: target.id, ...r };
  } catch (e) { return { ok: false, code: String(e?.code ?? "runner_failed").slice(0, 80), message: String(e?.publicMessage ?? "").slice(0, 300) };
  } finally { await rm(scratchDir, { recursive: true, force: true }).catch(() => {}); }
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  const [configPath, runnerPath, scratchRoot] = process.argv.slice(2);
  const { runSandboxedProcess } = await import(pathToFileURL(runnerPath).href);
  let buf = ""; let done = false;
  const finish = async (line) => { if (done) return; done = true;
    const out = await handle(line, { configPath, runSandboxedProcess, scratchRoot }).catch(() => ({ ok: false, code: "runner_failed" }));
    process.stdout.write(JSON.stringify(out) + "\n", () => process.exit(0)); };
  process.stdin.on("data", (c) => { buf += c; if (buf.length > 512) return finish("{}"); const i = buf.indexOf("\n"); if (i >= 0) finish(buf.slice(0, i)); });
  process.stdin.on("end", () => finish(buf));
  setTimeout(() => finish("{}"), 5000).unref(); // a silent client cannot hold the instance
}
