#!/usr/bin/env python3
"""Adds next_step to every error reply of the runtime: one import, one line in toolJsonResult. Input hash pinned.
usage: server_patch.py <server.js in> <out> [expected sha256]"""
import hashlib, sys
from pathlib import Path
PIN = "5ad526179690133ea1f0d460d8471ea7180a808f9f9dc630a556a63e883ea93d"
EDITS = [
('import { asConnectorError, ConnectorError } from "./connector/errors.js";\n',
 'import { asConnectorError, ConnectorError } from "./connector/errors.js";\nimport { withNextStep } from "./governance/nextStep.js";\n'),
('function toolJsonResult(payload, isError = false) {\n',
 'function toolJsonResult(payload, isError = false) {\n    if (isError)\n        payload = withNextStep(payload);\n')]
def patch(b, pin=PIN):
    if hashlib.sha256(b).hexdigest() != pin: raise SystemExit("PATCH_REFUSED: input hash")
    t = b.decode()
    for old, new in EDITS:
        if t.count(old) != 1: raise SystemExit("PATCH_REFUSED: anchor")
        t = t.replace(old, new)
    return t.encode()
if __name__ == "__main__":
    out = patch(Path(sys.argv[1]).read_bytes(), *sys.argv[3:4]); Path(sys.argv[2]).write_bytes(out); print("server.js", hashlib.sha256(out).hexdigest())
