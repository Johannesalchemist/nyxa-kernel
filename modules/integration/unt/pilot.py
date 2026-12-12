#!/usr/bin/env python3
"""UNT-01 CPU-Pilot (Nano.02-Referenzadapter): Auftrag → Datenpruefung → Baseline → Training → Kandidat → Evaluation → Evidence Passport → Registry.
Limits: 1 Worker, 1 Thread, 256 MiB zusaetzlich, 15 min, kein GPU, keine Kosten, keine produktiven Gewichte."""
import json, os, sys, tempfile
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
from unt.contracts import TrainingJob
from unt.controller import JobStore, run_job
from unt.registry import ModelRegistry
from unt.adapters import nano02_ref as A
from unt import limits
def _adapter(A_):
    class Ad: prepare = staticmethod(A_.prepare); gates = staticmethod(A_.gates); baseline = staticmethod(A_.baseline); train = staticmethod(A_.train); evaluate = staticmethod(A_.evaluate)
    return Ad
def main(out_dir, seed=21, slot="nano.02", limit_extra_mib=None):
    """slot: nano.02 (relational, Referenz) oder nano.03 (statistical, Realtext-Adapter). limit_extra_mib: harte Prozessgrenze (RLIMIT_AS/CPU) nur im aufrufenden Trainingsprozess."""
    if slot == "nano.03":
        from unt.adapters import nano03_rt as A3
        gates, digest = A3.gates(None); job = TrainingJob(slot="nano.03", method="statistical", backend="cpu_local", adapter="nano03_rt", seeds=(A3.SEED,), config={"model": "LR extraktives Satzranking (realtext03) PosOnly/Base/Sem", "n_train": A3.N_TRAIN, "n_val": A3.N_VAL, "l2": A3.L2}, dataset_ref=f"lrsum-eng-train{A3.N_TRAIN}-val{A3.N_VAL}-test-consumed", gates_digest=digest); ad = _adapter(A3)
    else:
        gates, digest = A.gates(None)
        job = TrainingJob(slot="nano.02", method="relational", backend="cpu_local", adapter="nano02_ref", seeds=(seed,), config={"model": "R relational v6 + Platt-Kalibrierung + Abstention", "gate_set": "v2", "min_cue": 8}, dataset_ref=f"nano02-synthetic-v6-train{seed}-cal31-hold41", gates_digest=digest); ad = _adapter(A)
    store = JobStore(os.path.join(out_dir, "state")); reg = ModelRegistry(os.path.join(out_dir, "registry"))
    if limit_extra_mib: print("hard_limits:", limits.apply_hard_limits(limit_extra_mib, job.limits["max_seconds"]), file=sys.stderr)
    p = run_job(job, ad, store, reg); return job, store, reg, p
if __name__ == "__main__":
    import argparse; ap = argparse.ArgumentParser(); ap.add_argument("out", nargs="?", default=None); ap.add_argument("--slot", default="nano.02"); ap.add_argument("--hard-limits", action="store_true", help="RLIMIT_AS (+256 MiB) und RLIMIT_CPU im Prozess setzen"); a = ap.parse_args()
    out = a.out or tempfile.mkdtemp(prefix="unt-pilot-"); os.makedirs(out, exist_ok=True)
    job, store, reg, p = main(out, slot=a.slot, limit_extra_mib=256 if a.hard_limits else None)
    print(json.dumps({"job_id": job.job_id(), "state": store.state(job.job_id()), "chain_ok": store.verify(job.job_id()), "registry_chain_ok": reg.verify_chain(), "verdict": p["verdict"]["verdict"], "failed": p["verdict"]["failed"],
                      "missing_gate_classes": p["verdict"]["missing_gate_classes"], "resources": p["resources"], "version_id": p["version_id"], "qualification": p["qualification"]}, indent=1, ensure_ascii=False))
    json.dump(p, open(os.path.join(out, "evidence_passport.json"), "w"), indent=1, ensure_ascii=False, sort_keys=True)
