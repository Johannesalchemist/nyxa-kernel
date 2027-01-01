import json, os, sys, tempfile, unittest, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import script_adapter as sa

SPEC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "social", "specs", "meet-sophia.json")


def args(**kw):
    d = dict(base_spec=SPEC, brief="b", langs="en,de", live=False, owner_approved=False, model=None,
             max_tokens=1500, max_eur=None, price_eur_per_mtok=None, run_id="t1", out=None)
    d.update(kw); return argparse.Namespace(**d)


def good(total):
    c = {k: "x" for k in sa.CARD_KEYS}
    return {"concept": "c", "cards": {"en": c, "de": c},
            "subs": {"en": [[0.1, 1.0, "hi"], [1.2, 2.0, "there"]], "de": [[0.1, 1.0, "hallo"]]}}


def transport_for(payload, seen=None):
    def t(url, body, headers):
        if seen is not None: seen.append((url, headers))
        return json.dumps({"choices": [{"message": {"content": json.dumps(payload)}}]}).encode()
    return t


LIVE = dict(live=True, owner_approved=True, model="m/x", max_eur=0.5, price_eur_per_mtok=1.0)


class T(unittest.TestCase):
    def test_dry_run_default_no_network_no_key(self):
        def boom(*a): raise AssertionError("network")
        r = sa.run(args(), env={}, transport=boom)
        self.assertEqual((r["mode"], r["network"]), ("dry-run", False))

    def test_live_refused_without_each_gate(self):
        for k in ("owner_approved", "model", "max_eur", "price_eur_per_mtok"):
            kw = dict(LIVE); kw[k] = None if k != "owner_approved" else False
            with self.assertRaises(sa.AdapterError, msg=k):
                sa.run(args(**kw), env={"OPENROUTER_API_KEY": "k"}, transport=transport_for(good(0)))

    def test_live_refused_without_key(self):
        with self.assertRaises(sa.AdapterError):
            sa.run(args(**LIVE), env={}, transport=transport_for(good(0)))

    def test_cost_cap(self):
        with self.assertRaises(sa.AdapterError):
            sa.run(args(**dict(LIVE, max_eur=1e-9)), env={"OPENROUTER_API_KEY": "k"}, transport=transport_for(good(0)))

    def test_live_ok_merge_keeps_sources_and_marks_candidate(self):
        seen = []
        KEY = "sk-or-TESTSECRET-9f3a"
        r = sa.run(args(**LIVE), env={"OPENROUTER_API_KEY": KEY}, transport=transport_for(good(0), seen))
        base = json.load(open(SPEC, encoding="utf-8")); s = r["spec"]
        self.assertEqual(s["sources"], base["sources"]); self.assertEqual(s["timeline"], base["timeline"])
        self.assertEqual((s["status"], s["expected_cost_eur"]), ("candidate", 0.5))
        self.assertTrue(s["id"].startswith(base["id"]))
        self.assertEqual(seen[0][0], sa.URL)
        self.assertNotIn(KEY, json.dumps(r))  # Schluessel taucht im Ergebnis nicht auf
        self.assertEqual(seen[0][1]["Authorization"], "Bearer " + KEY)  # wird nur im Header gesendet

    def test_validation_rejects(self):
        spec = json.load(open(SPEC, encoding="utf-8")); total = sa.total_seconds(spec)
        def bad(f):
            p = good(total); f(p)
            with self.assertRaises(sa.AdapterError): sa.validate_texts(p, spec, ["en", "de"])
        bad(lambda p: p["subs"]["en"].append([1.5, 2.5, "overlap"]))
        bad(lambda p: p["subs"]["en"].append([total, total + 1, "outside"]))
        bad(lambda p: p["subs"]["en"].__setitem__(0, [0.1, 1.0, "x" * 200]))
        bad(lambda p: p["cards"]["de"].pop("end"))
        bad(lambda p: p.pop("concept"))
        bad(lambda p: p["subs"].pop("de"))

    def test_non_json_answer(self):
        with self.assertRaises(sa.AdapterError):
            sa.call_openrouter([], "m", 10, "k", lambda *a: b"not json")

    def test_cli_dry_run_exit0(self):
        self.assertEqual(sa.main([SPEC, "brief"]), 0)


if __name__ == "__main__":
    unittest.main()
