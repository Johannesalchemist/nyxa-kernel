import re, unittest, copy, os
import ls_contract as C, ls_parser as P
HERE = os.path.dirname(os.path.abspath(__file__))
def chain(n): return [(x[0], x[1], x[2]) for x in P.strength_view({"root": n})]
class T(unittest.TestCase):
    def doc(self, s): d, r = P.parse(s); self.assertIsNone(r, s); self.assertEqual(C.validate(d), [], s); return d
    def view(self, s): return P.sentiment_view(self.doc(s))
    def test_relations_equal_relational_core(self):
        src = open(os.path.join(HERE, "../strategy-library/psl.mjs")).read()
        self.assertEqual(list(C.RELATIONS), eval(re.search(r"export const RELATIONS = Object.freeze\((\[[^\]]+\])\)", src).group(1)))
    # --- Ari contrast cases (m-505aac40) ---
    def test_never_said_it_was_great_is_denied_speech_act_not_negative_sentiment(self):
        d = self.doc("I never said it was great"); r = d["root"]
        self.assertEqual((r["op"], r["scope"], r["arg"]["op"]), ("not", "speech_act", "said")); self.assertIsNone(P.sentiment_view(d))   # nothing asserted
    def test_not_everyone_liked_it_is_quantifier_scope(self):
        d = self.doc("Not everyone liked it"); r = d["root"]
        self.assertEqual((r["op"], r["scope"], r["arg"]["op"], r["arg"]["q"]), ("not", "quantifier", "quant", "all")); self.assertEqual(P.sentiment_view(d), "neu")
        self.assertEqual(r["arg"]["arg"]["op"], "prop", "the negator must not ALSO negate the predicate (scope separation)")
    def test_not_only_great_but_cheap_keeps_both_propositions(self):
        d = self.doc("not only great but cheap"); r = d["root"]
        self.assertEqual(r["op"], "also"); self.assertEqual([a["predicate"] for a in r["args"]], ["great", "cheap"]); self.assertEqual(P.sentiment_view(d), "pos")
        self.assertGreaterEqual(d["uncertainty"], 0.15)   # 'cheap' is ambiguous
    def test_great_but_not_reliable_two_propositions_local_negation(self):
        d = self.doc("The tool was great but not reliable"); a, b = d["root"]["args"]
        self.assertEqual(d["root"]["op"], "but"); self.assertEqual(a["op"], "prop"); self.assertEqual((b["op"], b["scope"], b["arg"]["predicate"]), ("not", "predicate", "reliable"))   # negation does NOT touch 'great'
        self.assertEqual(P.sentiment_view(d), "neu")
    def test_hardly_good_differs_from_never_good_in_the_ast(self):
        h, n = self.doc("The tool was hardly good"), self.doc("The tool was never good")
        self.assertEqual(chain(h["root"]), [("predicate", "weak", "unspecified")]); self.assertEqual(chain(n["root"]), [("predicate", "full", "always")]); self.assertNotEqual(h["root"], n["root"])
    # --- older behaviour ---
    def test_subject_and_predicate_are_preserved(self):
        d = self.doc("The service was not great."); r = d["root"]["arg"]
        self.assertEqual((r["predicate"], r["pol"]), ("great", "pos")); self.assertEqual([e["text"] for e in d["entities"]], ["service"])
    def test_double_negation_litotes_neutral(self):
        self.assertEqual(self.view("It was never not great."), "pos"); self.assertEqual(self.view("Der Film war nicht schlecht."), "neu")
        self.assertEqual(self.view("The coffee was unimpressive."), "neg"); self.assertEqual(self.view("The tool was not red."), "neu")
    def test_negation_scope_is_local_not_global_count(self):   # v0.1 bug: global negator count
        self.assertEqual(self.view("The tool was never not great but small."), "pos")   # 'never not great' (pos) but 'small' neutral
    def test_abstention_and_calibrated_direction(self):
        for s in ("El servicio fue excelente.", "The weather today is cloudy and quite cold outside.", "blorp zzz qux"): self.assertIsNotNone(P.parse(s)[1], s)
        low = self.doc("The service was great.")["uncertainty"]; high = self.doc("Not everyone liked it")["uncertainty"]; self.assertLess(low, high)   # unknown subject => more uncertain
        self.assertGreater(self.doc("The service was great.")["uncertainty"], 0)   # never claim certainty 0
    # --- validator robustness / boundedness (m-505aac40) ---
    def test_validator_never_raises_on_garbage(self):
        d = self.doc("The service was great.")
        for bad in (None, 5, [], "x", {"schema": C.SCHEMA}, {**d, "entities": [None]}, {**d, "entities": [{"id": ["x"]}]}, {**d, "root": None}, {**d, "root": {"op": "not", "scope": "predicate", "arg": None}},
                    {**d, "relations": [None]}, {**d, "relations": [{"type": ["a"], "from": {}, "to": []}]}, {**d, "root": {"op": "and", "args": [None, None]}}):
            self.assertIsInstance(C.validate(bad), list); self.assertTrue(C.validate(bad), bad)
    def test_bool_and_unhashable_rejected(self):
        d = self.doc("The service was great."); d["uncertainty"] = True; self.assertIn("uncertainty", C.validate(d))
        d = self.doc("The service was great."); d["root"]["subject"] = ["e1"]; self.assertIn("root.subject_unknown_entity", C.validate(d))
        d = self.doc("The service was great."); d["root"]["pol"] = True; self.assertIn("root.pol", C.validate(d))
    def test_bounds_depth_and_nodes(self):
        d = self.doc("The service was great."); n = d["root"]
        for _ in range(20): n = {"op": "not", "scope": "predicate", "arg": n}
        d["root"] = n; self.assertTrue(any("too_deep" in x or "too_many" in x for x in C.validate(d)))
        d = self.doc("The service was great."); d["root"] = {"op": "and", "args": [d["root"]] * 8}; 
        e = {"op": "and", "args": [d["root"]] * 8}; self.assertIn("too_many_nodes", C.validate({**d, "root": e}))
    def test_relation_endpoints_must_exist_and_evidence_required(self):
        d = self.doc("The service was great."); d["relations"] = [{"type": "requires", "from": "e1", "to": "p1", "evidence": ["x"]}]; self.assertEqual(C.validate(d), [])
        d["relations"] = [{"type": "requires", "from": "e1", "to": "nope", "evidence": ["x"]}, {"type": "friend_of", "from": "e1", "to": "p1", "evidence": ["x"]}, {"type": "requires", "from": "e1", "to": "p1"}]
        v = C.validate(d); self.assertIn("relations[0].to_unknown_endpoint", v); self.assertIn("relations[1].type", v); self.assertIn("relations[2].evidence_missing", v)
    def test_negation_scope_required_and_no_sentiment_field(self):
        d = self.doc("The service was not great."); del d["root"]["scope"]; self.assertIn("root.scope_required", C.validate(d))
        d = self.doc("The service was great."); d["sentiment"] = "pos"; self.assertIn("sentiment_is_a_view_not_a_field", C.validate(d))
    # --- Kimi/Ari review m-67ef8817: no silent drops, scope/operand consistency, modality is out of scope (abstain, do not mislabel) ---
    def test_not_understood_clause_is_reported_not_dropped(self):
        d = self.doc("The tool was great but the weather is cloudy"); self.assertEqual(d["unparsed"], ["the weather is cloudy"]); self.assertTrue(d["incomplete"]); self.assertGreaterEqual(d["uncertainty"], 0.3)
        self.assertIsNone(P.sentiment_view(d)); self.assertEqual(P.sentiment_view(d, allow_incomplete=True), "pos")
    def test_validator_scope_operand_consistency_and_incomplete_needs_uncertainty(self):
        d = self.doc("The service was not great."); d["root"]["scope"] = "speech_act"; self.assertIn("root.scope_operand_mismatch", C.validate(d))
        d = self.doc("The service was not great."); d["root"]["scope"] = "quantifier"; self.assertIn("root.scope_operand_mismatch", C.validate(d))
        d = self.doc("I never said it was great"); d["root"]["scope"] = "predicate"; self.assertIn("root.scope_operand_mismatch", C.validate(d))
        d = self.doc("The service was great."); d["unparsed"] = ["x"]; d["uncertainty"] = 0.05; self.assertIn("unparsed_requires_uncertainty", C.validate(d))
        d = self.doc("The service was great."); d["unparsed"] = [5]; self.assertIn("unparsed_invalid", C.validate(d))
    def test_modality_negation_not_supported_abstains(self):
        for s in ("Du musst nicht kommen.", "Das muss nicht gut sein.", "It must not be good.", "The tool should not be bad."): self.assertEqual(P.parse(s)[1], "modality_out_of_scope", s)
    def test_tampered_incomplete_flag_cannot_yield_a_label(self):
        d = self.doc("The tool was great but the weather is cloudy")
        for tamper in ({"incomplete": False}, {"incomplete": None}): 
            e = {**d, **tamper}; self.assertTrue(C.validate(e), tamper); self.assertIsNone(P.sentiment_view(e))
        e = dict(d); del e["incomplete"]; self.assertIn("unparsed_requires_incomplete_true", C.validate(e)); self.assertIsNone(P.sentiment_view(e))
        e = dict(self.doc("The service was great.")); e["incomplete"] = True; self.assertIn("incomplete_requires_unparsed", C.validate(e))   # negation OVER modality (German): not modelled; must abstain, never be read as a predicate negation
if __name__ == "__main__": unittest.main()
