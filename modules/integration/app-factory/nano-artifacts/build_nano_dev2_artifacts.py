#!/usr/bin/env python3
"""DEV2-Artefakte: nano.02 relational (v5, Qualifikation zurueckgezogen), nano.06/07/08/09 dev2. Seeds 11. DEV_ARTEFACT, production NO-GO. Aufruf: <outdir>"""
import json, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, "..", "nano-dev"); sys.path[:0] = [HERE, D, os.path.join(D, "lib"), os.path.join(HERE, "..", "nano02")]
import build_nano_artifacts as B, slots as S, slots_dev2 as S2, n02r, n06b, n07b, n08, n09
import nano02_v5 as v5, nano02_v5_gen as g5
WRAP = '''
import json as _j, os as _o
_M = _j.load(open(_o.path.join(_o.path.dirname(_o.path.abspath(__file__)), "weights.json")))
_infer = infer
def infer(text): return _infer(text, _M)
'''
def src(n): return open(os.path.join(D, "lib", n + ".py")).read() + WRAP
def ev(name, slot_key): return json.load(open(os.path.join(D, name)))["slots"][slot_key]
def mk(out, slot, name, M, mod, texts, limits, evf, key, extra):
    e = ev(evf, key); met = {"status_from_evidence": e["status"], "gates_all_seeds": e["gates_all_seeds"]}
    return B.write_bundle(out, slot, name, M, src(mod.__name__), [{"text": t, "expect": mod.infer(t, M)["label"]} for t in texts], met, limits, extra)
def main(out):
    os.makedirs(out, exist_ok=True); res = {}
    d = g5.generate(11); r = v5.R().fit(d["train"]); M = {"lex": {f"{k[0]}|{k[1]}": v for k, v in sorted(r.lex.items(), key=str)}, "ops": dict(sorted(r.ops.items())), "kb": dict(sorted(v5.KBN.items())), "ant": dict(g5.KB_ANTONYM)}
    texts = [x["text"] for fam in ("F0_control_new_nouns", "F1_concession_reordered", "F2_stacked_negation_interjection", "F3a_context_unseen_nouns", "F3b_context_unseen_adjectives_antonym") for x in d[fam][:10]]
    assert all(n02r.infer(t, M)["label"] == r.predict(t) for t in texts)
    e = json.load(open(os.path.join(HERE, "..", "nano02", "evidence_v5_local_20261211.json")))
    res["02"] = B.write_bundle(out, "nano.02", "nano02-relational-v5-dev2", M, src("n02r"), [{"text": t, "expect": r.predict(t)} for t in texts],
        {"status": "NOT_QUALIFIED (Gates formal erfuellt, Qualifikation wegen Klassenprior-Shortcut in F3a zurueckgezogen)", "evidence": "nano02/evidence_v5_local_20261211.json + evidence_v5_posthoc_class_prior_audit_20261211.json"},
        ["F3b/F3c (Antonym-Kontext) 0,0", "F3a loesbar per Klassenprior (Shortcut)", "KB (Nomenklasse, Antonyme) autorenseitig", "ungesehene Konjunktionen/Lexik: Floor"], {"seed": 11, "source": "nano02/nano02_v5.py"})
    d7 = S2.gen07(11); res["07"] = mk(out, "nano.07", "nano07-routing-v2-dev2", {"table": n07b.TABLE}, n07b, [t for k in ("seen", "ood", "new_frames_kw", "negation", "idiom") for t, _ in d7[k][:10]], ["Negationsfenster ≤2 Tokens zu eng; Idiome unbehandelt (G3 verfehlt)"], "evidence_dev2_nano07_20261211.json", "nano.07", {"seed": 11})
    _, M6 = S2.run06(11); d6 = S2.gen06(11); res["06"] = mk(out, "nano.06", "nano06-safety-v2-dev2", M6, n06b, d6["id_pos"][:12] + d6["benign"][:12] + d6["obf"][:12] + d6["near"][:12], ["Floor ok; Modell ueberflaggt Beinahe-Treffer 0,14-0,21 (G3 verfehlt)"], "evidence_dev2_nano06_20261211.json", "nano.06", {"seed": 11})
    _, M8 = S2.run08(11); rr = random.Random(5); hold = [t for v in S2.T_HOLD.values() for t in v]; d8 = [" ".join(t) for t, _ in S.gen_ner(rr, hold, S.TR, 12) + S.gen_ner(rr, [t for v in S2.T_TRAIN.values() for t in v], S.TE, 12)]
    res["08"] = mk(out, "nano.08", "nano08-ner-bio-v2-dev2", M8, n08, d8, ["synthetische Namen/Vorlagen", "Kleinschreibung: Floor (0,18-0,32)"], "evidence_dev2_nano08_20261211.json", "nano.08", {"seed": 11})
    _, M9 = S2.run09(11); rr = random.Random(6); d9 = [t for t, _ in S2.mk9(rr, S.TR, S2.spec(S2.REL2), 20) + S2.mk9(rr, S.TR, S2.H2["H2_passive_transfer"] + S2.H2["H3_negation_transfer"], 12)]
    res["09"] = mk(out, "nano.09", "nano09-relation-v2-dev2", M9, n09, d9, ["Passiv-Transfer 0,0, Negations-Transfer 0,0-0,32 (G2 verfehlt)"], "evidence_dev2_nano09_20261211.json", "nano.09", {"seed": 11})
    print(json.dumps({k: {"files": m["files"], "bytes": sum(os.path.getsize(os.path.join(dd, f)) for f in os.listdir(dd))} for k, (dd, m) in res.items()}, indent=1, sort_keys=True))
if __name__ == "__main__": main(sys.argv[1])
