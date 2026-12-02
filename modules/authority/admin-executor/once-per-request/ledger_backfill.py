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
        if d.get("status") in ("APPLIED", "FAILED", "ROLLED_BACK") and d.get("bundle_sha256"): done.setdefault(d["bundle_sha256"], d.get("grant_id"))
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
    return {"executed_or_reserved_requests": len(done), "markers_created": len(created), "orphaned_grant_reservations": orphans, "unmapped_orphans": unmapped}
if __name__ == "__main__":
    print(json.dumps(backfill(Path(sys.argv[1]), Path(sys.argv[2]), "--dry-run" in sys.argv)))
