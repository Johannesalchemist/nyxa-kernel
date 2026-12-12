"""UNT-01F Governance-Anbindung (VORBEREITET, nicht verifiziert integriert). Baut ausschliesslich Vorschlags-Huellen fuer den BESTEHENDEN Gamma-/Order-Pfad
(continuity.toCandidateProposal ueber die JSON-Bruecke, Aktion nyxa_memory_store_candidate). Es gibt hier keine eigene Entscheidung, keine eigene Autoritaet, keine Promotion.
Einreichung erfolgt nur ueber mcp__Nyxa__nyxa_propose_action; erst das serverseitig neu berechnete Order Passport (nyxa.order.passport) belegt die Integration. Bis dahin: integration_status = PREPARED_NOT_SUBMITTED."""
import json
from . import bridge
from .contracts import sha
def experience_envelope(record, actor, task_id, run_id):
    """Erfahrungsdatensatz (continuity-Record) → Gamma-Vorschlag ueber den vorhandenen Kandidatenpfad. Quarantaene wird von der continuity-Logik verweigert."""
    if record.get("quarantined") or record.get("status") == "quarantined": raise ValueError("quarantined_record_not_proposable")   # captureEvent setzt nur das Flag; der Builder prueft status → hier zusaetzlich fail closed
    return {"schema": "unt-governance-envelope-v1", "integration_status": "PREPARED_NOT_SUBMITTED", "proposal": bridge.call("proposal", {"record": record, "ctx": {"actor": actor, "taskId": task_id, "runId": run_id}})}
def version_evidence_envelope(version, passport_sha256, actor, task_id, run_id):
    """Registry-Eintrag + Evidence-Passport-Hash als Kandidat (Aktion nyxa_memory_store_candidate, I1). Enthaelt Hashes und Urteil, KEINE Gewichte, KEINE Promotionsabsicht."""
    claim = f"unt-model-version {version['slot']} {version['version_id']} state={version['initial_state']} model_sha256={version['model_sha256'][:16]} passport_sha256={passport_sha256[:16]} production=NO-GO"
    prop = {"actor": actor, "action": "nyxa_memory_store_candidate", "target": "memory:/candidate", "scope": "memory:/",
            "claims": [{"tag": "FACT", "statement": claim[:300], "source": f"unt-registry:{version['version_id']}", "asOf": None}], "uncertainty": 0.3,
            "requestedCapabilityClass": "I1", "estimatedIrreversibility": "I1", "provenance": {"taskId": task_id, "runId": run_id, "requestingIdentity": actor}}
    return {"schema": "unt-governance-envelope-v1", "integration_status": "PREPARED_NOT_SUBMITTED", "proposal": prop, "envelope_sha256": sha(prop)}
def assert_no_promotion(env):
    """Vertragspruefung: Huelle darf keine Promotions-/Produktionsaktion tragen."""
    p = env["proposal"]; txt = json.dumps(p).lower()
    if "promot" in p["action"].lower() or p["requestedCapabilityClass"] not in ("I0", "I1") or any(w in p["action"].lower() for w in ("deploy", "activate", "production")): raise ValueError("promotion_or_production_action_in_envelope")
    return True
