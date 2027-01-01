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
    """At most one effective execution per grant AND per request (bundle sha256), durable across crashes (file + dir fsync).
    An existing request reservation is refused before the grant/nonce are burned; the final O_EXCL still decides races.
    Ledger I/O errors are fatal before execution. A repeat needs a new request (new bytes), separately approved."""
    art = f"artifact-{claims['artifact_sha256']}"
    keys = ((f"grant-{claims['grant_id']}", "grant_already_used"), (f"nonce-{claims['nonce']}", "grant_already_used"), (art, "request_already_reserved"))
    try:
        dfd = os.open(ledger, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError:
        raise Denied("ledger_io_error")
    try:
        st, pst = os.fstat(dfd), os.lstat(ledger.parent)
        if st.st_uid != os.geteuid() or st.st_mode & 0o077 or pst.st_uid != os.geteuid() or pst.st_mode & 0o022:
            raise Denied("ledger_untrusted")
        try:   # a reset/replaced ledger would erase replay history: refuse until the install backfill initialised it
            os.lstat("ledger-initialized", dir_fd=dfd)
        except FileNotFoundError:
            raise Denied("ledger_not_initialized")
        for key, reason in keys:   # report the first existing reservation without burning anything
            try:
                os.lstat(key, dir_fd=dfd)
            except FileNotFoundError:
                continue
            raise Denied(reason)
        for key, reason in keys:
            try:
                fd = os.open(key, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=dfd)
            except FileExistsError:
                raise Denied(reason)
            except OSError:
                raise Denied("ledger_io_error")
            try:
                with os.fdopen(fd, "w") as f:
                    f.write(json.dumps({"at": int(time.time()), "artifact": claims["artifact_sha256"], "grant_id": claims["grant_id"]})); f.flush(); os.fsync(f.fileno())
                os.fsync(dfd)
            except OSError:
                raise Denied("ledger_io_error")
    finally: os.close(dfd)
'''
OLD2 = '''        trusted_bundle(bundle_path, expected, owner_uid=os.geteuid())
        c = verify_grant(envelope, binding, expected, public_key, hostname, now, subject)
        claim_once(ledger, c)
        receipt.update(grant_id=c["grant_id"], bundle_sha256=expected, grant_sha256=sha(canonical(envelope).encode()), result=run_bundle(bundle_path, timeout_s))
'''
NEW2 = '''        data = trusted_bundle(bundle_path, expected, owner_uid=os.geteuid())
        c = verify_grant(envelope, binding, expected, public_key, hostname, now, subject)
        receipt["grant_id"] = c["grant_id"]   # named only after signature/scope/time verification (orphan accounting)
        if len(data) > 256_000: raise Denied("bundle_too_large")
        claim_once(ledger, c)
        # durable STARTED record between reservation and side effects: a crash leaves an explicit UNCERTAIN state that is
        # never retried automatically and never reported as success; operators reconcile it (ledger_report)
        write_receipt(receipts, {**receipt, "status": "STARTED", "bundle_sha256": expected}, now, c["grant_id"], "started")
        receipt.update(bundle_sha256=expected, grant_sha256=sha(canonical(envelope).encode()), result=run_snapshot(data, expected, timeout_s))
'''
OLD3 = '''def execute(envelope, binding, bundle_path: Path, public_key, ledger: Path, receipts: Path, hostname, now=None, timeout_s=300, subject=None):
'''
NEW3 = '''def write_receipt(receipts: Path, rec: dict, now, gid, kind):
    receipts.mkdir(parents=True, exist_ok=True)
    out = receipts / f"{now}-{gid}-{kind}-{os.urandom(6).hex()}.json"
    fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640)
    with os.fdopen(fd, "w") as f: json.dump(rec, f, indent=1); f.flush(); os.fsync(f.fileno())
    dfd = os.open(receipts, os.O_RDONLY | os.O_DIRECTORY); os.fsync(dfd); os.close(dfd)

def run_snapshot(data: bytes, expected: str, timeout_s=300):
    """Execute exactly the verified bytes: a private root 0700 directory holds a 0500 copy, re-hashed before running,
    so later changes to the stored path cannot alter what runs (red team REDTEAM-ONCE-1, H1)."""
    import shutil, tempfile
    for old in Path(tempfile.gettempdir()).glob("nyxa-admin-run-*"):   # leftovers of a dead executor only (owner pid gone)
        try:
            st = old.lstat()
            if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.geteuid(): continue
            try: pid = int((old / "owner.pid").read_text())
            except (OSError, ValueError): pid = 0
            if pid > 0:
                try: os.kill(pid, 0); continue          # owner still alive: never touch a live snapshot
                except ProcessLookupError: pass
            shutil.rmtree(old)
        except OSError: pass
    d = tempfile.mkdtemp(prefix="nyxa-admin-run-")
    try:
        Path(d, "owner.pid").write_text(str(os.getpid()))
        snap = Path(d) / "bundle.sh"
        fd = os.open(snap, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o500)
        with os.fdopen(fd, "wb") as f: f.write(data); f.flush(); os.fsync(f.fileno())
        if sha(snap.read_bytes()) != expected: raise Denied("snapshot_hash_mismatch")
        return run_bundle(snap, timeout_s)
    finally: shutil.rmtree(d, ignore_errors=True)

def execute(envelope, binding, bundle_path: Path, public_key, ledger: Path, receipts: Path, hostname, now=None, timeout_s=300, subject=None):
'''
if __name__ == "__main__":
    src, dst, pin = sys.argv[1:4]; b = Path(src).read_bytes()
    if hashlib.sha256(b).hexdigest() != pin: raise SystemExit("ONCE_PATCH_REFUSED: input hash")
    t = b.decode()
    for o, n in ((OLD, NEW), (OLD2, NEW2), (OLD3, NEW3)):
        if t.count(o) != 1: raise SystemExit("ONCE_PATCH_REFUSED: anchor")
        t = t.replace(o, n)
    compile(t, "admin_executor.py", "exec")
    Path(dst).write_bytes(t.encode()); print("admin_executor.py", hashlib.sha256(t.encode()).hexdigest())
