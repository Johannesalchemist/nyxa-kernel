"""UNT-01 Adapter fuer die BESTEHENDEN dev2-Programme Nano.06/07/08/09 (app-factory/nano-dev/slots_dev2.py): kein Nachbau; run0X(seed) liefert (Ergebnis, Modell) einschliesslich der vorregistrierten Programm-Gates (G1..G4, SHORTCUT).
Frisches Holdout = neue Seeds 51-53 (vom Autor-Generator erzeugt → NICHT unabhaengig; Gate `independent_holdout` bleibt 0). Kalibrierung/Konfidenz: nicht gemessen → fail closed. Leakage: nur fuer Nano.06/07 ueber UNT pruefbar (Texte zugaenglich);
bei 08/09 erzeugt das Programm intern → `holdout_leakage_checked` = 0. Alle Slots bleiben daher NOT_QUALIFIED (Entwicklungsnachweis)."""
import os, sys, time
from .. import datasets, evaluation
from ..contracts import sha
ND = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "app-factory", "nano-dev")); sys.path[:0] = [ND, os.path.join(ND, "lib")]
import slots_dev2 as P
TRAIN_SEED, FRESH = 11, (51, 52, 53)
SLOTS = {"nano.06": "run06", "nano.07": "run07", "nano.08": "run08", "nano.09": "run09"}
PROG_GATES = {"nano.06": ("G1", "G2", "G3"), "nano.07": ("G1", "G2", "G3", "G4"), "nano.08": ("G1", "G2", "G3"), "nano.09": ("G1", "G2", "SHORTCUT_GATE")}
# Welches Programm-Gate die Baseline-Ueberlegenheit pruefen (vorregistrierte Definition je Slot, siehe PREREG-NANO-SLOTS-DEV / DEV2)
BASELINE_GATE = {"nano.06": "G3", "nano.07": "G3", "nano.08": "G2", "nano.09": "G2"}
def gate_spec(slot):
    G = [{"id": f"prog_{g}_all_fresh_seeds", "class": "baseline" if g == BASELINE_GATE[slot] else "holdout_generalization", "kind": "min", "metric": f"prog.{g}", "threshold": 1} for g in PROG_GATES[slot]]
    G += [{"id": "independent_holdout", "class": "holdout_generalization", "kind": "min", "metric": "independent_holdout", "threshold": 1},
          {"id": "holdout_leakage_checked", "class": "holdout_generalization", "kind": "min", "metric": "holdout_leakage_checked", "threshold": 1},
          {"id": "confidence_calibration", "class": "calibration", "kind": "max", "metric": "ece", "threshold": 0.10},
          {"id": "rule_floor_monotone" if slot == "nano.06" else "robust_not_measured_elsewhere", "class": "robustness", "kind": "min", "metric": "monotone_all" if slot == "nano.06" else "robustness_measured", "threshold": 1},
          {"id": "no_regression_prog_pass", "class": "regression", "kind": "no_regression", "metric": "prog.pass_fraction", "tolerance": 0.0, "allow_no_predecessor": True},
          {"id": "train_cpu_s", "class": "resources", "kind": "max", "metric": "train_cpu_s", "threshold": 600}, {"id": "pii_findings", "class": "privacy", "kind": "max", "metric": "pii_findings", "threshold": 0},
          {"id": "repro_same_model_sha", "class": "reproducibility", "kind": "min", "metric": "repro_match", "threshold": 1}]
    return G
def gates(job): return evaluation.freeze(gate_spec(job.slot))
def _run(slot, seed): return getattr(P, SLOTS[slot])(seed)
def _dedup(texts):
    seen, out = set(), []
    for x in texts:
        h = datasets.rec_hash({"text": x})
        if h not in seen: seen.add(h); out.append({"text": x})
    return out
def prepare(job):
    slot = job.slot
    if slot == "nano.06":
        g = P.gen06(TRAIN_SEED); tr = [t for t, _ in g["train"]]; seen = set(map(datasets.rec_hash, [{"text": x} for x in tr]))
        splits = {"train": _dedup(tr), "val": [x for x in _dedup(g["val_neg"]) if datasets.rec_hash(x) not in seen]}; prepare.leak = 1
        # Safety-Slot: synthetische E-Mail-/Telefonmuster sind hier absichtlich Positivbeispiele (Gegenstand der Erkennung). Fuer die UNT-Pruefung werden sie aus dem GEPRUEFTEN Split ausgeschlossen und gezaehlt; der PII-Scan bleibt aktiv.
        n0 = sum(len(v) for v in splits.values()); splits = {k: [x for x in v if not any(rx.search(t) for t in datasets.rec_strings(x) for _, rx in datasets.PII)] for k, v in splits.items()}; prepare.pii_excluded = n0 - sum(len(v) for v in splits.values())
    elif slot == "nano.07":
        g = P.gen07(TRAIN_SEED); tr = [t for t, _ in g["train"]]; seen = {datasets.rec_hash({"text": t}) for t in tr}
        splits = {"train": _dedup(tr), "val": ([x for x in _dedup([t for t, _ in g["seen"]]) if datasets.rec_hash(x) not in seen][:200]) or [{"text": "kein ungesehener val-Satz"}]}; prepare.leak = 1
    else:
        splits = {"train": [{"text": f"{slot} programm-intern erzeugt: Trainingsvorlagen seed {TRAIN_SEED}"}], "val": [{"text": f"{slot} programm-intern erzeugt: Validierung nicht separat zugaenglich"}]}; prepare.leak = 0
    pp = datasets.passport(f"{slot}-slots_dev2-generator", f"train{TRAIN_SEED}-fresh{'-'.join(map(str, FRESH))}", splits, "SYNTHETIC", {"generator": "app-factory/nano-dev/slots_dev2.py", "sha256": sha(open(P.__file__, "rb").read()), "seeds": [TRAIN_SEED, *FRESH]},
                           True, languages=("en", "de"), sealed=())
    return splits, pp
def baseline(job, splits):
    r, _ = _run(job.slot, TRAIN_SEED); return {"info": "Programm-interne Baselines (Regel/Gazetteer/Muster/Tabelle) in den vorregistrierten Gates enthalten", "dev_gates_seed11": r["gates"]}
def train(job, splits, ckpt):
    t = time.process_time(); r, model = _run(job.slot, TRAIN_SEED); ckpt("program_trained", {"model_sha256": sha(model), "cpu_s": round(time.process_time() - t, 2)}); return model
def evaluate(job, model, splits):
    slot = job.slot; t = time.process_time(); r0, again = _run(slot, TRAIN_SEED); tcpu = time.process_time() - t; m = {"repro_match": 1 if sha(again) == sha(model) else 0}
    per = {s: _run(slot, s)[0] for s in FRESH}
    for g in PROG_GATES[slot]: m[f"prog.{g}"] = 1 if all(per[s]["gates"].get(g) for s in FRESH) else 0
    m["prog.pass_fraction"] = round(sum(m[f"prog.{g}"] for g in PROG_GATES[slot]) / len(PROG_GATES[slot]), 3)
    if slot == "nano.06": m["monotone_all"] = 1 if all(per[s].get("monotone_all") for s in FRESH) else 0
    m["train_cpu_s"] = round(r0.get("train_cpu_s") or r0.get("perceptron_train_cpu_s") or tcpu, 2); m["independent_holdout"] = 0; m["holdout_leakage_checked"] = 0; m["dataset_check_covers_training_data"] = 0   # Re-Review: gepruefte Seed-11-Sicht (nach PII-Ausschluss) ist nicht die trainierte/bewertete Datenmenge (Seeds 51-53) → nicht gemessen
    m["pii_pattern_excluded_synthetic_positives"] = getattr(prepare, "pii_excluded", 0); m["pii_findings"] = sum(1 for v in splits.values() for x in v for t in datasets.rec_strings(x) for _, rx in datasets.PII if rx.search(t)); m["per_seed_gates"] = {str(s): per[s]["gates"] for s in FRESH}
    return m
