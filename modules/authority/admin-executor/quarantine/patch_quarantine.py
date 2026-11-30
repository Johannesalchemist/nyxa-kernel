#!/usr/bin/env python3
"""Admin runner: quarantine rejected stage submissions instead of leaving them in the inbox (the path unit then retriggers in a loop
until start-limit-hit, which needs a root reset). v2 after Codex review REVIEW-Q1:
  * claim first: <name>.json/<name>.sh are renamed (never followed) into a fresh root-owned 0700 claim dir BEFORE validation; the
    claimed pair is validated, so a submitter cannot swap files between validation and quarantine. The reason records the sha256 of
    the exact bytes that were validated.
  * fixed-length names: claim dir <time_ns>-<uuid32> (52 bytes), files submission.json / submission.sh / reason.json; the original
    name lives only inside reason.json (truncated) -> no NAME_MAX failures.
  * bounded: files larger than the stage limits are never retained (deleted after claim, metadata-only reason); retention 30 days;
    at most 200 entries (oldest evicted first, each eviction reported). Per entry <= 4 inodes and ~261 kB -> hard ceiling ~52 MB / 800 inodes.
  * partial failures: if the .json trigger cannot be claimed for any reason other than having vanished, it is unlinked so the path
    unit cannot loop; a failed reason write leaves the claimed files in the claim dir (inbox stays clean) and is reported.
Successful stages behave as before (inbox entries removed). Without a configured quarantine dir the runner keeps the old in-place
behaviour unchanged. Input-hash pinned (live runner 0988aebe...), anchors count-checked. usage: patch_quarantine.py <in> <out>"""
import hashlib, sys
from pathlib import Path
PIN = "0988aebeeec7cd8df2fc86ae43a4a09441d965070955095b17807108b74a2d0b"

OLD_HEAD = ("def stage(inbox: Path, store: Path, publish_inbox: Path, replay_ledger: Path = None):\n"
            "    \"\"\"Triggered on <name>.json (written AFTER <name>.sh). A .sh without its .json is left alone (submission in progress).\"\"\"\n"
            "    out = []\n"
            "    for meta in sorted(inbox.glob(\"*.json\")):\n"
            "        sh = inbox / (meta.stem + \".sh\")\n"
            "        try:\n")
NEW_HEAD = '''Q_MAX_ENTRIES, Q_RETENTION_S, Q_LIMITS = 200, 30 * 86400, {"submission.json": 4096, "submission.sh": 256_000}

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
'''
OLD_BODY_A = ("            display = json.loads(_read_submitted(meta, 4096))[\"display\"]; assert isinstance(display, str) and 1 <= len(display) <= 400, \"display_invalid\"\n"
              "            data = _read_submitted(sh, 256_000); assert len(data) <= 256_000, \"bundle_too_large\"\n")
NEW_BODY_A = ("            mb = _read_submitted(meta, 4096); validated[\"json\"] = hashlib.sha256(mb).hexdigest()\n"
              "            display = json.loads(mb)[\"display\"]; assert isinstance(display, str) and 1 <= len(display) <= 400, \"display_invalid\"\n"
              "            data = _read_submitted(sh, 256_000); validated[\"sh\"] = hashlib.sha256(data).hexdigest(); assert len(data) <= 256_000, \"bundle_too_large\"\n")
OLD_TAIL = ("            out.append({\"bundle\": s, \"request_id\": rid})\n"
            "        except Exception as e:\n"
            "            out.append({\"submission\": meta.name, \"error\": str(e)[:120]})\n"
            "        else:\n"
            "            meta.unlink(missing_ok=True); sh.unlink(missing_ok=True)\n"
            "    return out\n")
NEW_TAIL = '''            return {"bundle": s, "request_id": rid}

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
'''
OLD_MAIN = "Path(c[\"root_replay_ledger\"]) if \"root_replay_ledger\" in c else None)))\n"
NEW_MAIN = "Path(c[\"root_replay_ledger\"]) if \"root_replay_ledger\" in c else None, Path(c[\"quarantine\"]) if \"quarantine\" in c else None)))\n"
EDITS = [(OLD_HEAD, NEW_HEAD), (OLD_BODY_A, NEW_BODY_A), (OLD_TAIL, NEW_TAIL), (OLD_MAIN, NEW_MAIN)]

if __name__ == "__main__":
    src, dst = sys.argv[1:3]; b = Path(src).read_bytes()
    if hashlib.sha256(b).hexdigest() != PIN: raise SystemExit("QUARANTINE_PATCH_REFUSED: input hash")
    t = b.decode()
    for old, new in EDITS:
        if t.count(old) != 1: raise SystemExit(f"QUARANTINE_PATCH_REFUSED: anchor {old[:40]!r}")
        t = t.replace(old, new)
    compile(t, "admin_runner.py", "exec")
    Path(dst).write_bytes(t.encode()); print("admin_runner.py", hashlib.sha256(t.encode()).hexdigest())
