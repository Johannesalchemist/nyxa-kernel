import json
import os
import tempfile
import unittest
from pathlib import Path

from admin_status import lookup_admin_receipt


GRANT = "a96d197b-ccfe-4c5e-a361-945ccdad1923"
HASH = "3fb6ef715c40d53c505e91479d120b7ceddb2dfa2f88f8bf607b3e2b72801543"


class ReceiptStatusTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.receipts = Path(self.tmp.name)
        self.name = f"1796302101-{GRANT}-8a95bca7f7de.json"
        self.data = {
            "schema": "nyxa-admin-receipt-v1", "grant_id": GRANT,
            "bundle_sha256": HASH, "status": "APPLIED",
            "result": {"steps": [{"mode": "--apply", "rc": 0}, {"mode": "--verify", "rc": 0,
                                   "stderr_tail": "NEVER_INCLUDE_THIS"}]},
            "bundle_path": "/private/NEVER_INCLUDE_THIS",
        }

    def write(self):
        (self.receipts / self.name).write_text(json.dumps(self.data))

    def test_minimal_projection_of_verified_receipt(self):
        self.write()
        self.assertEqual(lookup_admin_receipt(self.receipts, GRANT, owner_uid=os.geteuid()), {
            "grant_id": GRANT, "bundle_sha256": HASH,
            "status": "APPLIED", "verification": "PASSED",
        })

    def test_rejects_bad_id_and_ambiguous_receipts(self):
        self.assertEqual(lookup_admin_receipt(self.receipts, "../etc/passwd", owner_uid=os.geteuid()), {"error": "invalid_grant_id"})
        self.write()
        (self.receipts / f"1796302102-{GRANT}-aaaaaaaaaaaa.json").write_text(json.dumps(self.data))
        self.assertEqual(lookup_admin_receipt(self.receipts, GRANT, owner_uid=os.geteuid()), {"error": "ambiguous_receipt"})

    def test_symlink_and_mismatched_contents_fail_closed(self):
        target = self.receipts / "target.json"
        target.write_text(json.dumps(self.data))
        (self.receipts / self.name).symlink_to(target)
        self.assertEqual(lookup_admin_receipt(self.receipts, GRANT, owner_uid=os.geteuid()), {"error": "receipt_unavailable"})
        (self.receipts / self.name).unlink()
        self.data["grant_id"] = "00000000-0000-0000-0000-000000000000"
        self.write()
        self.assertEqual(lookup_admin_receipt(self.receipts, GRANT, owner_uid=os.geteuid()), {"error": "invalid_receipt"})

    def test_failed_verification_is_reported(self):
        self.data["status"] = "FAILED"
        self.data["result"]["steps"][1]["rc"] = 1
        self.write()
        self.assertEqual(lookup_admin_receipt(self.receipts, GRANT, owner_uid=os.geteuid())["verification"], "FAILED")


if __name__ == "__main__":
    unittest.main()
