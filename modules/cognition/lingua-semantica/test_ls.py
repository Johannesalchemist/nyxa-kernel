import re, unittest, copy, os
import ls_contract as C, ls_parser as P
HERE = os.path.dirname(os.path.abspath(__file__))
class T(unittest.TestCase):
    def doc(self, s): d, r = P.parse(s); self.assertIsNone(r, s); return d
    def test_relations_equal_relational_core(self):
        src = open(os.path.join(HERE, "../strategy-library/psl.mjs")).read()
        core = re.search(r"export const RELATIONS = Object.freeze\((\[[^\]]+\])\)", src).group(1)
        self.assertEqual(list(C.RELATIONS), eval(core))
    def test_valid_parse_roundtrip(self):
        for s in ["The service was not great.", "Der Film war nicht schlecht.", "It was never not great."]: self.assertEqual(C.validate(self.doc(s)), [])
    def test_negation_is_operator_not_flipped_sentiment(self):
        d = self.doc("The service was not great."); p = d["props"][0]
        self.assertEqual((p["polarity_lexical"], p["negation"], p["negation_scope"]), ("pos", 1, "predicate"))   # lexical polarity untouched
        d["sentiment"] = "neg"; self.assertIn("sentiment_is_a_view_not_a_field", C.validate(d))
    def test_negation_without_scope_invalid(self):
        d = self.doc("The service was not great."); del d["props"][0]["negation_scope"]; self.assertIn("props[0].negation_scope_required", C.validate(d))
    def test_neutral_word_not_flipped_by_negation(self):
        self.assertEqual(P.sentiment_view(self.doc("The tool was not red.")), "neu")
    def test_double_negation_and_litotes(self):
        self.assertEqual(P.sentiment_view(self.doc("It was never not great.")), "pos"); self.assertEqual(P.sentiment_view(self.doc("Der Film war nicht schlecht.")), "neu")
        self.assertEqual(P.sentiment_view(self.doc("The coffee was unimpressive.")), "neg")
    def test_abstains_on_unknown_language_and_unknown_predicate(self):
        self.assertEqual(P.parse("El servicio fue excelente.")[1], "language_unknown"); self.assertEqual(P.parse("The service was fine today.")[1], "no_known_predicate")
    def test_relation_type_and_evidence_enforced(self):
        d = self.doc("The service was great."); d["relations"] = [{"type": "friend_of", "evidence": ["x"]}, {"type": "requires"}]
        v = C.validate(d); self.assertIn("relations[0].type", v); self.assertIn("relations[1].evidence_missing", v)
    def test_uncertainty_and_provenance_required(self):
        d = self.doc("The service was great."); d["props"][0]["uncertainty"] = 1.5; del d["props"][0]["provenance"]["source"]; v = C.validate(d)
        self.assertIn("props[0].uncertainty", v); self.assertIn("props[0].provenance_source", v)
if __name__ == "__main__": unittest.main()
