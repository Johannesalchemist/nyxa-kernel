"""UNT-01A/Contracts: typisierte Auftrags-, Slot- und Ergebnisvertraege. stdlib only. Wiederverwendet: nano-slots-registry.json (read-only)."""
import hashlib, json, os
from dataclasses import dataclass, field, asdict
H = os.path.dirname(os.path.abspath(__file__))
REGISTRY = os.path.abspath(os.path.join(H, "..", "..", "app-factory", "nano-slots-registry.json"))
def canon(o): return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
def sha(o): return hashlib.sha256((o if isinstance(o, bytes) else canon(o).encode())).hexdigest()
# ---- Slotvertraege (aus der bestehenden Registry abgeleitet, nicht parallel gepflegt) ----
METHODS = {"deterministic": ["rule_baseline"], "rules_first_model_optional": ["rule_baseline", "statistical", "small_nn"], "rules_floor_model_may_only_tighten": ["rule_baseline", "statistical"],
           "deterministic_model_ok": ["rule_baseline", "statistical"], "model": ["rule_baseline", "statistical", "small_nn", "relational", "hybrid"], "model_with_extractive_fallback": ["rule_baseline", "statistical", "relational"],
           "open": ["rule_baseline", "statistical", "relational"], "not_a_nano_model": [], "larger_than_nano": []}
def slot_contracts(path=REGISTRY):
    R = json.load(open(path)); out = {}
    for s in R["slots"]:
        m = METHODS.get(s["kind"], [])
        out[s["id"]] = {"id": s["id"], "role": s["role"], "kind": s["kind"], "trainable": bool(m), "methods": m, "baseline": s.get("baseline"), "registry_state": s["state"],
                        "not_trainable_reason": None if m else {"not_a_nano_model": "governter Abruf, kein Nano-Modell", "larger_than_nano": "ausserhalb Nano-Scope (eigener Entscheid)"}.get(s["kind"], "unbekannt")}
    return out
BACKENDS = {"cpu_local": {"cost": False}, "gpu_local": {"cost": False, "needs": "gpu"}, "runpod": {"cost": True}, "mobile": {"cost": False, "needs": "device_policy"}}
PILOT_LIMITS = {"workers": 1, "threads": 1, "extra_mem_mib": 256, "max_seconds": 900, "gpu": False, "cost_usd": 0.0}
@dataclass
class TrainingJob:
    slot: str; method: str; backend: str = "cpu_local"; adapter: str = ""; seeds: tuple = (21,)
    config: dict = field(default_factory=dict); dataset_ref: str = ""; gates_digest: str = ""
    limits: dict = field(default_factory=lambda: dict(PILOT_LIMITS)); limit_exception_ref: str = ""
    cost_approval_ref: str = ""; mandate_ref: str = ""; production: bool = False; requested_by: str = "claude"
    def job_id(self): d = asdict(self); return sha(d)[:16]
    def digest(self): return sha(asdict(self))
class ContractError(Exception): pass
def validate_job(job, contracts=None):
    c = (contracts or slot_contracts()).get(job.slot)
    if c is None: raise ContractError(f"unknown_slot:{job.slot}")
    if not c["trainable"]: raise ContractError(f"slot_not_trainable:{job.slot}:{c['not_trainable_reason']}")
    if job.method not in c["methods"]: raise ContractError(f"method_not_allowed:{job.method} for {job.slot}; allowed {c['methods']}")
    if job.backend not in BACKENDS: raise ContractError(f"unknown_backend:{job.backend}")
    if job.production: raise ContractError("production_flag_forbidden (NO-GO)")
    if BACKENDS[job.backend]["cost"] and not job.cost_approval_ref: raise ContractError("cost_approval_required")
    if job.backend == "runpod" and not job.limits.get("cost_usd"): raise ContractError("budget_required_for_runpod")
    for k, cap in PILOT_LIMITS.items():
        v = job.limits.get(k)
        if v is None: raise ContractError(f"limit_missing:{k}")
        if k == "gpu":
            if v and not job.limit_exception_ref: raise ContractError("gpu_requires_limit_exception")
        elif k == "cost_usd":
            if v and not job.cost_approval_ref: raise ContractError("cost_requires_approval")
        elif v > cap and not job.limit_exception_ref: raise ContractError(f"limit_above_pilot_cap:{k}={v}>{cap} (limit_exception_ref required)")
    if not job.gates_digest: raise ContractError("gates_must_be_frozen_before_job")
    if not job.dataset_ref: raise ContractError("dataset_ref_required")
    return c
