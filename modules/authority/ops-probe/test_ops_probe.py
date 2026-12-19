import json, os, tempfile, unittest
from pathlib import Path
import ops_probe as P
class T(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()); (self.d / "spool").mkdir(); (self.d / "res").mkdir(); (self.d / "rc").mkdir(); (self.d / "led").mkdir()
        P.RECEIPTS, P.LEDGER = self.d / "rc", self.d / "led"
    def req(self, probe, args, rid="a" * 32):
        (self.d / "spool" / f"{rid}.json").write_text(json.dumps({"id": rid, "probe": probe, "args": args})); P.process(self.d / "spool", self.d / "res")
        return json.loads((self.d / "res" / f"{rid}.json").read_text())
    def test_receipts_never_expose_output(self):
        (P.RECEIPTS / "1-g.json").write_text(json.dumps({"grant_id": "g", "bundle_sha256": "s", "status": "APPLIED", "result": {"steps": [{"mode": "--apply", "rc": 0, "stdout_tail": "SECRET"}]}}))
        r = self.req("receipts.latest", {"limit": 5}); self.assertTrue(r["ok"]); self.assertNotIn("SECRET", json.dumps(r)); self.assertEqual(r["data"][0]["steps"], [{"mode": "--apply", "rc": 0}])
    def test_allowlists(self):
        self.assertEqual(self.req("unit.state", {"unit": "ssh.service"})["error"], "unit_not_allowlisted")
        self.assertEqual(self.req("path.meta", {"path": "/etc/shadow"}, "b" * 32)["error"], "path_not_allowlisted")
        self.assertEqual(self.req("path.meta", {"path": "/var/lib/nyxa-admin/../../etc/shadow"}, "c" * 32)["error"], "path_invalid")
        self.assertEqual(self.req("journal.count", {"unit": "nyxa-sophia-shadow.service", "pattern": "anything"}, "d" * 32)["error"], "pattern_not_allowlisted")
        self.assertEqual(self.req("shell.exec", {}, "e" * 32)["error"], "probe_unknown")
    def test_path_meta_no_content(self):
        P.META_ROOTS = (str(self.d) + "/",); f = self.d / "x"; f.write_text("TOPSECRET")
        r = self.req("path.meta", {"path": str(f)}); self.assertTrue(r["ok"]); self.assertNotIn("TOPSECRET", json.dumps(r)); self.assertIn("sha256", r["data"])
        os.symlink("/etc/passwd", self.d / "l"); r = self.req("path.meta", {"path": str(self.d / "l")}, "f" * 32); self.assertEqual(r["data"]["type"], "link"); self.assertNotIn("sha256", r["data"])
    def test_bad_request_files(self):
        (self.d / "spool" / ("1" * 32 + ".json")).write_text(json.dumps({"id": "2" * 32, "probe": "ledger.summary"}))
        os.symlink("/etc/passwd", self.d / "spool" / ("3" * 32 + ".json")); P.process(self.d / "spool", self.d / "res")
        self.assertEqual(json.loads((self.d / "res" / ("1" * 32 + ".json")).read_text())["error"], "id_mismatch")
        self.assertEqual(json.loads((self.d / "res" / ("3" * 32 + ".json")).read_text())["ok"], False); self.assertEqual(list((self.d / "spool").iterdir()), [])
    def test_ledger_summary(self):
        (P.LEDGER / "ledger-initialized").write_text("{}"); (P.LEDGER / ("artifact-" + "a" * 64)).write_text("{}")
        r = self.req("ledger.summary", {}); self.assertEqual(r["data"], {"initialized": True, "artifact_markers": 1, "grant_markers": 0, "nonce_markers": 0})
if __name__ == "__main__": unittest.main()
