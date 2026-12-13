#!/usr/bin/env python3
"""UNT-01 CPU-Pilot (Nano.02-Referenzadapter): Auftrag → Datenpruefung → Baseline → Training → Kandidat → Evaluation → Evidence Passport → Registry.
Limits: 1 Worker, 1 Thread, 256 MiB zusaetzlich, 15 min, kein GPU, keine Kosten, keine produktiven Gewichte."""
import json, os, sys, tempfile, time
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
    if slot in ("nano.06", "nano.07", "nano.08", "nano.09"):
        from unt.adapters import slotprog as SP
        job = TrainingJob(slot=slot, method={"nano.06": "statistical", "nano.07": "rule_baseline", "nano.08": "statistical", "nano.09": "relational"}[slot], backend="cpu_local", adapter="slotprog", seeds=(SP.TRAIN_SEED,), config={"program": f"slots_dev2.{SP.SLOTS[slot]}", "fresh_seeds": list(SP.FRESH)}, dataset_ref=f"{slot}-slots_dev2-train{SP.TRAIN_SEED}-fresh{'-'.join(map(str, SP.FRESH))}", gates_digest="")
        gs, digest = SP.gates(job); job = TrainingJob(**{**job.__dict__, "gates_digest": digest}); ad = _adapter(type("A", (), {"prepare": staticmethod(SP.prepare), "gates": staticmethod(SP.gates), "baseline": staticmethod(SP.baseline), "train": staticmethod(SP.train), "evaluate": staticmethod(SP.evaluate)}))
    elif slot in ("nano.04", "nano.05"):
        import importlib; AM = importlib.import_module("unt.adapters." + {"nano.04": "nano04_kw", "nano.05": "nano05_lang"}[slot]); gs, digest = AM.gates(None)
        job = TrainingJob(slot=slot, method="rule_baseline" if slot == "nano.04" else "statistical", backend="cpu_local", adapter=AM.__name__.split(".")[-1], seeds=(3,), config={"program": AM.__name__, "synthetic": True}, dataset_ref=f"{slot}-synthetic-v0", gates_digest=digest); ad = _adapter(AM)
    elif slot == "nano.03":
        from unt.adapters import nano03_rt as A3
        gates, digest = A3.gates(None); job = TrainingJob(slot="nano.03", method="statistical", backend="cpu_local", adapter="nano03_rt", seeds=(A3.SEED,), config={"model": "LR extraktives Satzranking (realtext03) PosOnly/Base/Sem", "n_train": A3.N_TRAIN, "n_val": A3.N_VAL, "l2": A3.L2}, dataset_ref=f"lrsum-eng-train{A3.N_TRAIN}-val{A3.N_VAL}-test-consumed", gates_digest=digest); ad = _adapter(A3)
    else:
        gates, digest = A.gates(None)
        job = TrainingJob(slot="nano.02", method="relational", backend="cpu_local", adapter="nano02_ref", seeds=(seed,), config={"model": "R relational v6 + Platt-Kalibrierung + Abstention", "gate_set": "v2", "min_cue": 8}, dataset_ref=f"nano02-synthetic-v6-train{seed}-cal31-hold41", gates_digest=digest); ad = _adapter(A)
    store = JobStore(os.path.join(out_dir, "state")); reg = ModelRegistry(os.path.join(out_dir, "registry"))
    if limit_extra_mib: print("hard_limits:", limits.apply_hard_limits(limit_extra_mib, job.limits["max_seconds"]), file=sys.stderr)
    p = run_job(job, ad, store, reg); return job, store, reg, p
BASE_ENV = {"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1", "PYTHONHASHSEED": "0"}      # ein Rechenthread
def inner_stats(t0):
    """Selbstmessung im Trainingsprozess: Spitzen-RSS (VmHWM), Threads, CPU, Wall."""
    st = {}
    for l in open("/proc/self/status"):
        if l.startswith(("VmHWM:", "Threads:")): k, v = l.split(":"); st[k] = int(v.split()[0])
    import resource; ru = resource.getrusage(resource.RUSAGE_SELF)
    return {"peak_rss_mib": round(st.get("VmHWM", 0) / 1024, 1), "threads_at_end": st.get("Threads"), "cpu_s": round(ru.ru_utime + ru.ru_stime, 2), "wall_s": round(time.time() - t0, 2)}
def run_enforced(slot, out_dir, extra_mem_mib=256, max_seconds=900, runner=None):
    """Standardausfuehrung (Owner M1): Training im cgroup-v2-Runner. Fail closed: ohne Isolation KEIN Lauf (IsolationUnavailable). Limit = gemessene Basis (Import ohne Training) + extra_mem_mib; 1 Worker, 1 Thread, CPUQuota 100 %, keine GPU, keine Kosten."""
    from unt import cgroup_runner as CG; runner = runner or CG.run_isolated
    here = os.path.dirname(os.path.abspath(__file__)); py = sys.executable
    pr = runner([py, "pilot.py", "--probe", "--slot", slot], mem_total_mib=1024, runtime_max_s=120, tasks_max=16, setenv=BASE_ENV, workdir=here)
    if pr["classification"] != "ok": raise RuntimeError(f"probe_failed:{pr['classification']}")
    base = json.loads(pr["stdout"].strip().splitlines()[-1].split("UNT_INNER_STATS ", 1)[1]); base_mib = base["peak_rss_mib"]
    total = int(base_mib + extra_mem_mib + 0.999)
    r = runner([py, "pilot.py", out_dir, "--slot", slot, "--inner"], mem_total_mib=total, runtime_max_s=max_seconds, tasks_max=16, cpu_quota_pct=100, setenv=BASE_ENV, workdir=here)
    iso = {"runner": "systemd-run --user (cgroup v2)", "limits": {"mem_total_mib": total, "base_mib_measured": base_mib, "extra_mib": extra_mem_mib, "max_seconds": max_seconds, "cpu_quota_pct": 100, "tasks_max": 16, "workers": 1, "threads": 1, "gpu": False, "cost_usd": 0.0, "swap": 0},
           "classification": r["classification"], "systemd": r["systemd"], "rc": r["rc"], "probe": base}
    m = [l for l in r["stdout"].splitlines() if l.startswith("UNT_INNER_STATS ")]; iso["inner"] = json.loads(m[-1].split(" ", 1)[1]) if m else None
    pf = os.path.join(out_dir, "evidence_passport.json")
    if r["classification"] == "ok" and os.path.exists(pf):
        p = json.load(open(pf)); p["isolation"] = iso; json.dump(p, open(pf, "w"), indent=1, ensure_ascii=False, sort_keys=True)
    json.dump(iso, open(os.path.join(out_dir, "isolation_evidence.json"), "w"), indent=1, sort_keys=True)
    return iso, r
def probe_imports(slot):
    """Basismessung: alle Importe des Slots OHNE Training (Interpreter, numpy, ggf. pyarrow)."""
    import importlib
    mod = {"nano.02": "nano02_ref", "nano.03": "nano03_rt", "nano.04": "nano04_kw", "nano.05": "nano05_lang"}.get(slot, "slotprog"); importlib.import_module("unt.adapters." + mod)
    if slot == "nano.03":
        import pyarrow.parquet      # noqa: F401  (zaehlt zur Basis)
if __name__ == "__main__":
    import argparse; ap = argparse.ArgumentParser(); ap.add_argument("out", nargs="?", default=None); ap.add_argument("--slot", default="nano.02")
    ap.add_argument("--inner", action="store_true", help="Training im AKTUELLEN Prozess (wird vom Runner innerhalb des cgroup aufgerufen); ohne --inner startet das Programm IMMER isoliert")
    ap.add_argument("--probe", action="store_true", help="nur Importe + Selbstmessung (Basis fuer das Speicherlimit)")
    ap.add_argument("--hard-limits", action="store_true", help="zusaetzlich RLIMIT_AS (+256 MiB) und RLIMIT_CPU im Trainingsprozess (nur mit --inner)")
    a = ap.parse_args(); t0 = time.time()
    if a.probe:
        probe_imports(a.slot); print("UNT_INNER_STATS " + json.dumps(inner_stats(t0))); sys.exit(0)
    out = a.out or tempfile.mkdtemp(prefix="unt-pilot-"); os.makedirs(out, exist_ok=True)
    if not a.inner:                                                     # STANDARD: isoliert, fail closed
        from unt.cgroup_runner import IsolationUnavailable
        try: iso, r = run_enforced(a.slot, out)
        except IsolationUnavailable as e: print(json.dumps({"error": "isolation_unavailable", "why": str(e), "ran": False}), file=sys.stderr); sys.exit(3)
        print(json.dumps({"classification": iso["classification"], "limits": iso["limits"], "systemd": iso["systemd"], "inner": iso["inner"], "out": out}, indent=1)); sys.exit(0 if iso["classification"] == "ok" else 4)
    job, store, reg, p = main(out, slot=a.slot, limit_extra_mib=256 if a.hard_limits else None)
    print(json.dumps({"job_id": job.job_id(), "state": store.state(job.job_id()), "chain_ok": store.verify(job.job_id()), "registry_chain_ok": reg.verify_chain(), "verdict": p["verdict"]["verdict"], "failed": p["verdict"]["failed"],
                      "missing_gate_classes": p["verdict"]["missing_gate_classes"], "resources": p["resources"], "version_id": p["version_id"], "qualification": p["qualification"], "model_sha256": p.get("model_sha256")}, indent=1, ensure_ascii=False))
    json.dump(p, open(os.path.join(out, "evidence_passport.json"), "w"), indent=1, ensure_ascii=False, sort_keys=True)
    print("UNT_INNER_STATS " + json.dumps(inner_stats(t0)))
