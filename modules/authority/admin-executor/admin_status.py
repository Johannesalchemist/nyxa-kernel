"""Bounded, read-only projection of an admin executor receipt by grant ID.

Run only in a service already authorized to read the root-owned receipt directory.
The caller supplies a grant ID, never a path. No execution or authority is granted.
"""

import json
import os
import re
import stat
from pathlib import Path


UUID = re.compile(r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\Z")
HEX = re.compile(r"[0-9a-f]{64}\Z")
RECEIPT = re.compile(r"[0-9]+-([0-9a-f-]{36})-[0-9a-f]{12}\.json\Z")
STATUSES = {"APPLIED", "FAILED", "ROLLED_BACK", "DENIED"}
MAX_BYTES = 65536


def lookup_admin_receipt(receipts: Path, grant_id: str, *, owner_uid: int = 0) -> dict:
    """Return only fixed, non-secret fields; fail closed on ambiguous receipts."""
    if not isinstance(grant_id, str) or not UUID.fullmatch(grant_id):
        return {"error": "invalid_grant_id"}
    matches = []
    try:
        root = os.stat(receipts, follow_symlinks=False)
        if not stat.S_ISDIR(root.st_mode) or root.st_uid != owner_uid or root.st_mode & 0o022:
            return {"error": "untrusted_receipt_directory"}
        with os.scandir(receipts) as entries:
            for entry in entries:
                m = RECEIPT.fullmatch(entry.name)
                if m and m.group(1) == grant_id:
                    matches.append(entry.name)
                    if len(matches) > 1:
                        return {"error": "ambiguous_receipt"}
        if not matches:
            return {"error": "unknown_grant"}
        # dir_fd and O_NOFOLLOW prevent a symlink substitution between listing and open.
        directory = os.open(receipts, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            fd = os.open(matches[0], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
            try:
                info = os.fstat(fd)
                if (not stat.S_ISREG(info.st_mode) or info.st_uid != owner_uid or
                        info.st_mode & 0o022 or info.st_nlink != 1 or info.st_size > MAX_BYTES):
                    return {"error": "invalid_receipt"}
                raw = os.read(fd, MAX_BYTES + 1)
                if len(raw) > MAX_BYTES:
                    return {"error": "invalid_receipt"}
            finally:
                os.close(fd)
        finally:
            os.close(directory)
        data = json.loads(raw)
    except (OSError, ValueError, UnicodeError, json.JSONDecodeError):
        return {"error": "receipt_unavailable"}
    if not isinstance(data, dict) or data.get("schema") != "nyxa-admin-receipt-v1" or data.get("grant_id") != grant_id:
        return {"error": "invalid_receipt"}
    status, bundle = data.get("status"), data.get("bundle_sha256")
    if status not in STATUSES or not isinstance(bundle, str) or not HEX.fullmatch(bundle):
        return {"error": "invalid_receipt"}
    result = data.get("result")
    steps = result.get("steps") if isinstance(result, dict) else None
    verification = "UNKNOWN"
    if isinstance(steps, list):
        checks = [step for step in steps if isinstance(step, dict) and step.get("mode") == "--verify"]
        if len(checks) == 1 and type(checks[0].get("rc")) is int:
            verification = "PASSED" if checks[0]["rc"] == 0 else "FAILED"
        elif len(checks) > 1:
            return {"error": "invalid_receipt"}
    return {"grant_id": grant_id, "bundle_sha256": bundle, "status": status, "verification": verification}
