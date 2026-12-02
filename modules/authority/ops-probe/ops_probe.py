#!/usr/bin/env python3
"""NYXA ops probe: read-only, fixed-catalog diagnostics executed as root, so agents need no passkey bundle (and no root shell) for
diagnosis. Input: one JSON request {id, probe, args} from a spool written by the governed runtime AFTER gamma + mandate (the runtime is
the only writer; spool root:nyxamcp 1730). Output: {id, probe, ok, data|error} in results/ (root:nyxamcp 0640).
Never returns file contents, journal messages or bundle output; only metadata, states and counts. Every argument is validated
against an allowlist; no shell, no subprocess with caller-controlled argv beyond allowlisted unit names.
usage: ops_probe.py process <spool-dir> <results-dir>"""
import json, os, re, stat, subprocess, sys, time
from pathlib import Path

UNITS = {"nyxa-admin-stage.path", "nyxa-admin-stage.service", "nyxa-admin-apply.path", "nyxa-admin-apply.service",
         "nyxa-sophia-shadow.timer", "nyxa-sophia-shadow.service", "nyxa-sophia-room-pilot.timer", "nyxa-mailbox-worker.timer",
         "nyxa-mailbox-worker.service", "nyxa-codex-runner.path", "nyxa-codex-runner.service", "nyxa-claude-mcp-bridge.service",
         "nyxa-claude-mcp-bridge-bound.service", "nyxa-governed-memory-mcp.service", "nyxa-tunnel-client.service",
         "nyxa-audit-integrity-guard.timer", "nyxa-study-agent.timer", "nyxa-dream-shadow-v1.timer", "nyxa-authority-publisher.service",
         "nyxa-authority-v1.service", "nyxa-publish-stage.service", "sophia-research-feed.timer"}
META_ROOTS = ("/var/lib/nyxa-admin/", "/var/lib/nyxa-sophia-shadow/", "/opt/nyxa-admin-executor/", "/opt/nyxa-governed-memory-mcp-runtime/dist/",
              "/opt/nyxa-mailbox-worker/", "/etc/systemd/system/", "/var/lib/sentinelx/uploads/nyxa-passkey-v1/data/sophia-intake/")
PATTERNS = {"untrusted_file": "untrusted_file", "failed": "Failed with result", "started": "Started ", "error": "Error"}
RECEIPTS = Path("/var/lib/nyxa-admin/receipts"); LEDGER = Path("/var/lib/nyxa-admin/ledger")
ID = re.compile(r"^[0-9a-f]{32}$"); SHA = re.compile(r"^[0-9a-f]{64}$")

def _sc(*a):
    r = subprocess.run(["/usr/bin/systemctl", *a], capture_output=True, text=True, timeout=10, env={"PATH": "/usr/bin:/bin", "LANG": "C"})
    return r.stdout.strip()

def receipts_latest(args):
    n = args.get("limit", 10)
    if type(n) is not int or not 1 <= n <= 30: raise ValueError("limit_invalid")
    out = []
    for p in sorted(RECEIPTS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:n]:
        try: d = json.loads(p.read_text())
        except Exception: continue
        steps = (d.get("result") or {}).get("steps") or []
        out.append({"file": p.name[:80], "grant_id": d.get("grant_id"), "bundle_sha256": d.get("bundle_sha256"), "status": d.get("status"),
                    "reason": d.get("reason"), "at": d.get("at"), "steps": [{"mode": s.get("mode"), "rc": s.get("rc")} for s in steps]})
    return out

def unit_state(args):
    u = args.get("unit")
    if u not in UNITS: raise ValueError("unit_not_allowlisted")
    props = _sc("show", u, "-p", "ActiveState", "-p", "SubState", "-p", "Result", "-p", "NRestarts", "-p", "UnitFileState", "-p", "ConditionResult", "-p", "DropInPaths")
    return dict(l.split("=", 1) for l in props.splitlines() if "=" in l)

def journal_count(args):
    u, pat, hours = args.get("unit"), args.get("pattern"), args.get("hours", 1)
    if u not in UNITS: raise ValueError("unit_not_allowlisted")
    if pat not in PATTERNS: raise ValueError("pattern_not_allowlisted")
    if type(hours) is not int or not 1 <= hours <= 48: raise ValueError("hours_invalid")
    r = subprocess.run(["/usr/bin/journalctl", "-u", u, "--since", f"-{hours}h", "--no-pager", "-o", "cat"], capture_output=True, text=True, timeout=20, env={"PATH": "/usr/bin:/bin", "LANG": "C"})
    return {"unit": u, "pattern": pat, "hours": hours, "count": sum(1 for l in r.stdout.splitlines() if PATTERNS[pat] in l)}

def path_meta(args):
    p = args.get("path")
    if not isinstance(p, str) or len(p) > 300 or "/../" in p or p.endswith("/..") or "\x00" in p: raise ValueError("path_invalid")
    if not any(p == r.rstrip("/") or p.startswith(r) for r in META_ROOTS): raise ValueError("path_not_allowlisted")
    try: st = os.lstat(p)
    except FileNotFoundError: return {"path": p, "exists": False}
    kind = "dir" if stat.S_ISDIR(st.st_mode) else "link" if stat.S_ISLNK(st.st_mode) else "file" if stat.S_ISREG(st.st_mode) else "other"
    out = {"path": p, "exists": True, "type": kind, "uid": st.st_uid, "gid": st.st_gid, "mode": oct(st.st_mode & 0o7777), "size": st.st_size, "mtime": int(st.st_mtime)}
    if kind == "dir": out["entries"] = min(len(os.listdir(p)), 100000)
    if kind == "file" and st.st_size <= 64 * 1024 * 1024:
        import hashlib
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            if stat.S_ISREG(os.fstat(fd).st_mode):
                h = hashlib.sha256()
                while (b := os.read(fd, 1 << 20)): h.update(b)
                out["sha256"] = h.hexdigest()
        finally: os.close(fd)
    return out

def ledger_summary(args):
    names = os.listdir(LEDGER)
    return {"initialized": "ledger-initialized" in names, "artifact_markers": sum(n.startswith("artifact-") for n in names),
            "grant_markers": sum(n.startswith("grant-") for n in names), "nonce_markers": sum(n.startswith("nonce-") for n in names)}

CATALOG = {"receipts.latest": receipts_latest, "unit.state": unit_state, "journal.count": journal_count, "path.meta": path_meta, "ledger.summary": ledger_summary}

def handle(req):
    if not isinstance(req, dict) or set(req) - {"id", "probe", "args", "actor", "mandate_id"} or not ID.fullmatch(str(req.get("id"))): raise ValueError("request_invalid")
    fn = CATALOG.get(req.get("probe"))
    if not fn: raise ValueError("probe_unknown")
    args = req.get("args") or {}
    if not isinstance(args, dict): raise ValueError("args_invalid")
    return fn(args)

def _read_request(p: Path):
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size > 4096: raise ValueError("request_file_untrusted")
        return json.loads(os.read(fd, 4097))
    finally: os.close(fd)

def process(spool: Path, results: Path, result_gid=None):
    done = []
    for p in sorted(spool.glob("*.json"))[:50]:
        rid = p.stem
        try:
            req = _read_request(p)
            if req.get("id") != rid: raise ValueError("id_mismatch")
            out = {"id": rid, "probe": req.get("probe"), "ok": True, "data": handle(req), "at": int(time.time())}
        except Exception as e:
            out = {"id": rid if ID.fullmatch(rid) else None, "ok": False, "error": str(e)[:80] if isinstance(e, ValueError) else "probe_failed", "at": int(time.time())}
        finally:
            try: p.unlink()
            except OSError: pass
        if not out.get("id"): continue
        fd = os.open(results / f"{rid}.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640)
        with os.fdopen(fd, "w") as f:
            if result_gid is not None: os.fchown(f.fileno(), 0, result_gid)
            json.dump(out, f); f.flush(); os.fsync(f.fileno())
        done.append(rid)
    now = time.time()
    for r in results.glob("*.json"):   # results are fetched within seconds; keep the directory bounded
        try:
            if now - r.lstat().st_mtime > 3600: r.unlink()
        except OSError: pass
    return done

if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] != "process": raise SystemExit(2)
    import grp
    print(json.dumps({"processed": process(Path(sys.argv[2]), Path(sys.argv[3]), grp.getgrnam("nyxamcp").gr_gid)}))
