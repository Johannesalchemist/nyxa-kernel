import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flow_pack as fp

SHOTS = [{"id": "s1", "prompt": "Dawn over a quiet city", "seconds": 8},
         {"id": "s2", "prompt": "A face turns toward light", "seconds": 8},
         {"id": "s3", "prompt": "Hands open, light spills", "seconds": 6}]


class T(unittest.TestCase):
    def test_pack_ok_and_owner_action_flags(self):
        pk = fp.make_pack(SHOTS, "t")
        self.assertTrue(pk["owner_action_required"] and pk["paid_or_credit_use"])
        self.assertEqual((pk["total_seconds"], pk["final_seconds_after_xfade"]), (22, 20.8))
        self.assertIn("s1.mp4", fp.render_md(pk))

    def test_pack_rejects(self):
        for bad in ([], [dict(SHOTS[0], seconds=5)], [dict(SHOTS[0], prompt=" ")], [SHOTS[0], SHOTS[0]],
                    [dict(SHOTS[0], id="../x")], [dict(SHOTS[0], seconds=4)], [SHOTS[0], dict(SHOTS[1], id="s9", seconds=10), dict(SHOTS[2], id="s8", seconds=10)]):
            with self.assertRaises(fp.PackError):
                fp.make_pack(bad, "t")

    def _folder(self, names):
        d = tempfile.mkdtemp()
        for n in names:
            with open(os.path.join(d, n), "wb") as f:
                f.write(b"x" + n.encode())
        return d

    def test_verify_ok_makes_fragment_with_unverified_license(self):
        pk = fp.make_pack(SHOTS, "t")
        d = self._folder(["s1.mp4", "s2.mp4", "s3.mp4"])
        r = fp.verify(pk, d, probe=lambda p: {"width": 720, "height": 1280, "codec": "h264", "duration": {"s1.mp4": 8.0, "s2.mp4": 8.1, "s3.mp4": 6.0}[os.path.basename(p)]})
        self.assertTrue(r["all_ok"])
        self.assertTrue(all(v["license"].startswith("UNVERIFIED") for v in r["spec_fragment"]["sources"].values()))
        self.assertEqual(len(r["spec_fragment"]["timeline"]), 3)

    def test_verify_flags_missing_wrong_duration_and_format(self):
        pk = fp.make_pack(SHOTS, "t")
        d = self._folder(["s1.mp4", "s2.mp4"])
        def pr(p):
            n = os.path.basename(p)
            return {"width": 1280, "height": 720, "codec": "h264", "duration": 8.0} if n == "s1.mp4" else {"width": 720, "height": 1280, "codec": "h264", "duration": 5.0}
        r = fp.verify(pk, d, probe=pr)
        self.assertFalse(r["all_ok"]); self.assertIsNone(r["spec_fragment"])
        probs = {x["id"]: x["problem"] for x in r["results"]}
        self.assertIn("9:16", probs["s1"]); self.assertIn("Dauer", probs["s2"]); self.assertEqual(probs["s3"], "Datei fehlt")

    def test_cli_pack_roundtrip(self):
        d = tempfile.mkdtemp(); sp = os.path.join(d, "shots.json")
        with open(sp, "w") as f:
            json.dump(SHOTS, f)
        self.assertEqual(fp.main(["pack", sp, os.path.join(d, "o"), "--title", "x"]), 0)
        self.assertTrue(os.path.isfile(os.path.join(d, "o", "flow_pack.md")))
        self.assertEqual(fp.main(["verify", os.path.join(d, "o", "flow_pack.json"), d]), 1)  # Clips fehlen -> rc 1


if __name__ == "__main__":
    unittest.main()
