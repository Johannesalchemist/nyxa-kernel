"""UNT-01H Model Registry + Learning Ratchet: unveraenderliche Versionen (content-addressed), hash-verkettetes Ledger, Shadow/Promotion/Rollback.
Produktion bleibt NO-GO: PROMOTED wird verweigert (production_not_enabled). Capability does not imply authority."""
import fcntl, json, os, time, contextlib
from .contracts import sha, canon
STATES = ("DEV_ARTEFACT", "NOT_QUALIFIED", "QUALIFIED_CANDIDATE", "SHADOW", "RETIRED")
class RegistryError(Exception): pass
class ModelRegistry:
    def __init__(self, root): self.root = root; os.makedirs(os.path.join(root, "versions"), exist_ok=True); self.ledger = os.path.join(root, "ledger.jsonl"); open(self.ledger, "a").close()
    @contextlib.contextmanager
    def _lock(self):
        with open(os.path.join(self.root, ".lock"), "a") as lf:
            fcntl.flock(lf, fcntl.LOCK_EX)
            try: yield
            finally: fcntl.flock(lf, fcntl.LOCK_UN)
    def _entries(self): return [json.loads(l) for l in open(self.ledger) if l.strip()]
    def _append(self, e):
        with self._lock(): return self._append_locked(e)
    def _append_locked(self, e):
        es = self._entries(); e = {"seq": len(es) + 1, "prev": es[-1]["entry_sha256"] if es else "0" * 64, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **e}
        e["entry_sha256"] = sha({k: v for k, v in e.items() if k != "entry_sha256"}); open(self.ledger, "a").write(canon(e) + "\n"); return e
    def _chain_ok(self):
        prev = "0" * 64
        for i, e in enumerate(self._entries(), 1):
            if e["seq"] != i or e["prev"] != prev or sha({k: v for k, v in e.items() if k != "entry_sha256"}) != e["entry_sha256"]: return False
            prev = e["entry_sha256"]
        return True
    def verify_chain(self):
        return self._chain_ok() and not self.legacy_unbound() and self._records_match()
    def _bound_hash(self, vid):
        """Gebundener Hash einer Version: eigener Ledger-Eintrag, sonst ein legacy_seal. None = ungebunden."""
        h = None
        for e in self._entries():
            if e.get("version_id") == vid and e.get("event") == "register" and "version_record_sha256" in e: return e["version_record_sha256"]
            if e.get("version_id") == vid and e.get("event") == "legacy_seal": h = e["version_record_sha256"]
        return h
    def legacy_unbound(self):
        """Register-Eintraege ohne Bindung der Versionsdatei (vor dem H1-Fix angelegt) und ohne legacy_seal → fail closed."""
        return [e["version_id"] for e in self._entries() if e.get("event") == "register" and self._bound_hash(e["version_id"]) is None]
    def _records_match(self):
        for e in self._entries():
            if e.get("event") == "register":
                try:
                    if sha(json.load(open(os.path.join(self.root, "versions", e["version_id"] + ".json")))) != self._bound_hash(e["version_id"]): return False
                except (OSError, ValueError): return False
        return True
    def seal_legacy(self, authority_ref):
        """Explizite Migration: bindet den AKTUELLEN Inhalt jeder ungebundenen Versionsdatei ans Ledger. Vertraut dem Ist-Zustand (Manipulation VOR dem Siegel wird nicht erkannt) und braucht deshalb eine authority_ref; jedes Siegel ist ein Ledger-Eintrag."""
        if not authority_ref: raise RegistryError("authority_ref_required")
        with self._lock():
            ids = self.legacy_unbound()
            for vid in ids:
                self._append_locked({"event": "legacy_seal", "version_id": vid, "version_record_sha256": sha(json.load(open(os.path.join(self.root, "versions", vid + ".json")))), "authority_ref": authority_ref})
        return ids
    def register(self, slot, model_sha, config_sha, data_sha, verdict, passport, metrics, parent=None, artifact=None):
        with self._lock(): return self._register(slot, model_sha, config_sha, data_sha, verdict, passport, metrics, parent, artifact)
    def _register(self, slot, model_sha, config_sha, data_sha, verdict, passport, metrics, parent, artifact):
        state = {"QUALIFIED_CANDIDATE": "QUALIFIED_CANDIDATE", "NOT_QUALIFIED": "NOT_QUALIFIED"}.get(verdict, "DEV_ARTEFACT")
        vid = sha({"slot": slot, "model": model_sha, "config": config_sha, "data": data_sha})[:20]; path = os.path.join(self.root, "versions", vid + ".json")
        if os.path.exists(path): raise RegistryError(f"version_exists_immutable:{vid}")
        rec = {"schema": "unt-model-version-v1", "version_id": vid, "slot": slot, "model_sha256": model_sha, "config_sha256": config_sha, "data_sha256": data_sha, "parent": parent,
               "initial_state": state, "evidence_passport_sha256": sha(passport), "metrics": metrics, "production": "NO-GO"}
        if artifact is not None:
            if sha(artifact) != model_sha: raise RegistryError("artifact_sha_mismatch")
            ap = os.path.join(self.root, "artifacts"); os.makedirs(ap, exist_ok=True); fp = os.path.join(ap, model_sha + ".json")
            if not os.path.exists(fp): open(fp, "w").write(canon(artifact)); os.chmod(fp, 0o444)
        open(path, "w").write(canon(rec)); os.chmod(path, 0o444)
        self._append_locked({"event": "register", "version_id": vid, "slot": slot, "state": state, "evidence_passport_sha256": rec["evidence_passport_sha256"], "version_record_sha256": sha(rec), "model_sha256": model_sha}); return rec
    def load_artifact(self, vid):
        """Liefert das Modellartefakt nur, wenn Hash gegen Versionseintrag UND Datei stimmt (Manipulation → RegistryError)."""
        if not self._chain_ok(): raise RegistryError("ledger_chain_invalid")             # Re-Review H1: Artefakt nur bei intakter Ledger-Kette
        v = json.load(open(os.path.join(self.root, "versions", vid + ".json")))
        led = [e for e in self._entries() if e.get("event") == "register" and e.get("version_id") == vid]
        if not led: raise RegistryError("version_not_in_ledger")
        bh = self._bound_hash(vid)
        if bh is None: raise RegistryError("legacy_version_unbound (seal_legacy mit authority_ref erforderlich)")
        if sha(v) != bh: raise RegistryError("version_record_tampered")
        fp = os.path.join(self.root, "artifacts", v["model_sha256"] + ".json")
        if not os.path.exists(fp): raise RegistryError("artifact_missing")
        a = json.load(open(fp))
        if sha(a) != v["model_sha256"]: raise RegistryError("artifact_tampered")
        return a
    def state(self, vid):
        st = None
        for e in self._entries():
            if e.get("version_id") == vid and "state" in e: st = e["state"]
        return st
    def versions(self, slot): return [json.load(open(os.path.join(self.root, "versions", f))) for f in sorted(os.listdir(os.path.join(self.root, "versions"))) if json.load(open(os.path.join(self.root, "versions", f)))["slot"] == slot]
    def shadow(self, vid, authority_ref, tolerance=0.0):
        """Shadow nur fuer QUALIFIED_CANDIDATE mit Berechtigungsreferenz und ohne Regression gegen den aktuellen Shadow/Vorgaenger."""
        if self.state(vid) != "QUALIFIED_CANDIDATE": raise RegistryError(f"not_qualified_candidate:{self.state(vid)}")
        if not authority_ref: raise RegistryError("authority_ref_required")
        v = json.load(open(os.path.join(self.root, "versions", vid + ".json"))); cur = self.active(v["slot"])
        if cur:
            cm = json.load(open(os.path.join(self.root, "versions", cur + ".json")))["metrics"]
            worse = [k for k, x in cm.items() if isinstance(x, (int, float)) and k in v["metrics"] and v["metrics"][k] < x - tolerance]
            if worse: raise RegistryError(f"regression_vs_active:{worse}")
        return self._append({"event": "shadow", "version_id": vid, "slot": v["slot"], "state": "SHADOW", "authority_ref": authority_ref})
    def promote(self, vid, authority_ref=None, human_grant_id=None): raise RegistryError("production_not_enabled (NO-GO; kein Promotionspfad ohne Owner-Freigabe)")
    def active(self, slot):
        cur = None
        for e in self._entries():
            if e.get("slot") == slot:
                if e["event"] == "shadow": cur = e["version_id"]
                elif e["event"] == "rollback": cur = e["to_version"]
        return cur
    def rollback(self, slot, authority_ref):
        if not authority_ref: raise RegistryError("authority_ref_required")
        shadows = [e["version_id"] for e in self._entries() if e.get("slot") == slot and e["event"] == "shadow"]; cur = self.active(slot)
        if cur is None or len(shadows) < 2 or cur not in shadows: raise RegistryError("no_predecessor")
        idx = max(i for i, v in enumerate(shadows) if v == cur); prev = shadows[idx - 1] if idx > 0 else None
        if prev is None: raise RegistryError("no_predecessor")
        return self._append({"event": "rollback", "slot": slot, "from_version": cur, "to_version": prev, "authority_ref": authority_ref})
