#!/usr/bin/env python3
"""Admin runner: quarantine rejected stage submissions instead of leaving them in the inbox (the path unit then retriggers in a loop
until start-limit-hit, which needs a root reset). v3.2 after Codex reviews REVIEW-Q1..Q3 and the first production check (rename across the unit's
ReadWritePaths bind mounts fails with EXDEV: the quarantine dir must live inside the inbox mount, e.g. <inbox>/.quarantine) (Q3 LOW accepted: the global cap of 200 lets several trusted admin-group uids
evict each other's oldest entries):
  * claim first: <name>.json then <name>.sh are renamed (never followed) into a fresh root 0700 claim dir before anything reads
    them; the claimed pair is validated with the unchanged live checks and must belong to one submitter uid (pair_owner_mismatch).
  * retained = root-owned 0600 copies of the bytes the validation read (bounded: json 4096, sh 256000), never the submitter's
    originals: those are removed right after the copy, so open write descriptors cannot grow retained data. Directories and other
    non-regular entries are removed (fd-relative, no link following, bounded to 10000 entries / 32 levels per call) and
    recorded as metadata only.
  * bounded: pruning runs only before a rejection is retained; retention 30 days, at most 50 entries per submitter uid (a submitter
    only evicts its own evidence), at most 200 entries in total (oldest first); every eviction is reported.
  * partial failures: an unclaimable trigger is removed (file or directory) so the path unit cannot loop; an unclaimable .sh is
    removed so no stale sidecar meets a later submission; a failed record leaves the claim dir (inbox already clean) and is reported.
  * fixed-length names: <time_ns>-<uuid32>; the original name only inside reason.json (truncated).
Successful stages behave as before. Without a configured (or with an unsafe) quarantine dir the runner keeps the old in-place
behaviour. Input-hash pinned (live runner 0988aebe...), anchors count-checked. usage: patch_quarantine.py <in> <out>"""
import hashlib, sys
from pathlib import Path
PIN = "0988aebeeec7cd8df2fc86ae43a4a09441d965070955095b17807108b74a2d0b"

OLD_HEAD = ("def stage(inbox: Path, store: Path, publish_inbox: Path, replay_ledger: Path = None):\n"
            "    \"\"\"Triggered on <name>.json (written AFTER <name>.sh). A .sh without its .json is left alone (submission in progress).\"\"\"\n"
            "    out = []\n"
            "    for meta in sorted(inbox.glob(\"*.json\")):\n"
            "        sh = inbox / (meta.stem + \".sh\")\n"
            "        try:\n")
NEW_HEAD = """Q_MAX_ENTRIES, Q_MAX_PER_UID, Q_RETENTION_S = 200, 50, 30 * 86400
Q_LIMITS = {"submission.json": 4096, "submission.sh": 256_000}

def _q_check(quarantine: Path):
    qst = quarantine.lstat()
    if not stat.S_ISDIR(qst.st_mode) or qst.st_uid != 0 or qst.st_mode & 0o077: raise ValueError("quarantine_unsafe")

Q_RM_BUDGET, Q_RM_DEPTH = 10_000, 32

def _q_rm_at(dir_fd: int, name: str, budget: list, depth: int):
    \"\"\"fd-relative removal: never follows links (O_NOFOLLOW|O_DIRECTORY), bounded in entries and depth.\"\"\"
    if budget[0] <= 0 or depth > Q_RM_DEPTH: raise OSError("quarantine_rm_budget")
    budget[0] -= 1
    if not stat.S_ISDIR(os.lstat(name, dir_fd=dir_fd).st_mode): os.unlink(name, dir_fd=dir_fd); return
    fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=dir_fd)
    try:
        with os.scandir(fd) as it: names = [e.name for e in it]
        for n in names: _q_rm_at(fd, n, budget, depth + 1)
    finally: os.close(fd)
    os.rmdir(name, dir_fd=dir_fd)

def _q_remove(p: Path):
    \"\"\"Remove whatever a submitter placed at p without following links. Directories: at most Q_RM_BUDGET entries / Q_RM_DEPTH
    levels per call; a larger tree raises quarantine_rm_budget after partial removal, and later runs continue where it stopped.\"\"\"
    pfd = os.open(p.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try: _q_rm_at(pfd, p.name, [Q_RM_BUDGET], 0)
    finally: os.close(pfd)

def _q_drop_entry(d: Path):
    for c in d.iterdir(): _q_remove(c)
    d.rmdir()

def _q_prune(quarantine: Path, now_ns: int, uid: int, current: Path):
    \"\"\"Called only before retaining a new entry. Retention first, then a per-submitter cap (a submitter can only evict
    its own evidence), then the global cap. Names start with time_ns -> lexical order is age order.\"\"\"
    def born(p):
        try: return int(p.name.split("-", 1)[0])
        except ValueError: return 0
    def owner(p):
        try:
            with open(p / "reason.json") as f: return json.load(f).get("uid")
        except Exception: return None
    entries = sorted(p for p in quarantine.iterdir() if p != current and p.is_dir() and not p.is_symlink())
    evicted, keep = [], []
    for p in entries:
        if now_ns - born(p) > Q_RETENTION_S * 10**9:
            try: _q_drop_entry(p); evicted.append(p.name); continue
            except OSError: pass
        keep.append(p)
    mine = [p for p in keep if owner(p) == uid]
    while len(mine) >= Q_MAX_PER_UID:
        p = mine.pop(0); keep.remove(p)
        try: _q_drop_entry(p); evicted.append(p.name)
        except OSError: pass
    while len(keep) >= Q_MAX_ENTRIES:
        p = keep.pop(0)
        try: _q_drop_entry(p); evicted.append(p.name)
        except OSError: pass
    return evicted

def _q_claim(meta: Path, sh: Path, quarantine: Path):
    \"\"\"Rename the pair into a fresh root 0700 claim dir before anything reads it. Returns (claim_dir, notes) or (None, notes).\"\"\"
    import time
    cdir = quarantine / f"{time.time_ns()}-{uuid.uuid4().hex}"
    os.mkdir(cdir, 0o700); notes = {}
    try: os.rename(meta, cdir / "submission.json")
    except FileNotFoundError:
        cdir.rmdir(); return None, {"vanished": True}
    except OSError as e:   # cannot claim the trigger: remove it so the path unit cannot loop
        notes["claim_error"] = type(e).__name__
        if isinstance(e, OSError) and e.errno: notes["claim_errno"] = e.errno
        try: _q_remove(meta); notes["trigger_dropped"] = True
        except OSError as e2: notes["trigger_drop_error"] = type(e2).__name__
        try: _q_remove(sh); notes["sh_dropped"] = True   # no stale sidecar for a later submission with the same name
        except FileNotFoundError: pass
        except OSError as e3: notes["sh_drop_error"] = type(e3).__name__
        cdir.rmdir(); return None, notes
    try: os.rename(sh, cdir / "submission.sh")
    except FileNotFoundError: notes["sh_missing"] = True
    except OSError as e:   # never leave a stale sidecar for a later submission with the same name
        notes["sh_claim_error"] = type(e).__name__
        try: _q_remove(sh); notes["sh_dropped"] = True
        except OSError as e2: notes["sh_drop_error"] = type(e2).__name__
    return cdir, notes

def _q_snap(p: Path, limit: int):
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode): return None
        with os.fdopen(os.dup(fd), "rb") as f: return f.read(limit + 1)
    finally: os.close(fd)

def _q_record(cdir: Path, original: str, reason: str, read: dict, notes: dict):
    \"\"\"Replace the claimed (submitter-owned, possibly still open) originals with bounded root-owned copies of the bytes the
    validation read (or a bounded snapshot for a file validation never reached); everything else is removed, never retained.\"\"\"
    kept, discarded, uid = {}, [], None
    for n, lim in Q_LIMITS.items():
        p = cdir / n
        try: st = p.lstat()
        except FileNotFoundError: continue
        if n == "submission.json": uid = st.st_uid
        data = read.get(n)
        if data is None and stat.S_ISREG(st.st_mode) and st.st_size <= lim:
            try: data = _q_snap(p, lim)
            except OSError: data = None
        _q_remove(p)
        if data is not None and len(data) <= lim:
            fd = os.open(cdir / (n + ".kept"), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "wb") as f: f.write(data)
            kept[n] = hashlib.sha256(data).hexdigest()
        else: discarded.append({"file": n, "size": st.st_size, "type": stat.S_IFMT(st.st_mode)})
    fd = os.open(cdir / "reason.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({"submission": original[:300], "uid": uid, "reason": reason[:200], "kept_sha256": kept, "discarded": discarded, **notes}, f)
    return uid

def _stage_one(meta: Path, sh: Path, store: Path, publish_inbox: Path, replay_ledger: Path, read: dict):
    # the live validation body follows byte-identical (only the byte capture is added); the no-op blocks keep its indentation
    if True:
        if True:
"""
OLD_BODY_A = ("            display = json.loads(_read_submitted(meta, 4096))[\"display\"]; assert isinstance(display, str) and 1 <= len(display) <= 400, \"display_invalid\"\n"
              "            data = _read_submitted(sh, 256_000); assert len(data) <= 256_000, \"bundle_too_large\"\n")
NEW_BODY_A = ("            mb = _read_submitted(meta, 4096); read[\"submission.json\"] = mb\n"
              "            display = json.loads(mb)[\"display\"]; assert isinstance(display, str) and 1 <= len(display) <= 400, \"display_invalid\"\n"
              "            data = _read_submitted(sh, 256_000); read[\"submission.sh\"] = data; assert len(data) <= 256_000, \"bundle_too_large\"\n")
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
        sh = inbox / (meta.stem + ".sh"); read = {}
        if quarantine is None:   # unchanged legacy path: validate in place, rejected entries stay
            try: r = _stage_one(meta, sh, store, publish_inbox, replay_ledger, read)
            except Exception as e: out.append({"submission": meta.name, "error": str(e)[:120]})
            else: meta.unlink(missing_ok=True); sh.unlink(missing_ok=True); out.append(r)
            continue
        try: cdir, notes = _q_claim(meta, sh, quarantine)
        except Exception as e:
            entry = {"submission": meta.name[:120], "quarantine_error": str(e)[:120]}
            try: _q_remove(meta); entry["trigger_dropped"] = True
            except OSError: pass
            out.append(entry); continue
        if cdir is None: out.append({"submission": meta.name[:120], **notes}); continue
        entry = {"submission": meta.name[:120]}; cj, cs = cdir / "submission.json", cdir / "submission.sh"
        try:
            if cs.exists() or cs.is_symlink():   # bind the pair to one submitter (sticky inbox: only the owner can replace its files)
                if cj.lstat().st_uid != cs.lstat().st_uid: raise ValueError("pair_owner_mismatch")
            r = _stage_one(cj, cs, store, publish_inbox, replay_ledger, read)
        except Exception as e:
            entry["error"] = str(e)[:120]
            try:
                import time
                uid = cj.lstat().st_uid
                ev = _q_prune(quarantine, time.time_ns(), uid, cdir)
                if ev: entry["evicted"] = ev
                _q_record(cdir, meta.name, str(e), read, notes); entry["quarantined"] = cdir.name
            except Exception as qe: entry["quarantine_error"] = str(qe)[:120]; entry["claimed"] = cdir.name
        else:
            entry.update(r)
            try: _q_drop_entry(cdir)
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
