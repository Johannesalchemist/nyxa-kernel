import json, glob, unittest, passport as P
def base(): return json.load(open("passport_massive_1_1.json"))
def d(p, a): return P.decide(p)[a][0]
class T(unittest.TestCase):
    def test_clear_allows_all(self): self.assertTrue(all(v[0] == "ALLOW" for v in P.decide(base()).values()))
    def test_no_redistribution_still_allows_local_training(self):
        p = base(); p["redistribution"] = "no"; self.assertEqual(d(p, "redistribute"), "HOLD"); self.assertEqual(d(p, "local_training"), "ALLOW"); self.assertEqual(d(p, "evaluation"), "ALLOW")
    def test_unknown_commercial_holds_only_commercial(self):
        p = base(); p["commercial_exploitation"] = "unresolved"; self.assertEqual(d(p, "commercial_exploitation"), "HOLD"); self.assertEqual(d(p, "commercial_training"), "ALLOW"); self.assertEqual(d(p, "local_training"), "ALLOW")
    def test_unknown_training_holds_training_and_publication(self):
        p = base(); p["training_use"] = "unresolved"; self.assertEqual(d(p, "local_training"), "HOLD"); self.assertEqual(d(p, "model_publication"), "HOLD"); self.assertEqual(d(p, "evaluation"), "ALLOW")
    def test_statutory_exception_covers_local_only(self):
        p = base(); p.update(legal_basis="statutory_exception", data_license="unknown", jurisdiction="DE", statutory_exception="UrhG 44b TDM (record only)", rights_reservation="none_found", evidence_quality="primary", legal_basis_scope=["local_training", "evaluation", "commercial_training"])
        for a in ("local_training", "evaluation", "commercial_training"): self.assertEqual(d(p, a), "ALLOW", a)
        for a in ("redistribute", "model_publication", "commercial_exploitation"): self.assertEqual(d(p, a), "HOLD", a)
    def test_statutory_scope_empty_holds(self):
        p = base(); p.update(legal_basis="statutory_exception", jurisdiction="DE", statutory_exception="x", rights_reservation="none_found", evidence_quality="primary", legal_basis_scope=[])
        self.assertTrue(all(v[0] == "HOLD" for v in P.decide(p).values()))
    def test_statutory_exception_needs_no_reservation(self):
        p = base(); p.update(legal_basis="statutory_exception", jurisdiction="DE", statutory_exception="x", rights_reservation="reserved", evidence_quality="primary"); self.assertEqual(d(p, "local_training"), "HOLD")
    def test_agent_accepted_terms_holds_all(self):
        p = base(); p["terms_accepted"] = "yes"; self.assertTrue(all(v[0] == "HOLD" for v in P.decide(p).values()))
    def test_no_evidence_holds_all(self):
        p = base(); p["evidence"] = []; self.assertTrue(all(v[0] == "HOLD" for v in P.decide(p).values()))
    def test_total(self):
        for bad in (None, 1, [], {}, {"schema": P.SCHEMA, "evidence": 5}): self.assertTrue(all(v[0] == "HOLD" for v in P.decide(bad).values()))
    def test_registry(self):
        for f in glob.glob("passport_*.json"):
            k = f[9:-5]; r = P.decide(json.load(open(f)))
            if k in ("massive_1_1",): self.assertTrue(all(v[0] == "ALLOW" for v in r.values()), k)
            elif k == "nyxa_synthetic_kp_v2": self.assertEqual({a: v[0] for a, v in r.items()}, {"acquire": "ALLOW", "local_training": "ALLOW", "evaluation": "ALLOW", "commercial_training": "HOLD", "redistribute": "HOLD", "model_publication": "ALLOW", "commercial_exploitation": "HOLD"})
            elif k == "wikipedia_text": self.assertEqual({a: v[0] for a, v in r.items()}, {"acquire": "ALLOW", "local_training": "ALLOW", "evaluation": "ALLOW", "commercial_training": "HOLD", "redistribute": "ALLOW", "model_publication": "HOLD", "commercial_exploitation": "HOLD"})
            else: self.assertTrue(all(v[0] == "HOLD" for v in r.values()), k)
unittest.main()
