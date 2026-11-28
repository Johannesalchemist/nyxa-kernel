#!/usr/bin/env python3
"""Count-checked, hash-pinned patch of the runtime's SecureConnector.js: runInSandbox delegates to the isolated
test runner when its socket exists (otherwise unchanged behaviour). usage: runtime_patch.py <in> <out> <expected-in-sha256>"""
import hashlib, sys
from pathlib import Path
EDITS = [
 ('import { runFixedProcess, runSandboxedProcess } from "./processRunner.js";\n',
  'import { runFixedProcess, runSandboxedProcess } from "./processRunner.js";\nimport { existsSync } from "node:fs";\nimport { runViaTestRunner, TEST_RUNNER_SOCKET } from "./testRunnerClient.js";\n'),
 ('    async runInSandbox(target) {\n',
  '    async runInSandbox(target) {\n        // R10 variant A: agent processes keep RestrictNamespaces; the isolated runner owns the sandbox namespaces.\n        if (existsSync(TEST_RUNNER_SOCKET)) return await runViaTestRunner(target);\n'),
]
def patch(t):
    for old, new in EDITS:
        if t.count(old) != 1: raise SystemExit(f"RUNTIME_PATCH_REFUSED: anchor count {t.count(old)}: {old[:50]!r}")
        t = t.replace(old, new)
    return t
if __name__ == "__main__":
    src, dst, want = sys.argv[1:4]; data = Path(src).read_bytes()
    if hashlib.sha256(data).hexdigest() != want: raise SystemExit("RUNTIME_PATCH_REFUSED: input hash mismatch")
    out = patch(data.decode()); Path(dst).write_text(out); print(hashlib.sha256(out.encode()).hexdigest())
