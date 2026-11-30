#!/usr/bin/env python3
"""Admin runner: quarantine rejected stage submissions instead of leaving them in the inbox (the path unit then retriggers in a loop
until start-limit-hit, which needs a root reset). Rejected <name>.json/<name>.sh are MOVED (rename, never followed) into a root-owned
0700 quarantine dir together with a reason file; successful stages are unchanged. Without a configured quarantine dir the runner keeps
the old behaviour. Input-hash pinned (live runner 0988aebe...), anchors count-checked. usage: patch_quarantine.py <in> <out>"""
import hashlib, sys
from pathlib import Path
PIN = "0988aebeeec7cd8df2fc86ae43a4a09441d965070955095b17807108b74a2d0b"
EDITS = [
 ("def stage(inbox: Path, store: Path, publish_inbox: Path, replay_ledger: Path = None):\n",
  "def _quarantine(meta: Path, sh: Path, quarantine: Path, reason: str):\n"
  "    \"\"\"Move a rejected submission out of the inbox (rename only, no link following) and record why. Root-owned 0700 dir required.\"\"\"\n"
  "    qst = quarantine.lstat()\n"
  "    if not stat.S_ISDIR(qst.st_mode) or qst.st_uid != 0 or qst.st_mode & 0o077: raise ValueError(\"quarantine_unsafe\")\n"
  "    tag = f\"{int(__import__('time').time())}-{uuid.uuid4().hex[:8]}-{meta.stem[:80]}\"\n"
  "    moved = []\n"
  "    for src, suffix in ((meta, \".json\"), (sh, \".sh\")):\n"
  "        try: os.rename(src, quarantine / f\"{tag}{suffix}\"); moved.append(suffix)\n"
  "        except FileNotFoundError: pass\n"
  "    fd = os.open(quarantine / f\"{tag}.reason.json\", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)\n"
  "    with os.fdopen(fd, \"w\") as f: json.dump({\"submission\": meta.name, \"reason\": reason[:200], \"moved\": moved}, f)\n"
  "    return tag\n\n"
  "def stage(inbox: Path, store: Path, publish_inbox: Path, replay_ledger: Path = None, quarantine: Path = None):\n"),
 ("        except Exception as e:\n            out.append({\"submission\": meta.name, \"error\": str(e)[:120]})\n",
  "        except Exception as e:\n            entry = {\"submission\": meta.name, \"error\": str(e)[:120]}\n"
  "            if quarantine is not None:\n"
  "                try: entry[\"quarantined\"] = _quarantine(meta, sh, quarantine, str(e))\n"
  "                except Exception as qe: entry[\"quarantine_error\"] = str(qe)[:120]\n"
  "            out.append(entry)\n"),
 ("Path(c[\"root_replay_ledger\"]) if \"root_replay_ledger\" in c else None)))\n",
  "Path(c[\"root_replay_ledger\"]) if \"root_replay_ledger\" in c else None, Path(c[\"quarantine\"]) if \"quarantine\" in c else None)))\n")]
if __name__ == "__main__":
    src, dst = sys.argv[1:3]; b = Path(src).read_bytes()
    if hashlib.sha256(b).hexdigest() != PIN: raise SystemExit("QUARANTINE_PATCH_REFUSED: input hash")
    t = b.decode()
    for old, new in EDITS:
        if t.count(old) != 1: raise SystemExit(f"QUARANTINE_PATCH_REFUSED: anchor {old[:40]!r}")
        t = t.replace(old, new)
    Path(dst).write_bytes(t.encode()); print("admin_runner.py", hashlib.sha256(t.encode()).hexdigest())
