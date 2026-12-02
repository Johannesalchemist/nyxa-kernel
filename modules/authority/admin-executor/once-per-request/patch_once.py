#!/usr/bin/env python3
"""Authority V2 / P0 finding 2026-12-02: one staged request (bundle sha) was executed twice, once per owner grant (058f82b7 and
beef70fd for request f2403b67). The executor reserved grant_id and nonce, but nothing per request. Patch: claim_once additionally
reserves `artifact-<bundle sha256>` (O_EXCL, fsync of file and ledger directory) BEFORE execution. Default: at most one effective
execution per request. An intended repeat is a new request (new bundle bytes, e.g. a renewal line), i.e. separately modelled and
separately approved. Reservations are never released: a crash after reserving fails closed (no automatic re-run); orphaned
reservations (marker without receipt) are listed by ledger_report.py. Input pinned, anchor count-checked.
usage: patch_once.py <admin_executor.py in> <out> <expected input sha256>"""
import hashlib, sys
from pathlib import Path
OLD = '''def claim_once(ledger: Path, claims):
    """O_EXCL reservation of grant_id AND nonce before any execution (at-most-once, survives crashes/restarts)."""
    for key in (f"grant-{claims['grant_id']}", f"nonce-{claims['nonce']}"):
        try:
            fd = os.open(ledger / key, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        except FileExistsError:
            raise Denied("grant_already_used")
        with os.fdopen(fd, "w") as f: f.write(json.dumps({"at": int(time.time()), "artifact": claims["artifact_sha256"]})); f.flush(); os.fsync(f.fileno())
'''
NEW = '''def claim_once(ledger: Path, claims):
    """O_EXCL reservation of grant_id, nonce AND the request (bundle sha256) before any execution: at most one effective execution
    per grant and per request, durable across crashes/restarts (file and directory fsync). A repeat needs a new request."""
    keys = ((f"grant-{claims['grant_id']}", "grant_already_used"), (f"nonce-{claims['nonce']}", "grant_already_used"),
            (f"artifact-{claims['artifact_sha256']}", "request_already_executed"))
    dfd = os.open(ledger, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for key, reason in keys:
            try:
                fd = os.open(key, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=dfd)
            except FileExistsError:
                raise Denied(reason)
            with os.fdopen(fd, "w") as f:
                f.write(json.dumps({"at": int(time.time()), "artifact": claims["artifact_sha256"], "grant_id": claims["grant_id"]})); f.flush(); os.fsync(f.fileno())
            os.fsync(dfd)
    finally: os.close(dfd)
'''
OLD2 = '''        c = verify_grant(envelope, binding, expected, public_key, hostname, now, subject)
        claim_once(ledger, c)
'''
NEW2 = '''        c = verify_grant(envelope, binding, expected, public_key, hostname, now, subject)
        receipt["grant_id"] = c["grant_id"]   # verified grants are named in DENIED receipts too (orphan accounting)
        claim_once(ledger, c)
'''
if __name__ == "__main__":
    src, dst, pin = sys.argv[1:4]; b = Path(src).read_bytes()
    if hashlib.sha256(b).hexdigest() != pin: raise SystemExit("ONCE_PATCH_REFUSED: input hash")
    t = b.decode()
    for o, n in ((OLD, NEW), (OLD2, NEW2)):
        if t.count(o) != 1: raise SystemExit("ONCE_PATCH_REFUSED: anchor")
        t = t.replace(o, n)
    compile(t, "admin_executor.py", "exec")
    Path(dst).write_bytes(t.encode()); print("admin_executor.py", hashlib.sha256(t.encode()).hexdigest())
