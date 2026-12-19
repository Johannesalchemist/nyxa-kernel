#!/usr/bin/env python3
"""Human Gate addition for nyxa-digitalleria-publish-v1 on top of the R10 gate (input hash pinned). Same mechanics as the admin op:
dynamic generic-approval binding (TTL <= 300 s, one-shot per binding_id), reservation finished after grant issuance, signed subject
persisted per grant (authority-grants/frame-transactions/<gid>.json) so the executor/publisher can recompute transaction_digest.
usage: gate_patch_publish.py <in server.mjs> <out server.mjs> <expected input sha256>"""
import hashlib, sys
from pathlib import Path
EDITS = [
 ("dynamicOperations.set(ADMIN_OPERATION,{directory:ADMIN_OPERATION,open:openGenericApprovalBridge});\n",
  "dynamicOperations.set(ADMIN_OPERATION,{directory:ADMIN_OPERATION,open:openGenericApprovalBridge});\n"
  "const PUBLISH_OPERATION='nyxa-digitalleria-publish-v1';\ndynamicOperations.set(PUBLISH_OPERATION,{directory:PUBLISH_OPERATION,open:openGenericApprovalBridge});\n"),
 ("const isAdmin=verified.subject.operation_id===ADMIN_OPERATION;",
  "const isAdmin=verified.subject.operation_id===ADMIN_OPERATION||verified.subject.operation_id===PUBLISH_OPERATION;"),
]
def patch(t):
    for old, new in EDITS:
        if t.count(old) != 1: raise SystemExit(f"GATE_PUBLISH_PATCH_REFUSED: anchor count {t.count(old)}")
        t = t.replace(old, new)
    return t
if __name__ == "__main__":
    src, dst, want = sys.argv[1:4]; data = Path(src).read_bytes()
    if hashlib.sha256(data).hexdigest() != want: raise SystemExit("GATE_PUBLISH_PATCH_REFUSED: input hash mismatch")
    out = patch(data.decode()); Path(dst).write_text(out); print(hashlib.sha256(out.encode()).hexdigest())
