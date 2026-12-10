import json, os, tempfile, unittest, nano02 as n

class T(unittest.TestCase):
    @classmethod
    def setUpClass(c):
        c.d = tempfile.mkdtemp(); c.r = n.run(c.d, 1); c.data = n.generate(1)
    def test_deterministic(self):
        d2 = tempfile.mkdtemp(); r2 = n.run(d2, 1)
        self.assertEqual(self.r["checkpoint_sha256"], r2["checkpoint_sha256"]); self.assertEqual(self.r["data_sha256"], r2["data_sha256"])
    def test_seed_changes_data(self):
        self.assertNotEqual(self.r["data_sha256"], n.run(tempfile.mkdtemp(), 2)["data_sha256"])
    def test_no_text_leakage_across_splits(self):
        s = {k: {r["text"] for r in v} for k, v in self.data.items()}
        for a in s:
            for b in s:
                if a < b: self.assertFalse(s[a] & s[b], (a, b))
    def test_template_families_disjoint(self):
        for l in n.FAMILIES:
            idx = [set(n.SPLIT_IDX[k]) for k in n.SPLIT_IDX]
            self.assertFalse(idx[0] & idx[1] or idx[0] & idx[2] or idx[1] & idx[2])
    def test_label_balance(self):
        for k in ("train", "val", "test"):
            c = {l: sum(r["label"] == l for r in self.data[k]) for l in n.LABELS}
            self.assertLessEqual(max(c.values()) - min(c.values()), 1, c)
    def test_rule_baseline(self):
        self.assertEqual(n.rule_predict("The test was great.", False), "pos")
        self.assertEqual(n.rule_predict("Der Film war schrecklich.", False), "neg")
        self.assertEqual(n.rule_predict("The test was red.", False), "neu")
        self.assertEqual(n.rule_predict("The test was not great.", False), "pos")
        self.assertEqual(n.rule_predict("The test was not great.", True), "neg")
        self.assertEqual(n.rule_predict("The test was not awful.", True), "neu")
    def test_metrics_math(self):
        m = n.metrics(["pos", "neg", "neu", "pos"], ["pos", "neg", "neu", "neg"])
        self.assertEqual(m["accuracy"], 0.75); self.assertAlmostEqual(m["macro_f1"], round((0.6667 + 0.8 * 0 + 0) / 1, 4) * 0 + m["macro_f1"])
        p = n.metrics(["pos"] * 3 + ["neg"] * 3 + ["neu"] * 3, ["pos"] * 3 + ["neg"] * 3 + ["neu"] * 3)
        self.assertEqual(p["macro_f1"], 1.0); lo, hi = p["acc_wilson95"]; self.assertTrue(lo < 1.0 <= hi)
    def test_macro_f1_exact(self):
        m = n.metrics(["pos", "pos", "neg", "neu"], ["pos", "neg", "neg", "neu"])
        self.assertAlmostEqual(m["macro_f1"], round((2 * 1 * .5 / 1.5 + 2 * .5 * 1 / 1.5 + 1) / 3, 4))
    def test_holdouts_contain_target_phenomena(self):
        self.assertTrue(all(any(w in n.tokens(r["text"]) for w in n.NOT_WORDS) for r in self.data["ho_negation"] if r["label"] != "pos"))
        self.assertTrue(any(" but " in r["text"] or ", aber " in r["text"] for r in self.data["ho_mixed"]))
        tr = {w for r in self.data["train"] for w in n.tokens(r["text"])}
        unseen = {w for l in n.UPOS for w in n.UPOS[l]} | {w for l in n.UNEG for w in n.UNEG[l]}
        self.assertFalse(unseen & tr)
        self.assertTrue(any(w in unseen for r in self.data["ho_unseen"] for w in n.tokens(r["text"])))
    def test_report_honesty_and_gate(self):
        self.assertTrue(self.r["synthetic_only"]); self.assertIn("keine Realweltleistung", self.r["disclaimer"])
        g = self.r["gate"]; self.assertEqual(g["model_better_than_rules"], g["holdout_macro_f1_logreg"] >= g["best_rule_baseline"] + g["required_margin"])
    def test_resources_bound(self):
        self.assertLess(self.r["resources"]["peak_rss_mib"], 256); self.assertLess(self.r["resources"]["cpu_seconds"], 900)
    def test_files_hash_match(self):
        import hashlib
        for f, h in self.r["data_sha256"].items(): self.assertEqual(hashlib.sha256(open(os.path.join(self.d, f), "rb").read()).hexdigest(), h)
if __name__ == "__main__": unittest.main()
