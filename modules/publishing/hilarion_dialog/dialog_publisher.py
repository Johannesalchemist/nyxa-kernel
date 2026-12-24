#!/usr/bin/env python3
"""HILARION-PUBLIC-3D-01 — governed publisher for exactly ONE public directory on Server A (user deploy, no root):
    <pages>/hilarious-in-hilarion/dialog/

Transport (ssh forced command from the Server B executor key, only reachable from a passkey-approved admin bundle):
    stdin = one JSON header line + raw tar bytes
    header {"schema":"nyxa-hilarion-dialog-v1","op":"publish","release":<sha256 of tar>,"files":{relpath: sha256},"bundle_sha256":<hex>}
        or {"schema":"nyxa-hilarion-dialog-v1","op":"rollback","backup":<backup id>,"bundle_sha256":<hex>}
        or {"schema":"nyxa-hilarion-dialog-v1","op":"status"}

Guarantees (all enforced here, independent of the sender):
  * target directory is fixed; no path from the request is ever used as a path outside the staged copy
  * strict file policy: allow-listed extensions, no symlinks/devices, no hidden names, no '..', depth <= 4, size caps,
    no server-side code (php, twig processing, .htaccess, yaml), digitalleria-category.md required
  * every byte is hash-checked against the header manifest and the release hash
  * atomic swap: the previous version is kept as a backup (rollback restores it atomically)
  * replay ledger per release hash and per bundle hash; receipts for every attempt; shared Digitalleria publishing lock
"""
import fcntl, hashlib, io, json, os, re, shutil, socket, sys, tarfile, tempfile, time
from pathlib import Path

SCHEMA = "nyxa-hilarion-dialog-v1"
PAGES = Path(os.environ.get("HDP_PAGES_ROOT", "/var/www/news.digitalleria.com/user/pages"))
PARENT_REL = "hilarious-in-hilarion"; NAME = "dialog"
STATE = Path(os.environ.get("HDP_STATE", str(Path.home() / "hilarion-dialog-publisher" / "state")))
LOCK = Path(os.environ.get("HDP_LOCK", str(Path.home() / ".digitalleria-news-publish.lock")))
SITE = "https://news.digitalleria.com"
EXT = {"html", "md", "js", "mjs", "css", "json", "jpg", "jpeg", "png", "webp", "avif", "mp4", "webm", "mp3", "ogg", "m4a",
       "glb", "woff2", "txt", "vtt"}
PATH_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,60}(\.[a-z0-9]{1,5})?$")
MAX_FILE = 60 * 1024 * 1024; MAX_TOTAL = 250 * 1024 * 1024; MAX_FILES = 200; MAX_DEPTH = 4
HEADER_MAX = 64 * 1024
sha = lambda b: hashlib.sha256(b).hexdigest()
HEX = re.compile(r"^[0-9a-f]{64}$")


class Refused(Exception):
    pass


def target():
    return PAGES / PARENT_REL / NAME


def check_relpath(p):
    if not isinstance(p, str) or len(p) > 200: raise Refused("path_invalid")
    parts = p.split("/")
    if len(parts) > MAX_DEPTH or any(not PATH_RE.fullmatch(x) for x in parts): raise Refused(f"path_invalid:{p[:80]}")
    ext = parts[-1].rsplit(".", 1)[-1] if "." in parts[-1] else ""
    if ext not in EXT: raise Refused(f"extension_not_allowed:{p[:80]}")
    return ext


def check_content(rel, ext, data):
    if ext == "md":
        head = data[:8192].decode("utf-8", "replace")
        # Grav executes twig in page content when the frontmatter asks for it -> server-side code. Never allowed.
        if re.search(r"(?im)^\s*(process|twig_first|cache_enable|never_cache_twig)\s*:", head) or "{%" in data.decode("utf-8", "replace") \
                or "{{" in data.decode("utf-8", "replace"):
            raise Refused(f"server_side_template:{rel}")
    if b"<?php" in data[:4096] and ext in {"html", "md", "txt", "json", "css", "js", "mjs"}: raise Refused(f"php_marker:{rel}")


def validate_tree(files: dict):
    """files: {relpath: bytes}. Returns manifest {relpath: sha256}."""
    if not files or len(files) > MAX_FILES: raise Refused("file_count")
    if "digitalleria-category.md" not in files: raise Refused("category_page_missing")
    total = 0; man = {}
    for rel, data in files.items():
        ext = check_relpath(rel)
        if len(data) > MAX_FILE: raise Refused(f"file_too_large:{rel}")
        total += len(data); check_content(rel, ext, data); man[rel] = sha(data)
    if total > MAX_TOTAL: raise Refused("release_too_large")
    return man


def read_tar(raw: bytes):
    files = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as tf:
        for m in tf.getmembers():
            if m.isdir(): check_dir = m.name.rstrip("/"); [check_relpath_dirpart(x) for x in check_dir.split("/") if x]; continue
            if not m.isreg(): raise Refused(f"non_regular_member:{m.name[:80]}")
            if m.name in files: raise Refused("duplicate_member")
            check_relpath(m.name); f = tf.extractfile(m); files[m.name] = f.read(MAX_FILE + 1)
    return files


def check_relpath_dirpart(x):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,60}", x): raise Refused(f"dir_invalid:{x[:60]}")


def _mkstate():
    for d in ("ledger", "receipts", "backups"): (STATE / d).mkdir(parents=True, exist_ok=True, mode=0o700)


def _ledger(key):
    _mkstate()
    try: fd = os.open(STATE / "ledger" / key, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    except FileExistsError: raise Refused("already_executed")
    os.write(fd, str(int(time.time())).encode()); os.fsync(fd); os.close(fd)


def _receipt(obj):
    _mkstate(); obj = {"schema": SCHEMA + "-receipt", "at": int(time.time()), **obj}
    p = STATE / "receipts" / f"{obj['at']}-{obj.get('op', 'x')}-{os.urandom(4).hex()}.json"
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600); os.write(fd, json.dumps(obj, indent=1).encode()); os.close(fd)
    return str(p)


def _safe_parent():
    parent = PAGES / PARENT_REL
    for p in (PAGES, parent):
        if p.is_symlink() or not p.is_dir() or p.resolve() != p: raise Refused(f"unsafe_dir:{p}")
    t = target()
    if t.is_symlink() or (t.exists() and not t.is_dir()): raise Refused("target_not_a_directory")
    return parent


def _tree_manifest(d: Path):
    out = {}
    for p in sorted(d.rglob("*")):
        if p.is_symlink(): raise Refused("symlink_in_tree")
        if p.is_file(): out[str(p.relative_to(d))] = sha(p.read_bytes())
    return out


def _preflight_host():
    host = os.environ.get("HDP_HOST", "")   # read at call time; set by the forced-command env, never by the request
    if not host: raise Refused("host_not_configured")
    if socket.gethostname() != host or os.geteuid() != int(os.environ.get("HDP_UID", "-1")): raise Refused("wrong_host_or_user")


def _stash_current(parent: Path, stamp: str):
    """Moves the live directory aside. Same-parent rename works even if the old dir is root-owned (deploy is in www-data,
    the parent is group-writable). Backups we own go into STATE; a root-owned original stays as a hidden sibling."""
    t = target()
    if not t.exists(): return None
    side = parent / f".{NAME}-prev-{stamp}"
    os.rename(t, side)
    bid = f"{stamp}-{os.urandom(3).hex()}"; dst = STATE / "backups" / bid
    try:
        os.rename(side, dst); where = "state"
    except OSError:  # cross-owner move not possible (e.g. root-owned dir): keep a full copy in STATE, leave hidden sibling
        shutil.copytree(side, dst, symlinks=False); where = "copied_hidden_sibling_kept"
    return {"backup": bid, "where": where, "manifest": _tree_manifest(dst)}


def publish(files: dict, *, release, header_files, bundle_sha256, now=None):
    now = int(time.time()) if now is None else now
    man = validate_tree(files)
    if man != header_files: raise Refused("manifest_mismatch")
    _mkstate()
    with open(LOCK, "a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        parent = _safe_parent()
        _ledger(f"bundle-{bundle_sha256}"); _ledger(f"release-{release}-{now}")
        stamp = time.strftime("%Y%m%dT%H%M%S", time.gmtime(now))
        stage = Path(tempfile.mkdtemp(prefix=f".{NAME}-stage-", dir=parent))
        try:
            for rel, data in files.items():
                p = stage / rel; p.parent.mkdir(parents=True, exist_ok=True, mode=0o755)
                with open(p, "xb") as f: f.write(data)
                os.chmod(p, 0o644)
            for d in [stage, *[x for x in stage.rglob("*") if x.is_dir()]]: os.chmod(d, 0o755)
            if _tree_manifest(stage) != man: raise Refused("stage_mismatch")
        except BaseException:
            shutil.rmtree(stage, ignore_errors=True); raise
        prev = _stash_current(parent, stamp)
        try:
            os.rename(stage, target())
        except BaseException:
            if prev and prev["where"] == "state" and not target().exists(): os.rename(STATE / "backups" / prev["backup"], target())
            shutil.rmtree(stage, ignore_errors=True); raise
        r = {"op": "publish", "status": "PUBLISHED", "release": release, "bundle_sha256": bundle_sha256, "files": man,
             "previous": prev, "target": str(target())}
        r["receipt"] = _receipt(r); return r


def rollback(backup_id, *, bundle_sha256):
    if not re.fullmatch(r"\d{8}T\d{6}-[0-9a-f]{6}", str(backup_id)): raise Refused("backup_id_invalid")
    src = STATE / "backups" / backup_id
    if src.is_symlink() or not src.is_dir(): raise Refused("backup_not_found")
    with open(LOCK, "a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        parent = _safe_parent(); _ledger(f"bundle-{bundle_sha256}")
        man = _tree_manifest(src); validate_tree({k: (src / k).read_bytes() for k in man})
        stamp = time.strftime("%Y%m%dT%H%M%S", time.gmtime())
        stage = parent / f".{NAME}-restore-{os.urandom(4).hex()}"; shutil.copytree(src, stage, symlinks=False)
        prev = _stash_current(parent, stamp); os.rename(stage, target())
        r = {"op": "rollback", "status": "ROLLED_BACK", "restored": backup_id, "files": man, "previous": prev, "bundle_sha256": bundle_sha256}
        r["receipt"] = _receipt(r); return r


def status():
    t = target(); live = _tree_manifest(t) if t.is_dir() else None
    backups = sorted(x.name for x in (STATE / "backups").iterdir()) if (STATE / "backups").is_dir() else []
    return {"op": "status", "live_files": len(live or {}), "live_sha256": sha(json.dumps(live, sort_keys=True).encode()) if live else None,
            "backups": backups[-10:]}


def receive(stream=None):
    stream = stream or sys.stdin.buffer
    line = stream.readline(HEADER_MAX + 1)
    if len(line) > HEADER_MAX or not line.endswith(b"\n"): raise Refused("header_invalid")
    h = json.loads(line)
    if not isinstance(h, dict) or h.get("schema") != SCHEMA: raise Refused("schema_invalid")
    _preflight_host()
    if h.get("op") == "status" and set(h) == {"schema", "op"}: return status()
    if not HEX.fullmatch(str(h.get("bundle_sha256", ""))): raise Refused("bundle_sha_invalid")
    if h["op"] == "rollback" and set(h) == {"schema", "op", "backup", "bundle_sha256"}: return rollback(h["backup"], bundle_sha256=h["bundle_sha256"])
    if h["op"] != "publish" or set(h) != {"schema", "op", "release", "files", "bundle_sha256"} or not isinstance(h["files"], dict) \
            or not HEX.fullmatch(str(h["release"])): raise Refused("request_invalid")
    raw = stream.read(MAX_TOTAL * 2 + 1)
    if len(raw) > MAX_TOTAL * 2: raise Refused("release_too_large")
    if sha(raw) != h["release"]: raise Refused("release_hash_mismatch")
    return publish(read_tar(raw), release=h["release"], header_files=h["files"], bundle_sha256=h["bundle_sha256"])


def build_release(src_dir):
    """Deterministic tar (sorted, mtime 0, uid/gid 0, mode 0644/0755) -> (bytes, manifest). Used on Server B / in tests."""
    src = Path(src_dir); files = {}
    for p in sorted(src.rglob("*")):
        if p.is_symlink(): raise Refused("symlink_in_source")
        if p.is_file(): files[str(p.relative_to(src))] = p.read_bytes()
    man = validate_tree(files); buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:", format=tarfile.PAX_FORMAT) as tf:
        for rel in sorted(files):
            ti = tarfile.TarInfo(rel); ti.size = len(files[rel]); ti.mtime = 0; ti.mode = 0o644; ti.uid = ti.gid = 0; ti.uname = ti.gname = ""
            tf.addfile(ti, io.BytesIO(files[rel]))
    return buf.getvalue(), man


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        if mode == "receive": out = receive()
        elif mode == "check" and len(sys.argv) == 3: raw, man = build_release(sys.argv[2]); out = {"ok": True, "release": sha(raw), "files": len(man)}
        else: raise Refused("usage")
        print(json.dumps(out, ensure_ascii=False)); sys.exit(0)
    except (Refused, ValueError, tarfile.TarError, json.JSONDecodeError) as e:
        try: _receipt({"op": mode, "status": "REFUSED", "reason": str(e)[:200]})
        except Exception: pass
        print(json.dumps({"ok": False, "refused": str(e)[:200]})); sys.exit(2)
