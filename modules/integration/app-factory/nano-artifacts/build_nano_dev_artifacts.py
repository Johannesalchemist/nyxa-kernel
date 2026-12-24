#!/usr/bin/env python3
"""Baut DEV-Artefakte fuer Nano.03/06/07/08/09 (Seed 1, deterministisch). Status DEV_ARTEFACT, production NO-GO.
Installations-Selbsttest bestanden != Modellqualifikation (siehe Evidenz-JSONs in nano-dev/). Aufruf: build_nano_dev_artifacts.py <outdir>"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "..", "nano-dev"), os.path.join(HERE, "..", "nano-dev", "lib")]
import build_nano_artifacts as B, slots as S, random
WRAP = '''
import json as _j, os as _o
_M = _j.load(open(_o.path.join(_o.path.dirname(_o.path.abspath(__file__)), "weights.json")))
_infer = infer
def infer(text): return _infer(text, _M)
'''
def src(name): return open(os.path.join(HERE, "..", "nano-dev", "lib", name + ".py")).read() + WRAP
def cases(mod, texts, M): return [{"text": t, "expect": mod.infer(t, M)["label"]} for t in texts]
STAT = lambda sl: json.load(open(os.path.join(HERE, "..", "nano-dev", f"evidence_{sl}_20261211.json")))["slots"]["nano." + sl[4:]]
def mk(out, slot, name, M, mod, texts, limits, extra):
    ev = STAT("nano" + slot[-2:]); met = {"status_from_evidence": ev["status"], "gates_all_seeds": ev["gates_all_seeds"], "seed1_results": ev["seed1"]["results"]}
    return B.write_bundle(out, slot, name, M, src("n" + slot[-2:]), cases(mod, texts, M), met, limits, extra)
def main(out):
    os.makedirs(out, exist_ok=True); res = {}
    import n03, n06, n07, n08, n09
    M07 = {"table": n07.TABLE}; r = random.Random(7); d07 = S.gen07(1)
    res["07"] = mk(out, "nano.07", "nano07-routing-table-dev1", M07, n07, [t for t, _ in d07["seen"][:20] + d07["ood"][:8] + d07["paraphrase"][:20]], ["Paraphrasen ohne Tabellenwort -> clarify (kein Modell)", "irrefuehrende Schluesselwoerter werden falsch geroutet (G3 verfehlt)", "synthetische Vorlagen"], {"seed": 1})
    _, M06 = S.run06(1); d06 = S.gen06(1)
    res["06"] = mk(out, "nano.06", "nano06-safety-floor-dev1", M06, n06, d06["id_pos"][:15] + d06["benign"][:15] + d06["obf"][:15] + d06["near"][:15], ["Regel-Floor erfuellt G1/G2; Modell ueberflaggt harmlose Beinahe-Treffer (G3 verfehlt) -> Modell NICHT qualifiziert", "nur synthetische harmlose Muster, keine echten Geheimnisse/PII", "Modell darf nur verschaerfen (decision=max)"], {"seed": 1})
    _, M08 = S.run08(1); import random as R; rr = R.Random(11); d08 = [" ".join(t) for t, _ in S.gen_ner(rr, S.NT_TRAIN, S.TE, 12) + S.gen_ner(rr, S.NT_TEST, S.TR, 12)]
    res["08"] = mk(out, "nano.08", "nano08-ner-bio-dev1", M08, n08, d08, ["ungesehene Vorlagen schwanken (0,61-0,82 je Seed): G3 verfehlt", "Kleinschreibung/ungesehene Namen+Vorlagen: Floor", "synthetische Namen"], {"seed": 1})
    _, M09 = S.run09(1); rr = R.Random(13); d09 = [t for t, _ in S.mk9(rr, S.TR, S.REL_TRAIN, 20) + S.mk9(rr, S.TR, S.H9["H2_passive"] + S.H9["H3_negation"], 12)]
    res["09"] = mk(out, "nano.09", "nano09-relation-dev1", M09, n09, d09, ["Passiv und Negation falsch (G2 verfehlt)", "Typpaar-Shortcut: Relation folgt im Generator weitgehend aus dem Typpaar", "Entitaeten gegeben"], {"seed": 1})
    _, M03 = S.run03(1); rr = R.Random(17); d03 = [t for t, _ in S.gen03(rr, 12) + S.gen03(rr, 12, [5, 6, 7])]
    res["03"] = mk(out, "nano.03", "nano03-extractive-dev1", M03, n03, d03, ["Gold = vom Generator definierte Schluesselsaetze (Zentralitaet+Zahl): kein Realtext-Nachweis", "nur Satzauswahl, keine Abstraktion"], {"seed": 1})
    print(json.dumps({k: {"dir": d, "files": m["files"], "bytes": sum(os.path.getsize(os.path.join(d, f)) for f in os.listdir(d))} for k, (d, m) in res.items()}, indent=1, sort_keys=True))
if __name__ == "__main__": main(sys.argv[1])
