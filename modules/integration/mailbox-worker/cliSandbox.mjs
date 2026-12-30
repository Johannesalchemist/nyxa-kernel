// H6 v3 (Codex m-4a4e8a1f HIGH: shared UID): the Claude CLI runs in its OWN per-connection unit (nyxa-claude-cli@.service,
// User=nyxa-claude-cli, socket-activated, Accept=yes). It never sees the spool, the results, the heartbeat or the job nonce: it
// gets the prompt on stdin and answers with ONE JSON line on stdout. The runner (nyxa-claude) alone writes results. Network:
// none (PrivateNetwork); the only way out is the credential proxy socket via a loopback forwarder inside this namespace.
// Output scan runs on the FULL streams (Codex MEDIUM: late marker after the buffer cap), independent of what is kept.
// Lessons: docs/lessons (L-H6). Provenance: Claude Code, 2026-12-09.
import { spawn } from "node:child_process"; import fs from "node:fs"; import path from "node:path";
import { claudeArgs, claudeEnv, jobWorkdir, startForwarder, promptFor } from "./runner-claude.mjs";
import { leaks } from "./leakScan.mjs";
export const CLI = { bin: "/opt/nyxa-claude-runner/node_modules/@anthropic-ai/claude-code-linux-x64/claude", proxySocket: "/run/nyxa-claude-proxy/api.sock",
  maxPromptBytes: 64 * 1024, keepStdout: 4 * 1024 * 1024, keepStderr: 64 * 1024 };
/** Streaming scanner: every byte is scanned (with overlap across chunks), only the kept part is bounded. */
export function streamScanner(keep) {
  let kept = "", tail = "", hit = false, total = 0;
  return { push(d) { const s = String(d); total += s.length; const w = tail + s; if (!hit && leaksEncoded(w)) hit = true; tail = w.slice(-1024); if (kept.length < keep) kept += s.slice(0, keep - kept.length); },
    get kept() { return kept; }, get hit() { return hit; }, get truncated() { return total > keep; } };
}
export function leaksEncoded(t) {
  if (leaks(t, [])) return true;
  // m-c7119c0d: a window may start mid-run, so every alignment is decoded (base64: 4 offsets, hex: 2); %XX is decoded per escape
  for (const run of t.match(/[A-Za-z0-9+/_-]{24,}={0,2}/g) ?? []) for (let o = 0; o < 4; o++)
    if (leaks(Buffer.from(run.slice(o).replace(/-/g, "+").replace(/_/g, "/"), "base64").toString("latin1"), [])) return true;
  for (const run of t.match(/[0-9a-f]{40,}/gi) ?? []) for (let o = 0; o < 2; o++) if (leaks(Buffer.from(run.slice(o), "hex").toString("latin1"), [])) return true;
  const pd = t.replace(/%([0-9a-f]{2})/gi, (_, h) => String.fromCharCode(parseInt(h, 16))); if (pd !== t && leaks(pd, [])) return true;
  return false;
}
/** One job: fresh work dir + HOME, loopback forwarder to the proxy, CLI with placeholder token. Injectable for tests. */
export async function runCli({ prompt, timeoutMs }, { cfg = CLI, spawnFn = spawn, forward = startForwarder, tmp } = {}) {
  if (typeof prompt !== "string" || Buffer.byteLength(prompt) > cfg.maxPromptBytes) return { status: null, signal: null, stdout: "", stderr: "prompt_invalid", leak: false };
  let fw; try { fw = await forward(cfg.proxySocket); } catch { return { status: null, signal: null, stdout: "", stderr: "proxy_unavailable", leak: false }; }
  const work = jobWorkdir(tmp), home = jobWorkdir(tmp);
  try {
    return await new Promise((resolve) => {
      const out = streamScanner(cfg.keepStdout), err = streamScanner(cfg.keepStderr); let killed = false;
      const c = spawnFn(cfg.bin, claudeArgs(work), { env: claudeEnv(home, fw.port), cwd: work, stdio: ["pipe", "pipe", "pipe"] });
      const t = setTimeout(() => { killed = true; c.kill("SIGKILL"); }, Math.min(Number(timeoutMs) || 600_000, 1_800_000));
      c.stdout.on("data", (d) => out.push(d)); c.stderr.on("data", (d) => err.push(d));
      c.on("error", () => undefined);
      c.on("close", (status, signal) => { clearTimeout(t); resolve({ status: killed ? null : status, signal: killed ? "SIGKILL(timeout)" : signal,
        stdout: out.kept, stderr: err.kept.slice(-2000), leak: out.hit || err.hit, stdout_truncated: out.truncated }); });
      c.stdin.on("error", () => undefined); c.stdin.end(prompt);
    });
  } finally { await fw.close(); fs.rmSync(work, { recursive: true, force: true }); fs.rmSync(home, { recursive: true, force: true }); }
}
// service entry: stdin = one JSON line {prompt, timeoutMs}; stdout = one JSON line (socket-activated, Accept=yes)
if (process.argv[1] && process.argv[1].endsWith("cliSandbox.mjs")) {
  let buf = ""; process.stdin.setEncoding("utf8");
  process.stdin.on("data", (d) => { buf += d; if (buf.length > CLI.maxPromptBytes * 2) { process.stdin.pause(); return process.stdout.end(JSON.stringify({ status: null, stderr: "request_too_large", leak: false }) + "\n", () => process.exit(0)); }
    const i = buf.indexOf("\n"); if (i < 0) return; process.stdin.pause();
    let req; try { req = JSON.parse(buf.slice(0, i)); } catch { req = {}; }
    runCli(req).then((r) => process.stdout.end(JSON.stringify(r) + "\n", () => process.exit(0))); });   // m-c7119c0d: exit only after the reply is flushed
}
