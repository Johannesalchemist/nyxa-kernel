"""Root-only projection of admin receipts to four non-secret status fields per grant.

Reads /var/lib/nyxa-admin/receipts through admin_status.lookup_admin_receipt (fail-closed parser) and writes
<out>/<grant_id>.json = {grant_id, bundle_sha256, status, verification}. Nothing else leaves the admin tree:
no paths, logs, output tails, reasons, claims or credentials. Files are 0640 root:<group>, written atomically.
usage: admin_status_project.py <receipts-dir> <out-dir> <reader-group>
"""
import grp, json, os, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from admin_status import lookup_admin_receipt, RECEIPT

FIELDS = ("grant_id", "bundle_sha256", "status", "verification")


def project(receipts: Path, out: Path, gid: int, owner_uid: int = 0) -> dict:
    grants = sorted({m.group(1) for n in os.listdir(receipts) if (m := RECEIPT.fullmatch(n))})
    written, skipped = 0, 0
    for g in grants:
        r = lookup_admin_receipt(receipts, g, owner_uid=owner_uid)
        if "error" in r or tuple(sorted(r)) != tuple(sorted(FIELDS)):
            skipped += 1
            continue
        data = json.dumps({k: r[k] for k in FIELDS}, sort_keys=True).encode()
        tmp = out / f".{g}.tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o640)
        try:
            os.write(fd, data)
            os.fchown(fd, owner_uid, gid)
            os.fchmod(fd, 0o640)
        finally:
            os.close(fd)
        os.replace(tmp, out / f"{g}.json")
        written += 1
    return {"written": written, "skipped": skipped}


if __name__ == "__main__":
    receipts, out, group = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    if os.geteuid() != 0:
        raise SystemExit("ADMIN_STATUS_PROJECT_REFUSED: requires root")
    st = os.stat(out, follow_symlinks=False)
    if st.st_uid != 0 or st.st_mode & 0o027:
        raise SystemExit("ADMIN_STATUS_PROJECT_REFUSED: untrusted out dir")
    print(json.dumps(project(receipts, out, grp.getgrnam(group).gr_gid)))
