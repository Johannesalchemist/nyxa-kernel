import json, glob, copy, unittest, passport as P
class T(unittest.TestCase):
    def base(self): return json.load(open("passport_massive_1_1.json"))
    def test_clear_allows(self): self.assertEqual(P.decide(self.base())[0], "ALLOW_LOCAL_TRAINING")
    def test_each_unresolved_right_holds(self):
        for k in ("annotation_rights", "underlying_text_rights", "training_use", "model_weight_rights"):
            p = self.base(); p[k] = "unresolved"; self.assertEqual(P.decide(p)[0], "HOLD", k)
    def test_unknown_licence_holds(self): p = self.base(); p["data_license"] = "unknown"; self.assertEqual(P.decide(p)[0], "HOLD")
    def test_agent_accepted_terms_holds(self): p = self.base(); p["terms_accepted"] = "yes"; self.assertEqual(P.decide(p)[0], "HOLD")
    def test_terms_required_holds(self): p = self.base(); p["terms_acceptance_required"] = "yes"; self.assertEqual(P.decide(p)[0], "HOLD")
    def test_no_evidence_holds(self): p = self.base(); p["evidence"] = []; self.assertEqual(P.decide(p)[0], "HOLD")
    def test_missing_field_holds(self): p = self.base(); del p["verifier"]; self.assertEqual(P.decide(p)[0], "HOLD")
    def test_total(self):
        for bad in (None, 1, [], {}, {"schema": P.SCHEMA, "evidence": 5}): self.assertEqual(P.decide(bad)[0], "HOLD")
    def test_registry(self):
        want = {"germeval2017": "ALLOW_LOCAL_TRAINING", "massive_1_1": "ALLOW_LOCAL_TRAINING"}
        for f in glob.glob("passport_*.json"):
            k = f[len("passport_"):-5]; self.assertEqual(P.decide(json.load(open(f)))[0], want.get(k, "HOLD"), k)
unittest.main()
