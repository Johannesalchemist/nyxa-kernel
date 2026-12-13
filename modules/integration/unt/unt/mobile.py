"""UNT-01J Mobile-Vertraege (VORBEREITET; keine APK, kein produktives Update, keine Netzaktion). Reine Datenvertraege + Validatoren (stdlib), die Gate-Logik des Trainers wiederverwenden:
lokale Inferenz, Modellaktualisierung (nur signiert/gehasht, nie ohne Rollback-Ziel), Erfahrungserfassung (lokal, Einwilligung, Redaktion), Rollback, ressourcenabhaengiges Training.
Signaturpruefung ist HIER nur als Vertragsfeld modelliert (Verfahren/Schluessel kommen aus dem Android-Adapter, nicht erfunden). Alles fail closed."""
import math, re
from .contracts import canon, sha, slot_contracts, ContractError
INFER_REQUIRED = ("slot", "model_sha256", "runtime", "max_latency_ms", "max_ram_mib", "abstain_supported", "fallback")
def inference_contract(slot, model_sha256, runtime, max_latency_ms, max_ram_mib, abstain_supported, fallback, min_state="QUALIFIED_CANDIDATE"):
    c = slot_contracts().get(slot)
    if not c: raise ContractError("unknown_slot")
    if not re.fullmatch(r"[0-9a-f]{64}", model_sha256 or ""): raise ContractError("model_sha256_invalid")
    if runtime not in ("onnxruntime", "tflite", "rules_only"): raise ContractError("runtime_not_bound")   # Laufzeit-Bindung steht laut Inventar noch aus
    if c["learning_class"] == "external": raise ContractError("external_slot_no_local_inference")
    if not fallback: raise ContractError("fallback_required")            # deterministischer Fallback Pflicht (Regel-Floor)
    return {"schema": "unt-mobile-inference-v1", "slot": slot, "model_sha256": model_sha256, "runtime": runtime, "max_latency_ms": max_latency_ms, "max_ram_mib": max_ram_mib, "abstain_supported": bool(abstain_supported), "fallback": fallback, "min_registry_state": min_state, "production": "NO-GO"}
def update_manifest(slot, new_sha, parent_sha, registry_state, evidence_passport_sha, signature_ref, rollback_to_sha, authority_ref):
    """Modellupdate-Manifest. Nur Registry-Zustand QUALIFIED_CANDIDATE/SHADOW; Autoritaet (Owner-Freigabe) und Rollback-Ziel Pflicht; Signatur nur Referenz."""
    if slot not in slot_contracts(): raise ContractError("unknown_slot")
    for k, v in (("new_sha", new_sha), ("parent_sha", parent_sha), ("rollback_to_sha", rollback_to_sha)):
        if not isinstance(v, str) or not re.fullmatch(r"[0-9a-f]{64}", v): raise ContractError(f"{k}_invalid")
    if registry_state not in ("QUALIFIED_CANDIDATE", "SHADOW"): raise ContractError(f"state_not_updatable:{registry_state}")
    if not isinstance(evidence_passport_sha, str) or not re.fullmatch(r"[0-9a-f]{64}", evidence_passport_sha): raise ContractError("evidence_passport_sha_invalid")      # Codex R2
    for k, v in (("authority_ref", authority_ref), ("signature_ref", signature_ref), ("rollback_to_sha", rollback_to_sha), ("parent_sha", parent_sha)):
        if not v: raise ContractError(f"{k}_required")
    if rollback_to_sha != parent_sha: raise ContractError("rollback_target_must_be_parent")
    if new_sha == parent_sha: raise ContractError("no_change")
    m = {"schema": "unt-mobile-update-v1", "slot": slot, "new_sha": new_sha, "parent_sha": parent_sha, "registry_state": registry_state, "evidence_passport_sha": evidence_passport_sha, "signature_ref": signature_ref, "rollback_to_sha": rollback_to_sha, "authority_ref": authority_ref, "apk_update": False, "production": "NO-GO"}
    m["manifest_sha256"] = sha(m); return m
def experience_event(slot, consent, text, kind="observation", device_local_only=True):
    """Erfahrungserfassung am Geraet: Einwilligung Pflicht; Text wird redigiert (PII-Muster); verlaesst das Geraet nicht ohne eigene Freigabe."""
    from . import datasets
    if consent is not True: raise ContractError("consent_required")
    red = text
    for name, rx in datasets.PII: red = rx.sub(f"[{name}]", red)
    return {"schema": "unt-mobile-experience-v1", "slot": slot, "kind": kind, "text": red[:1200], "redactions": red != text, "device_local_only": bool(device_local_only), "label_source": "unverified_user_claim", "uploaded": False}
def training_policy(state):
    """Ressourcenabhaengiges Training am Geraet: erlaubt nur bei Laden, WLAN/unmetered, kein Waerme-/Akkustress, genug RAM, Nutzer nicht aktiv, ausdrueckliche Opt-in-Einstellung."""
    need = {"opt_in": True, "charging": True, "unmetered_network": True, "idle": True}; why = [k for k, v in need.items() if state.get(k) is not v]
    def num(x):
        try: return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)
        except OverflowError: return False                       # sehr grosse Integer (Codex R2)       # NaN/inf/bool/fehlend = nicht erlaubt
    if not num(state.get("battery_pct")) or state["battery_pct"] < 50: why.append("battery_below_50_or_invalid")
    if state.get("thermal", "severe") not in ("none", "light"): why.append("thermal")
    if not num(state.get("free_ram_mib")) or state["free_ram_mib"] < 512: why.append("free_ram_below_512_or_invalid")
    return {"allowed": not why, "blocked_by": why, "max_seconds": 300 if not why else 0, "writes_production_weights": False}
def rollback_plan(active_sha, parent_sha, reason):
    if not parent_sha or active_sha == parent_sha: raise ContractError("no_rollback_target")
    return {"schema": "unt-mobile-rollback-v1", "from_sha": active_sha, "to_sha": parent_sha, "reason": reason, "keeps_base_weights": True, "production": "NO-GO"}
