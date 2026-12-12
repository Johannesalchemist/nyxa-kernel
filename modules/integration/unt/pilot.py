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
def main(out_dir, seed=21):
    gates, digest = A.gates(None)
    job = TrainingJob(slot="nano.02", method="relational", backend="cpu_local", adapter="nano02_ref", seeds=(seed,), config={"model": "R relational v6", "min_cue": 8}, dataset_ref=f"nano02-synthetic-v6-seed{seed}", gates_digest=digest)
    store = JobStore(os.path.join(out_dir, "state")); reg = ModelRegistry(os.path.join(out_dir, "registry"))
    class Ad: prepare = staticmethod(A.prepare); gates = staticmethod(A.gates); baseline = staticmethod(A.baseline); train = staticmethod(A.train); evaluate = staticmethod(A.evaluate)
    p = run_job(job, Ad, store, reg); return job, store, reg, p
if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="unt-pilot-")
    job, store, reg, p = main(out)
    print(json.dumps({"job_id": job.job_id(), "state": store.state(job.job_id()), "chain_ok": store.verify(job.job_id()), "registry_chain_ok": reg.verify_chain(), "verdict": p["verdict"]["verdict"], "failed": p["verdict"]["failed"],
                      "missing_gate_classes": p["verdict"]["missing_gate_classes"], "resources": p["resources"], "version_id": p["version_id"], "qualification": p["qualification"]}, indent=1, ensure_ascii=False))
    json.dump(p, open(os.path.join(out, "evidence_passport.json"), "w"), indent=1, ensure_ascii=False, sort_keys=True)
