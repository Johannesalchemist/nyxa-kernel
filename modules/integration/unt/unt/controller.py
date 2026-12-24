"""UNT-01A Training Controller: deterministische Jobzustaende (hash-verkettetes Eventlog), Lease/Heartbeat gegen konkurrierende Laeufe,
Checkpoints, Pause/Resume/Abort, Ressourcenlimits. Orchestriert Datenpruefung → Baseline → Training → Kandidat → Evaluation → Evidence Passport → Registry."""
import fcntl, contextlib, json, os, uuid, resource, signal, subprocess, threading, time
from .contracts import canon, sha, validate_job, ContractError
from . import datasets, evaluation
from .registry import ModelRegistry
TRANSITIONS = {"CREATED": {"LEASED", "ABORTED"}, "LEASED": {"DATA_CHECKED", "FAILED", "ABORTED", "PAUSED"}, "DATA_CHECKED": {"BASELINED", "FAILED", "ABORTED", "PAUSED"},
               "BASELINED": {"TRAINING", "FAILED", "ABORTED", "PAUSED"}, "TRAINING": {"CANDIDATE", "FAILED", "ABORTED", "PAUSED"}, "CANDIDATE": {"EVALUATED", "FAILED", "ABORTED"},
               "EVALUATED": {"REGISTERED", "FAILED"}, "PAUSED": {"LEASED", "ABORTED"}, "REGISTERED": set(), "FAILED": set(), "ABORTED": set()}
TERMINAL = {"REGISTERED", "FAILED", "ABORTED"}
class LeaseError(Exception): pass
class JobStore:
    def __init__(self, root): self.root = root; os.makedirs(os.path.join(root, "jobs"), exist_ok=True); os.makedirs(os.path.join(root, "leases"), exist_ok=True)
    def _p(self, jid, n): return os.path.join(self.root, "jobs", f"{jid}.{n}")
    def events(self, jid): p = self._p(jid, "events.jsonl"); return [json.loads(l) for l in open(p) if l.strip()] if os.path.exists(p) else []
    def state(self, jid): es = self.events(jid); return es[-1]["to"] if es else None
    def transition(self, jid, to, note=None):
        es = self.events(jid); cur = es[-1]["to"] if es else None
        if cur is None:
            if to != "CREATED": raise ContractError("job_not_created")
        elif to not in TRANSITIONS[cur]: raise ContractError(f"illegal_transition:{cur}->{to}")
        e = {"seq": len(es) + 1, "prev": es[-1]["event_sha256"] if es else "0" * 64, "from": cur, "to": to, "note": note or {}}
        e["event_sha256"] = sha(e); open(self._p(jid, "events.jsonl"), "a").write(canon(e) + "\n"); return e
    def verify(self, jid):
        prev = "0" * 64
        for i, e in enumerate(self.events(jid), 1):
            c = {k: v for k, v in e.items() if k != "event_sha256"}
            if e["seq"] != i or e["prev"] != prev or sha(c) != e["event_sha256"]: return False
            prev = e["event_sha256"]
        return True
    # Lease: ein Lauf je Slot; O_EXCL; Heartbeat; Ablauf nur per explizitem Takeover
    def acquire(self, slot, holder, ttl=120):
        p = os.path.join(self.root, "leases", slot + ".lease"); now = time.time()
        try:
            fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.write(fd, canon({"holder": holder, "pid": os.getpid(), "beat": now, "ttl": ttl}).encode()); os.close(fd); return True
        except FileExistsError:
            cur = json.load(open(p))
            if now - cur["beat"] <= cur["ttl"]: raise LeaseError(f"concurrent_run:{slot} held by {cur['holder']}")
            raise LeaseError(f"stale_lease:{slot} held by {cur['holder']} (takeover requires explicit release)")
    @contextlib.contextmanager
    def _llock(self, slot):
        with open(os.path.join(self.root, "leases", slot + ".lock"), "a") as lf:
            fcntl.flock(lf, fcntl.LOCK_EX)
            try: yield
            finally: fcntl.flock(lf, fcntl.LOCK_UN)
    def heartbeat(self, slot, holder):
        p = os.path.join(self.root, "leases", slot + ".lease")
        with self._llock(slot):
            try: cur = json.load(open(p))
            except (OSError, ValueError): raise LeaseError("lease_lost")
            if cur["holder"] != holder: raise LeaseError("not_holder")
            cur["beat"] = time.time(); tmp = p + ".tmp"; open(tmp, "w").write(canon(cur)); os.replace(tmp, p)
    def release(self, slot, holder):
        p = os.path.join(self.root, "leases", slot + ".lease")
        with self._llock(slot):                                      # gleicher Lock wie heartbeat/takeover (Codex R2-H2)
            if os.path.exists(p) and json.load(open(p))["holder"] == holder: os.remove(p)
    def checkpoint(self, jid, step, state):
        """Atomar (tmp + fsync + rename); Datei traegt ihren eigenen Hash. Ein abgebrochener Schreibvorgang hinterlaesst nie eine gueltig aussehende Datei."""
        body = canon(state); doc = canon({"step": step, "state_sha256": sha(body), "state": state}); final = self._p(jid, f"ckpt.{step}.json"); tmp = final + ".tmp"
        fd = os.open(tmp, os.O_CREAT | os.O_WRONLY | os.O_TRUNC); os.write(fd, doc.encode()); os.fsync(fd); os.close(fd); os.replace(tmp, final)
        self.transition_note(jid, {"checkpoint": step, "sha256": sha(body)}); return sha(body)
    def transition_note(self, jid, note): open(self._p(jid, "notes.jsonl"), "a").write(canon(note) + "\n")
    def load_checkpoint(self, jid, step):
        d = json.loads(open(self._p(jid, f"ckpt.{step}.json"), "rb").read())
        if sha(canon(d["state"])) != d["state_sha256"] or d["step"] != step: raise ContractError(f"checkpoint_corrupt:{step}")
        return d["state"], d["state_sha256"]
    def latest_valid_checkpoint(self, jid):
        """Wiederanlauf: neuester vollstaendig gueltiger Checkpoint; unvollstaendige/manipulierte werden uebersprungen (und gemeldet)."""
        import glob
        skipped = []; best = None
        for f in sorted(glob.glob(self._p(jid, "ckpt.*.json")), key=os.path.getmtime, reverse=True):
            step = os.path.basename(f)[len(jid) + 1:].split(".", 1)[1].rsplit(".json", 1)[0]
            try: st, h = self.load_checkpoint(jid, step); best = (step, st, h); break
            except Exception as e: skipped.append({"step": step, "why": type(e).__name__})
        return best, skipped
    def takeover(self, slot, new_holder, reason):
        """Uebernahme nur bei abgelaufenem Heartbeat (beat+ttl < jetzt); sonst LeaseError. Jede Uebernahme wird protokolliert."""
        p = os.path.join(self.root, "leases", slot + ".lease")
        with self._llock(slot):                                      # Lesen + Pruefen + Schreiben atomar: genau ein Takeover pro Ablauf (Codex P2-H2)
            cur = json.load(open(p)); now = time.time()
            if now - cur["beat"] <= cur["ttl"]: raise LeaseError(f"lease_still_live:{slot}")
            if new_holder == cur["holder"]: raise LeaseError("takeover_same_holder (Besitz haengt an eindeutiger Holder-Kennung)")
            open(os.path.join(self.root, "leases", "takeover.log"), "a").write(canon({"slot": slot, "from": cur["holder"], "to": new_holder, "reason": reason, "stale_for_s": round(now - cur["beat"] - cur["ttl"], 1), "at": now}) + "\n")
            tmp = p + ".tmp"; open(tmp, "w").write(canon({"holder": new_holder, "pid": os.getpid(), "beat": now, "ttl": cur["ttl"]})); os.replace(tmp, p); return True
def git_commit():
    try: return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=os.path.dirname(__file__)).stdout.strip()
    except Exception: return ""
def git_state():
    """Tatsaechlich ausgefuehrter Code: Commit + Tree + Dirty-Flag (nicht committete Aenderungen im Repo). Ein Passport mit code_dirty=True ist KEIN an einen Commit gebundener Nachweis."""
    d = os.path.dirname(__file__)
    def g(*a): return subprocess.run(["git", *a], capture_output=True, text=True, cwd=d).stdout.strip()
    try: return {"commit": g("rev-parse", "HEAD"), "tree": g("rev-parse", "HEAD^{tree}"), "code_dirty": bool(g("status", "--porcelain", "--untracked-files=no"))}
    except Exception: return {"commit": "", "tree": "", "code_dirty": True}
class Timeout(Exception): pass
def run_job(job, adapter, store, registry, holder="claude-unt", allow_restricted_data=False):
    """Fuehrt den Kreislauf aus. Rueckgabe: Passport. Fehler → Zustand FAILED mit Grund; Lease wird immer freigegeben."""
    holder = f"{holder}#{uuid.uuid4().hex[:12]}"                      # eindeutige Besitzkennung je Lauf (Re-Review H2): kein Takeover/Heartbeat/Release ueber wiederverwendeten Namen
    validate_job(job); jid = job.job_id(); L = job.limits
    store.transition(jid, "CREATED", {"job_digest": job.digest()}); store.acquire(job.slot, holder); store.transition(jid, "LEASED", {"holder": holder})
    t0 = time.time(); r0 = resource.getrusage(resource.RUSAGE_SELF); rss0 = r0.ru_maxrss / 1024; cpu0 = r0.ru_utime + r0.ru_stime
    def handler(sig, frm): raise Timeout("max_seconds")
    old = signal.signal(signal.SIGALRM, handler); signal.alarm(int(L["max_seconds"]))
    def guard():
        r = resource.getrusage(resource.RUSAGE_SELF); d = r.ru_maxrss / 1024 - rss0
        if d > L["extra_mem_mib"]: raise ContractError(f"memory_limit_exceeded:{d:.1f}>{L['extra_mem_mib']} MiB")
        store.heartbeat(job.slot, holder)
    stop = threading.Event(); lost = []
    def beat():                                                     # Heartbeat auch waehrend langer Phasen (ttl/3); Verlust → Abbruch an der naechsten Pruefstelle
        ttl = 120
        while not stop.wait(ttl / 3):
            try: store.heartbeat(job.slot, holder)
            except LeaseError as e: lost.append(str(e)); return
    th = threading.Thread(target=beat, daemon=True); th.start()
    _g = guard
    def guard():
        if lost: raise LeaseError(f"lease_lost:{lost[0]}")
        _g()
    try:
        splits, dpass = adapter.prepare(job); rep = datasets.check(dpass, splits, allow_restricted=allow_restricted_data); store.transition(jid, "DATA_CHECKED", {"dataset_passport_sha256": rep["passport_sha256"], "warnings": rep.get("warnings", [])}); guard()
        gates, digest = adapter.gates(job)
        if digest != job.gates_digest: raise ContractError("gates_digest_mismatch (Kriterien nach Jobanlage geaendert)")
        base = adapter.baseline(job, splits); store.transition(jid, "BASELINED", {"baseline_sha256": sha(base)}); guard()
        store.transition(jid, "TRAINING", {"method": job.method, "seeds": list(job.seeds)}); model = adapter.train(job, splits, lambda step, st: store.checkpoint(jid, step, st)); guard()
        model_sha = sha(model); store.transition(jid, "CANDIDATE", {"model_sha256": model_sha}); cand = adapter.evaluate(job, model, splits); guard()
        ver = evaluation.evaluate(gates, digest, cand, baseline=base); store.transition(jid, "EVALUATED", {"verdict": ver["verdict"], "failed": ver["failed"]})
        res = {"wall_s": round(time.time() - t0, 2), "cpu_s": round(resource.getrusage(resource.RUSAGE_SELF).ru_utime + resource.getrusage(resource.RUSAGE_SELF).ru_stime - cpu0, 2),
               "extra_peak_rss_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024 - rss0, 1), "limits": L, "threads": 1, "backend": job.backend}
        passport = {"schema": "unt-evidence-passport-v1", "epistemic_status": "ENTWICKLUNGSNACHWEIS (nicht von Codex reproduziert)", "job_id": jid, "job_digest": job.digest(), "slot": job.slot, "method": job.method,
                    "dataset_passport_sha256": rep["passport_sha256"], "gates_digest": digest, "baseline": base, "metrics": cand, "verdict": ver, "resources": res, "model_sha256": model_sha, "commit": git_state()["commit"], "code_tree": git_state()["tree"], "code_dirty": git_state()["code_dirty"],
                    "production": "NO-GO", "qualification": "NONE (Pipeline-Test)" if ver["verdict"] != "QUALIFIED_CANDIDATE" else "QUALIFIED_CANDIDATE (nur Kandidat; Promotion erfordert Owner-Freigabe)"}
        v = registry.register(job.slot, model_sha, sha(job.config), rep["passport_sha256"], ver["verdict"], passport, cand, artifact=model)
        store.transition(jid, "REGISTERED", {"version_id": v["version_id"], "passport_sha256": sha(passport)}); passport["version_id"] = v["version_id"]; return passport
    except BaseException as e:
        st = store.state(jid)
        if st not in TERMINAL: store.transition(jid, "FAILED", {"reason": f"{type(e).__name__}:{str(e)[:300]}"})
        raise
    finally:
        stop.set(); signal.alarm(0); signal.signal(signal.SIGALRM, old); store.release(job.slot, holder)
