// NYXA runtime client for the isolated post-patch test runner (R10 variant A). Installed into dist/connector/.
// Sends only the approved target id; any failure is fail-closed (ConnectorError -> the connector rolls the patch back).
import { connect } from "node:net";
import { ConnectorError } from "./errors.js";
export const TEST_RUNNER_SOCKET = "/run/nyxa-test-runner.sock";
export function runViaTestRunner(target, socketPath = TEST_RUNNER_SOCKET) {
    return new Promise((resolve, reject) => {
        const s = connect(socketPath); let buf = ""; let settled = false;
        const fail = (code) => { if (settled) return; settled = true; s.destroy(); reject(new ConnectorError(code, "Isolated test runner failed; the target result is unavailable.", "INVALID")); };
        const timer = setTimeout(() => fail("test_runner_timeout"), Number(target.timeoutMs) + 15000);
        s.on("connect", () => s.write(JSON.stringify({ targetId: target.id }) + "\n"));
        s.on("data", (c) => { buf += c; if (buf.length > 4 * 1024 * 1024) fail("test_runner_oversized"); });
        s.on("error", () => { clearTimeout(timer); fail("test_runner_unavailable"); });
        s.on("end", () => { clearTimeout(timer); if (settled) return;
            let r; try { r = JSON.parse(buf.trim()); } catch { return fail("test_runner_protocol"); }
            if (!r.ok) return fail(/^[a-z0-9_]{1,80}$/.test(r.code ?? "") ? r.code : "test_runner_failed");
            if (r.targetId !== target.id || !Number.isInteger(r.exitCode) || typeof r.timedOut !== "boolean") return fail("test_runner_protocol");
            settled = true; resolve({ exitCode: r.exitCode, stdout: String(r.stdout ?? ""), stderr: String(r.stderr ?? ""), timedOut: r.timedOut, truncated: !!r.truncated, redactions: Number(r.redactions) || 0 }); });
    });
}
