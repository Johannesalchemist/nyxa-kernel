#!/usr/bin/env python3
"""Konsistenztest der Nano-Slot-Registry: 12 Slots, Pflichtfelder, existierende Evidenzpfade, Artefakt-Selbsttests, keine Produktions-Freigabe."""
import json, os, subprocess, sys, unittest
H = os.path.dirname(os.path.abspath(__file__)); MOD = os.path.abspath(os.path.join(H, "..", ".."))
R = json.load(open(os.path.join(H, "nano-slots-registry.json")))
class T(unittest.TestCase):
    def test_twelve_unique(self):
        ids = [s["id"] for s in R["slots"]]; self.assertEqual(ids, [f"nano.{i:02d}" for i in range(1, 13)])
    def test_fields(self):
        for s in R["slots"]:
            for k in ("role", "kind", "state", "evidence", "artifact", "baseline", "next", "blockers"): self.assertIn(k, s, s["id"])
            self.assertNotIn("PRODUCTION", s["state"].upper().replace("DEV_", ""))
    def test_evidence_exists(self):
        for s in R["slots"]:
            for e in s["evidence"]: self.assertTrue(os.path.exists(os.path.join(MOD, e)), f'{s["id"]}: {e}')
    def test_artifacts_selftest(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            subprocess.run([sys.executable, os.path.join(H, "nano-artifacts", "build_nano_artifacts.py"), d], check=True, stdout=subprocess.DEVNULL)
            subprocess.run([sys.executable, os.path.join(H, "nano-artifacts", "build_nano_dev_artifacts.py"), d], check=True, stdout=subprocess.DEVNULL)
            subprocess.run([sys.executable, os.path.join(H, "nano-artifacts", "build_nano_dev2_artifacts.py"), d], check=True, stdout=subprocess.DEVNULL)
            subprocess.run([sys.executable, os.path.join(H, "nano-artifacts", "build_nano03_realtext_artifact.py"), d], check=True, stdout=subprocess.DEVNULL)
            for s, key in [(s, k) for s in R["slots"] for k in ("artifact", "artifact_dev2", "artifact_realtext") if s.get(k)]:
                if True:
                    name = os.path.basename(s[key]); r = subprocess.run([sys.executable, os.path.join(d, name, "selftest.py")], capture_output=True, text=True)
                    self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                    m = json.load(open(os.path.join(d, name, "manifest.json"))); self.assertEqual(m["status"], "DEV_ARTEFACT"); self.assertEqual(m["production"], "NO-GO")
    def test_qualification_state_matches_evidence(self):
        import glob
        latest = {}
        for f in sorted(glob.glob(os.path.join(H, "nano-dev", "evidence_nano*_20261211.json"))) + sorted(glob.glob(os.path.join(H, "nano-dev", "evidence_dev2_nano*_20261211.json"))):
            for k, v in json.load(open(f))["slots"].items(): latest[k] = v["status"]
        for k, st in latest.items():
            s = [x for x in R["slots"] if x["id"] == k][0]; self.assertEqual(s["state"], st, k)
if __name__ == "__main__": unittest.main()
