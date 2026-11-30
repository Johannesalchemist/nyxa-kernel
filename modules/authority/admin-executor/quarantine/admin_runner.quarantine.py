#!/usr/bin/env python3
"""Root-side glue for the Admin Bundle Executor (triggered by systemd path units, no own timer).
  stage : jo submits <inbox>/<name>.sh + <name>.json {display}; root copies it content-addressed into the root-owned
          store (0600), writes a publish request for the EXISTING publisher worker (operation nyxa-admin-bundle-v1).
  apply : for every issued Human Gate grant with action nyxa_admin_bundle_apply, verify against the CURRENT binding and the
          stored bundle, then execute once (admin_executor.execute). Everything else in the grant store is ignored.
"""
import argparse, hashlib, json, os, socket, stat, uuid
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))  # python3 -I drops the script dir; the install dir is root-owned
from cryptography.hazmat.primitives import serialization
import admin_executor as X

def _read_submitted(path: Path, limit: int):
    """Submitted files are untrusted: no symlinks, regular file, single link, not root-owned (no laundering of root files)."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_uid == 0 or st.st_size > limit: raise ValueError("submission_untrusted_file")
        with os.fdopen(os.dup(fd), "rb") as f: return f.read(limit + 1)
    finally: os.close(fd)

Q_MAX_ENTRIES, Q_RETENTION_S, Q_LIMITS = 200, 30 * 86400, {"submission.json": 4096, "submission.sh": 256_000}

def _q_check(quarantine: Path):
    qst = quarantine.lstat()
    if not stat.S_ISDIR(qst.st_mode) or qst.st_uid != 0 or qst.st_mode & 0o077: raise ValueError("quarantine_unsafe")

def _q_rmtree(d: Path):
    """Entries are flat dirs of plain names created by us; never follow links."""
    for p in d.iterdir(): p.unlink()
    d.rmdir()

def _q_prune(quarantine: Path, now_ns: int, keep_free: int = 1):
    """Retention + count cap. Names start with time_ns, so lexical order is age order. Returns evicted names."""
    entries = sorted(p for p in quarantine.iterdir() if p.is_dir() and not p.is_symlink())
    evicted = []
    for p in entries:
        try: born = int(p.name.split("-", 1)[0])
        except ValueError: born = 0
        too_many = len(entries) - len(evicted) > Q_MAX_ENTRIES - keep_free
        if now_ns - born > Q_RETENTION_S * 10**9 or too_many:
            try: _q_rmtree(p); evicted.append(p.name)
            except OSError: pass
    return evicted

def _q_claim(meta: Path, sh: Path, quarantine: Path):
    """Rename the pair into a fresh claim dir before anything reads it. Returns (claim_dir, entry_notes) or (None, notes)."""
    import time
    tag = f"{time.time_ns()}-{uuid.uuid4().hex}"; cdir = quarantine / tag
    os.mkdir(cdir, 0o700); notes = {}
    try: os.rename(meta, cdir / "submission.json")
    except FileNotFoundError:
        cdir.rmdir(); return None, {"vanished": True}
    except OSError as e:   # cannot claim the trigger: drop it so the path unit cannot loop
        notes["claim_error"] = type(e).__name__
        try: meta.unlink(); notes["trigger_dropped"] = True
        except OSError as e2: notes["trigger_drop_error"] = type(e2).__name__
        cdir.rmdir(); return None, notes
    try: os.rename(sh, cdir / "submission.sh")
    except FileNotFoundError: notes["sh_missing"] = True
    except OSError as e: notes["sh_claim_error"] = type(e).__name__
    return cdir, notes

def _q_record(cdir: Path, original: str, reason: str, validated: dict, notes: dict):
    discarded = []
    for n, lim in Q_LIMITS.items():   # never retain oversize or non-regular content
        p = cdir / n
        try: st = p.lstat()
        except FileNotFoundError: continue
        if not stat.S_ISREG(st.st_mode) or st.st_size > lim:
            p.unlink(); discarded.append({"file": n, "size": st.st_size, "regular": stat.S_ISREG(st.st_mode)})
    for p in cdir.iterdir():
        if p.name not in Q_LIMITS: p.unlink()
    fd = os.open(cdir / "reason.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({"submission": original[:300], "reason": reason[:200], "validated_sha256": validated, "discarded": discarded, **notes}, f)

def _stage_one(meta: Path, sh: Path, store: Path, publish_inbox: Path, replay_ledger: Path, validated: dict):
    # the live validation body follows byte-identical (only the hash capture is added); the no-op blocks keep its indentation
    if True:
        if True:
            mb = _read_submitted(meta, 4096); validated["json"] = hashlib.sha256(mb).hexdigest()
            display = json.loads(mb)["display"]; assert isinstance(display, str) and 1 <= len(display) <= 400, "display_invalid"
            data = _read_submitted(sh, 256_000); validated["sh"] = hashlib.sha256(data).hexdigest(); assert len(data) <= 256_000, "bundle_too_large"
            s = hashlib.sha256(data).hexdigest(); dst = store / f"{s}.sh"
            # Root-owned replay ledger, independent from unprivileged submitter.
            # A reserved hash never retries automatically after an interrupted stage.
            if replay_ledger is None: raise ValueError("root_replay_ledger_missing")
            lst = replay_ledger.lstat()
            if not stat.S_ISDIR(lst.st_mode) or lst.st_uid != 0 or lst.st_mode & 0o077:
                raise ValueError("root_replay_ledger_unsafe")
            lfd = os.open(replay_ledger, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                marker = f"stage-{s}.reserved"
                rfd = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=lfd)
                with os.fdopen(rfd, "w") as rf:
                    rf.write(s + "\n"); rf.flush(); os.fsync(rf.fileno())
                os.fsync(lfd)
            finally:
                os.close(lfd)
            if not dst.exists():
                fd = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640)
                with os.fdopen(fd, "wb") as f: os.fchmod(f.fileno(), 0o640); f.write(data); f.flush(); os.fsync(f.fileno())
            rid = str(uuid.uuid4()); ist = os.stat(publish_inbox)
            req = {"request_id": rid, "operation": X.OPERATION, "artifact_sha256": s, "artifact_path": str(dst), "display": display}
            fd = os.open(publish_inbox / f"{rid}.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640)
            with os.fdopen(fd, "w") as f:
                os.fchmod(f.fileno(), 0o640)
                if os.geteuid() == 0: os.fchown(f.fileno(), ist.st_uid, ist.st_gid)  # same owner/group as lifecycle hand-offs
                json.dump(req, f)
            return {"bundle": s, "request_id": rid}

def stage(inbox: Path, store: Path, publish_inbox: Path, replay_ledger: Path = None, quarantine: Path = None):
    """Triggered on <name>.json (written AFTER <name>.sh). A .sh without its .json is left alone (submission in progress)."""
    out = []
    if quarantine is not None:
        try: _q_check(quarantine)
        except Exception as e: out.append({"quarantine_error": str(e)[:120]}); quarantine = None   # fall back to old behaviour
    for meta in sorted(inbox.glob("*.json")):
        sh = inbox / (meta.stem + ".sh"); validated = {}
        if quarantine is None:   # unchanged legacy path: validate in place, rejected entries stay
            try: r = _stage_one(meta, sh, store, publish_inbox, replay_ledger, validated)
            except Exception as e: out.append({"submission": meta.name, "error": str(e)[:120]})
            else: meta.unlink(missing_ok=True); sh.unlink(missing_ok=True); out.append(r)
            continue
        import time
        evicted = _q_prune(quarantine, time.time_ns())
        try: cdir, notes = _q_claim(meta, sh, quarantine)
        except Exception as e:
            entry = {"submission": meta.name[:120], "quarantine_error": str(e)[:120]}
            try: meta.unlink(); entry["trigger_dropped"] = True
            except OSError: pass
            out.append(entry); continue
        if cdir is None: out.append({"submission": meta.name[:120], **notes}); continue
        entry = {"submission": meta.name[:120]}
        if evicted: entry["evicted"] = evicted
        try: r = _stage_one(cdir / "submission.json", cdir / "submission.sh", store, publish_inbox, replay_ledger, validated)
        except Exception as e:
            entry["error"] = str(e)[:120]
            try: _q_record(cdir, meta.name, str(e), validated, notes); entry["quarantined"] = cdir.name
            except Exception as qe: entry["quarantine_error"] = str(qe)[:120]; entry["claimed"] = cdir.name
        else:
            entry.update(r)
            try: _q_rmtree(cdir)
            except OSError as ce: entry["cleanup_error"] = type(ce).__name__
        out.append(entry)
    return out

def apply(grants_issued: Path, binding_file: Path, ledger: Path, receipts: Path, public_pem: Path, subjects: Path):
    pub = serialization.load_pem_public_key(public_pem.read_bytes())
    try:
        binding = json.loads(binding_file.read_text())
    except FileNotFoundError:
        return [{"status": "WAITING", "reason": "binding_not_initialized"}]
    done = []
    for g in sorted(grants_issued.glob("*.json")):
        try: env = json.loads(g.read_text())
        except Exception: continue
        if (env.get("claims") or {}).get("action") != X.ACTION: continue
        gid = str(env['claims'].get('grant_id'))
        if not X.UUID.fullmatch(gid) or (ledger / f"grant-{gid}").exists() or (ledger / f"denied-{gid}").exists(): continue
        try: subject = json.loads((subjects / f"{gid}.json").read_text())
        except Exception: subject = None  # -> DENIED subject_mismatch, with receipt
        r = X.execute(env, binding, Path(binding["artifact_path"]), pub, ledger, receipts, socket.gethostname(), subject=subject)
        if r["status"] == "DENIED":  # one receipt per denied grant, not one per trigger
            os.close(os.open(ledger / f"denied-{gid}", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600))
        done.append(r)
    return done

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("mode", choices=["stage", "apply"]); a.add_argument("--config", required=True); n = a.parse_args()
    c = json.loads(Path(n.config).read_text())
    if n.mode == "stage": print(json.dumps(stage(Path(c["inbox"]), Path(c["store"]), Path(c["publish_inbox"]), Path(c["root_replay_ledger"]) if "root_replay_ledger" in c else None, Path(c["quarantine"]) if "quarantine" in c else None)))
    else: print(json.dumps(apply(Path(c["grants_issued"]), Path(c["binding_file"]), Path(c["ledger"]), Path(c["receipts"]), Path(c["public_pem"]), Path(c["subjects"])), default=str))
