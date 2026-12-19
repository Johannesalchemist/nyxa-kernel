import json, os, tempfile, unittest
from pathlib import Path
from admin_status_project import project

GRANT = "a96d197b-ccfe-4c5e-a361-945ccdad1923"
HASH = "3fb6ef715c40d53c505e91479d120b7ceddb2dfa2f88f8bf607b3e2b72801543"


class ProjectionTest(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.rec, self.out = Path(t.name) / "r", Path(t.name) / "o"
        self.rec.mkdir(mode=0o750); self.out.mkdir(mode=0o750)

    def put(self, name, data):
        (self.rec / name).write_text(json.dumps(data)); os.chmod(self.rec / name, 0o640)

    def test_only_four_fields_leave_the_admin_tree(self):
        self.put(f"1-{GRANT}-aaaaaaaaaaaa.json", {"schema": "nyxa-admin-receipt-v1", "grant_id": GRANT, "bundle_sha256": HASH, "status": "APPLIED",
                 "bundle_path": "/secret/path", "reason": "SECRET", "result": {"steps": [{"mode": "--verify", "rc": 0, "stdout_tail": "SECRET"}]}})
        self.put("2-denied-bbbbbbbbbbbb.json", {"schema": "nyxa-admin-receipt-v1", "status": "DENIED", "reason": "SECRET"})
        r = project(self.rec, self.out, os.getegid(), owner_uid=os.geteuid())
        self.assertEqual(r, {"written": 1, "skipped": 0})
        files = sorted(p.name for p in self.out.iterdir())
        self.assertEqual(files, [f"{GRANT}.json"])
        raw = (self.out / files[0]).read_text()
        self.assertNotIn("SECRET", raw); self.assertNotIn("/secret", raw)
        self.assertEqual(json.loads(raw), {"grant_id": GRANT, "bundle_sha256": HASH, "status": "APPLIED", "verification": "PASSED"})
        self.assertEqual(os.stat(self.out / files[0]).st_mode & 0o777, 0o640)

    def test_invalid_receipt_is_skipped_not_projected(self):
        self.put(f"1-{GRANT}-aaaaaaaaaaaa.json", {"schema": "other", "grant_id": GRANT})
        self.assertEqual(project(self.rec, self.out, os.getegid(), owner_uid=os.geteuid()), {"written": 0, "skipped": 1})
        self.assertEqual(list(self.out.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
