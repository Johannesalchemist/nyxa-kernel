#!/usr/bin/env python3
"""Install step for the once-per-request patch: create `artifact-<sha>` markers for every bundle that already has an execution
receipt (APPLIED / FAILED / ROLLED_BACK) or an orphaned legacy grant marker (which records the artifact), so an old request cannot be executed again by a fresh grant. Also reports orphaned
reservations (grant-* markers without a receipt). Idempotent; never deletes. usage: ledger_backfill.py <ledger> <receipts> [--dry-run]"""
import json, os, sys
from pathlib import Path
def backfill(ledger: Path, receipts: Path, dry=False):
    done, granted = {}, set()
    for r in sorted(receipts.glob("*.json")):
        try: d = json.loads(r.read_text())
        except Exception: continue
        if d.get("bundle_sha256") and (d.get("status") in ("APPLIED", "FAILED", "ROLLED_BACK", "STARTED") or "result" in d):
            done.setdefault(d["bundle_sha256"], d.get("grant_id"))
        if d.get("grant_id"): granted.add(d["grant_id"])
    # legacy grant markers carry {"artifact": sha}; a grant without receipt may have executed before a crash (REDTEAM H2)
    orphans = sorted(p.name[6:] for p in ledger.glob("grant-*") if p.name[6:] not in granted)
    unmapped = []
    for gid in orphans:
        try: s = json.loads((ledger / f"grant-{gid}").read_text()).get("artifact", "")
        except Exception: s = ""
        if len(s) == 64: done.setdefault(s, gid)
        else: unmapped.append(gid)
    created = []
    for s, gid in sorted(done.items()):
        if len(s) != 64 or any(c not in "0123456789abcdef" for c in s): continue
        p = ledger / f"artifact-{s}"
        if p.exists() or p.is_symlink(): continue
        if not dry:
            fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "w") as f: f.write(json.dumps({"backfilled_from_receipt": True, "grant_id": gid})); f.flush(); os.fsync(f.fileno())
        created.append(s)
    if not dry and not unmapped:
        init = ledger / "ledger-initialized"
        if not init.exists():
            fd = os.open(init, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "w") as f: f.write(json.dumps({"requests": len(done)})); f.flush(); os.fsync(f.fileno())
        dfd = os.open(ledger, os.O_RDONLY | os.O_DIRECTORY); os.fsync(dfd); os.close(dfd)
    return {"executed_or_reserved_requests": len(done), "markers_created": len(created), "orphaned_grant_reservations": orphans, "unmapped_orphans": unmapped}
def revoke(ledger: Path, shas, reason: str):
    """Controlled invalidation of superseded, never-executed requests: an artifact marker makes every later grant DENIED
    (request_already_reserved). Existing markers are left as they are."""
    done = []
    for s in shas:
        if len(s) != 64 or any(c not in "0123456789abcdef" for c in s): raise SystemExit(f"bad sha {s!r}")
        p = ledger / f"artifact-{s}"
        if p.exists() or p.is_symlink(): continue
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w") as f: f.write(json.dumps({"revoked": True, "reason": reason})); f.flush(); os.fsync(f.fileno())
        done.append(s)
    dfd = os.open(ledger, os.O_RDONLY | os.O_DIRECTORY); os.fsync(dfd); os.close(dfd)
    return done
def uncertain(receipts: Path):
    """STARTED receipts without a terminal receipt of the same grant: execution state unknown, must be reconciled by a human."""
    started, final = {}, set()
    for r in receipts.glob("*.json"):
        try: d = json.loads(r.read_text())
        except Exception: continue
        if d.get("status") == "STARTED": started[d.get("grant_id")] = d.get("bundle_sha256")
        elif d.get("grant_id"): final.add(d["grant_id"])
    return {g: s for g, s in started.items() if g not in final}
def reserved_without_receipt(ledger: Path, receipts: Path):
    """Request reservations (not backfilled) whose grant has no receipt at all: crash between reservation and the STARTED
    record. Execution never started from the bundle's view of the ledger, but the request stays blocked until reconciled."""
    named = set()
    for r in receipts.glob("*.json"):
        try: g = json.loads(r.read_text()).get("grant_id")
        except Exception: continue
        if g: named.add(g)
    out = {}
    for m in ledger.glob("artifact-*"):
        try: d = json.loads(m.read_text())
        except Exception: d = {}
        if not d.get("backfilled_from_receipt") and not d.get("revoked") and d.get("grant_id") not in named: out[m.name[9:]] = d.get("grant_id")
    return out
if __name__ == "__main__":
    if len(sys.argv) > 3 and sys.argv[3] == "--revoke":
        print(json.dumps({"revoked": revoke(Path(sys.argv[1]), sys.argv[4:], "superseded request, never executed")})); sys.exit(0)
    r = backfill(Path(sys.argv[1]), Path(sys.argv[2]), "--dry-run" in sys.argv); r["uncertain_executions"] = uncertain(Path(sys.argv[2])); r["reserved_without_receipt"] = reserved_without_receipt(Path(sys.argv[1]), Path(sys.argv[2]))
    print(json.dumps(r)); sys.exit(3 if r["unmapped_orphans"] else 0)   # install aborts until unmapped legacy orphans are reconciled
