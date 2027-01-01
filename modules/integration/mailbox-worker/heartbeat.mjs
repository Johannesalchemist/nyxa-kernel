// Out-of-process heartbeat for runners that block their own event loop (Codex runner: spawnSync / runVector).
// A setInterval in the runner cannot fire while spawnSync blocks, so the refresh runs in a tiny child process.
// Contract with the poller (workerCore.mjs): <results>/<id>.hb contains the JOB NONCE; its mtime is the proof of life.
// The child dies with the runner (parent liveness check) and after a hard cap, so a hung or crashed runner stops beating
// and the lease expires as designed (BLOCKED, never a fake COMPLETED). The lease is NOT lengthened.
import { spawn } from "node:child_process";
import fs from "node:fs";

const CHILD = `
const fs = require("node:fs");
const [file, nonce, every, cap, ppid] = [process.argv[1], process.argv[2], +process.argv[3], +process.argv[4], +process.argv[5]];
const t0 = Date.now();
// P2: never revive or hijack another attempt's job: if the file now carries a DIFFERENT nonce, a newer attempt owns it -> this child ends.
const foreign = () => { try { const cur = fs.readFileSync(file, "utf8"); return cur !== "" && cur !== nonce; } catch (e) { return false; } };
const beat = () => { if (foreign()) process.exit(0); try { fs.writeFileSync(file, nonce, { mode: 0o640 }); } catch (e) { /* poller decides on staleness */ } };
const alive = () => { try { process.kill(ppid, 0); return true; } catch (e) { return false; } };
beat();
const iv = setInterval(() => { if (Date.now() - t0 > cap || !alive()) { clearInterval(iv); process.exit(0); } beat(); }, every);
`;

/** Starts the heartbeat for one job. Returns stop(). Never throws: no heartbeat == the old behaviour (lease timeout). */
export function startHeartbeat({ file, nonce, intervalMs = 30_000, maxMs = 20 * 60_000 }) {
  try { fs.writeFileSync(file, String(nonce), { mode: 0o640 }); } catch { /* ignore */ }
  let child = null;
  try {
    child = spawn(process.execPath, ["-e", CHILD, file, String(nonce), String(intervalMs), String(maxMs), String(process.pid)], { stdio: "ignore" });
    child.on("error", () => { child = null; });
  } catch { child = null; }
  return () => { try { child?.kill("SIGKILL"); } catch { /* already gone */ } child = null; };
}
