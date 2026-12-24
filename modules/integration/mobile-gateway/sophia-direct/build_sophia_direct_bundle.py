#!/usr/bin/env python3
"""Generate the governed admin bundle for the Sophia-direct route (DRAFT v3, not submitted).
Convention: bundle supports --apply, --verify, --rollback; inputs pinned by SHA-256; no secrets printed.
Usage: build_sophia_direct_bundle.py --module sophia-direct.js --orig-sha <sha256 of live server.js> --out bundle.sh
Defaults are the production paths; tests override them. The route is registered DORMANT:
every caller gets 403 until SOPHIA_DIRECT_SERVICE_USERS is set in the Room process env (separate step).
--test-hooks builds a bundle with fault injection (SD_FAULT env). NEVER submit a --test-hooks bundle.
Scope: files, manifest, recovery, restart-generation check. The production start proof with authenticated
route probes and a synthetic positive probe is a separate authorized step (not part of this bundle).
"""
import argparse, hashlib, json, re

SNIPPET = r"""// SOPHIA_DIRECT_V1_BEGIN (governed bundle; route is dormant until SOPHIA_DIRECT_SERVICE_USERS is set)
try {
  const { createSophiaDirect } = require('./sophia-direct');
  const _sdUsers = String(process.env.SOPHIA_DIRECT_SERVICE_USERS || '').split(',').map(function(s){return s.trim();}).filter(Boolean);
  app.post('/api/room/sophia', requireAuth, createSophiaDirect({
    persona: ROOM_AGENTS.sophia,
    callModel: function(sys, msgs){ return anthropicCall(sys, msgs, 'claude-sonnet-4-6', 512); },
    readBridge: sophiaReadGateway,
    getMemories: getUserMemories,
    resolveMemoryUser: async function(){ return null; },
    loadAgentContext: loadAgentContext,
  }, { serviceUsers: _sdUsers }));
} catch (e) { console.error('[SOPHIA_DIRECT] not registered:', e && e.message); }
// SOPHIA_DIRECT_V1_END
"""
ANCHOR = "// GET /api/room/history\napp.get('/api/room/history'"

PAYLOAD = r'''
import sys, os, json, hashlib, shutil, subprocess, re, time, stat, tempfile, urllib.request, urllib.error, fcntl, random
CFG = json.loads(@CFG@)
API = CFG["api"]; S = API + "/server.js"; M = API + "/sophia-direct.js"; BK = CFG["bk"]; MAN = BK + "/manifest.json"

def out(code, msg):
    print(msg); sys.exit(code)
def sha_b(b): return hashlib.sha256(b).hexdigest()
def sha(p):
    try:
        with open(p, "rb") as f: return sha_b(f.read())
    except FileNotFoundError: return None
def fault(name):
    f = os.environ.get("SD_FAULT") if CFG["hooks"] else None
    if f == name: raise RuntimeError("fault:" + name)
    if f == "hard_" + name: os._exit(137)          # simulates kill -9 / power loss at this point
_LOCK = None
def take_lock():
    """One sophia-direct operation at a time (apply/verify/rollback): non-blocking exclusive flock next to the backup dir."""
    global _LOCK
    os.makedirs(os.path.dirname(BK), exist_ok=True)
    _LOCK = os.open(os.path.dirname(BK) + "/.sd-lock-" + os.path.basename(BK), os.O_RDWR | os.O_CREAT, 0o600)
    try: fcntl.flock(_LOCK, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: out(13, "SD_LOCKED another sophia-direct operation is running (nothing changed)")
def regular(p): return os.path.isfile(p) and not os.path.islink(p)
def fsync_dir(d):
    fd = os.open(d, os.O_RDONLY)
    try: os.fsync(fd)
    finally: os.close(fd)
def acl_of(p):
    if not shutil.which("getfacl"): return None
    r = subprocess.run(["getfacl", "-p", "--", p], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None
def meta_of(p):
    st = os.stat(p); return {"mode": stat.S_IMODE(st.st_mode), "uid": st.st_uid, "gid": st.st_gid, "acl": acl_of(p)}
def stage(dest, data, like, meta=None):
    """Write data to a temp file next to dest with owner/mode/ACL of `like` (or of the recorded `meta`); caller commits with os.replace."""
    fd, tmp = tempfile.mkstemp(prefix=".sd-", suffix=".tmp.js", dir=os.path.dirname(dest))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        m = meta if meta else meta_of(like); os.chmod(tmp, m["mode"])
        try: os.chown(tmp, m["uid"], m["gid"])
        except PermissionError:
            if os.geteuid() == 0: raise
        acl = m["acl"]
        if acl and shutil.which("setfacl"):
            r = subprocess.run(["setfacl", "--set-file=-", tmp], input=acl, text=True, capture_output=True)
            if r.returncode != 0: raise RuntimeError("acl_copy_failed")
        return tmp
    except BaseException:
        try: os.unlink(tmp)
        except FileNotFoundError: pass
        raise
def write_json_atomic(path, obj):
    fd, tmp = tempfile.mkstemp(prefix=".m-", dir=os.path.dirname(path))
    with os.fdopen(fd, "w") as f:
        json.dump(obj, f, indent=1); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)
def load_man():
    try:
        with open(MAN) as f: return json.load(f)
    except FileNotFoundError: return None
def node_check(path):
    return subprocess.run(["node", "--check", path], capture_output=True).returncode == 0
def write_trigger():
    with open(CFG["trigger"], "w") as f: f.write(str(int(time.time())) + "\n")

def plan_restore(man):
    """Decide per file what to do without changing anything. Returns (actions, conflicts)."""
    acts, conf = [], []
    cs, cm = sha(S), sha(M)
    if cs == man["server_orig_sha"]: pass
    elif cs == man["server_target_sha"]: acts.append("server")
    else: conf.append("server.js has unexpected content " + str(cs))
    if man["module_orig_sha"] is not None:
        if cm == man["module_orig_sha"]:
            mm = man.get("module_meta")
            if mm and cm is not None and regular(M):          # identical content, but did apply change owner/mode/ACL? then restore it
                cur = meta_of(M)
                if (cur["mode"], cur["uid"], cur["gid"], cur["acl"]) != (mm["mode"], mm["uid"], mm["gid"], mm["acl"]): acts.append("module")
        elif cm == man["module_target_sha"]: acts.append("module")
        else: conf.append("sophia-direct.js has unexpected content " + str(cm))
    else:
        if cm is None: pass
        elif cm == man["module_target_sha"]: acts.append("module_remove")
        else: conf.append("sophia-direct.js has unexpected content " + str(cm))
    return acts, conf
def do_restore(man, acts):
    """Atomic per-file restore. Order: server.js first (it references the module), then module."""
    if "server" in acts:
        data = open(BK + "/server.js.orig", "rb").read()
        if sha_b(data) != man["server_orig_sha"]: raise RuntimeError("backup_server_hash_mismatch")
        tmp = stage(S, data, S); os.replace(tmp, S)
    if "module" in acts:
        data = open(BK + "/sophia-direct.js.orig", "rb").read()
        if sha_b(data) != man["module_orig_sha"]: raise RuntimeError("backup_module_hash_mismatch")
        tmp = stage(M, data, S, man.get("module_meta")); os.replace(tmp, M)   # owner/mode/ACL of the ORIGINAL module, not of server.js
    if "module_remove" in acts:
        fault("rollback_delete"); os.unlink(M)
    fsync_dir(API)
    if sha(S) != man["server_orig_sha"] or sha(M) != man["module_orig_sha"]:
        raise RuntimeError("restore_hash_mismatch")

def apply():
    srcb = None
    if regular(CFG["src"]):
        with open(CFG["src"], "rb") as f: srcb = f.read()
    if srcb is None or sha_b(srcb) != CFG["sha"]: out(5, "SD_SOURCE_MISMATCH")
    if not shutil.which("node"): out(7, "SD_NO_NODE")
    for f_ in os.listdir(API):                          # staging files of a run killed before it wrote a manifest (we hold the lock)
        if f_.startswith(".sd-") and f_.endswith(".tmp.js"):
            try: os.unlink(API + "/" + f_)
            except FileNotFoundError: pass
    prior = load_man()
    if prior:
        if prior["state"] == "applied": out(6, "SD_ALREADY_APPLIED")
        if prior["state"] == "rolled_back_restart_pending": out(12, "SD_ROLLBACK_PENDING run --rollback to finish")
        acts, conf = plan_restore(prior)
        if conf: out(10, "SD_RECOVERY_FAILED " + "; ".join(conf))
        try: do_restore(prior, acts)
        except Exception as e: out(10, "SD_RECOVERY_FAILED " + type(e).__name__)
        os.replace(MAN, BK + "/manifest.%d.old.json" % int(time.time() * 1000))
    if not regular(S) or sha(S) != CFG["orig_sha"]: out(5, "SD_BASE_MISMATCH")
    text = open(S, encoding="utf-8").read()
    if text.count(CFG["anchor"]) != 1: out(9, "SD_PATCH_FAILED anchor count != 1")
    new_server = text.replace(CFG["anchor"], CFG["snippet"] + "\n" + CFG["anchor"], 1).encode("utf-8")
    if os.path.lexists(M) and not regular(M): out(9, "SD_MODULE_PATH_INVALID")
    mod_orig = sha(M)
    mod_meta = meta_of(M) if mod_orig is not None else None
    os.makedirs(BK, mode=0o700, exist_ok=True); os.chmod(BK, 0o700)
    shutil.copy2(S, BK + "/server.js.orig")
    if sha(BK + "/server.js.orig") != CFG["orig_sha"]: out(8, "SD_BACKUP_FAILED")
    if mod_orig is not None:
        shutil.copy2(M, BK + "/sophia-direct.js.orig")
        if sha(BK + "/sophia-direct.js.orig") != mod_orig: out(8, "SD_BACKUP_FAILED")
    tmp_m = tmp_s = None
    try:
        tmp_m = stage(M, srcb, S); tmp_s = stage(S, new_server, S)
        if not node_check(tmp_m) or not node_check(tmp_s): out(9, "SD_SYNTAX_FAILED")
    except SystemExit:
        for t_ in (tmp_m, tmp_s):
            if t_:
                try: os.unlink(t_)
                except FileNotFoundError: pass
        raise
    except Exception as e:
        for t_ in (tmp_m, tmp_s):
            if t_:
                try: os.unlink(t_)
                except FileNotFoundError: pass
        out(8, "SD_STAGE_FAILED " + type(e).__name__)
    fault("before_manifest")
    man = {"version": 3, "state": "prepared", "module_meta": mod_meta, "pre_listener": listener_ident(CFG["port"]), "apply_ts": int(time.time()), "server_orig_sha": CFG["orig_sha"],
           "server_target_sha": sha_b(new_server), "module_orig_sha": mod_orig, "module_target_sha": CFG["sha"]}
    try:
        write_json_atomic(MAN, man)
        os.replace(tmp_m, M); tmp_m = None; fault("after_module")
        os.replace(tmp_s, S); tmp_s = None; fsync_dir(API)
        if sha(M) != CFG["sha"] or sha(S) != man["server_target_sha"]: raise RuntimeError("post_write_hash_mismatch")
        fault("before_trigger"); write_trigger()
    except Exception as e:
        for t in (tmp_m, tmp_s):
            if t:
                try: os.unlink(t)
                except FileNotFoundError: pass
        acts, conf = plan_restore(man)
        try:
            if conf: raise RuntimeError("conflict")
            do_restore(man, acts)
        except Exception as e2:
            man["state"] = "recovery_failed"; write_json_atomic(MAN, man)
            out(10, "SD_RECOVERY_FAILED after " + type(e).__name__ + ": " + type(e2).__name__ + " (manual action required)")
        man["state"] = "apply_failed"; write_json_atomic(MAN, man)
        out(8, "SD_APPLY_FAILED_RECOVERED reason=" + type(e).__name__ + " (files restored, retry allowed)")
    man["state"] = "applied"; write_json_atomic(MAN, man)
    out(0, "SD_APPLIED patched_sha=" + man["server_target_sha"] + " (restart triggered; run --verify)")

def rollback():
    man = load_man()
    if not man: out(1, "SD_NO_MANIFEST")
    st = man["state"]
    if st == "rolled_back": out(0, "SD_ALREADY_ROLLED_BACK")
    if st != "rolled_back_restart_pending":
        acts, conf = plan_restore(man)
        if conf: out(11, "SD_ROLLBACK_CONFLICT " + "; ".join(conf) + " (nothing changed)")
        try: do_restore(man, acts)
        except Exception as e: out(10, "SD_ROLLBACK_FAILED " + type(e).__name__ + " (manual action required)")
        man["state"] = "rolled_back_restart_pending"; write_json_atomic(MAN, man)
    try: write_trigger()
    except Exception as e:
        out(12, "SD_ROLLBACK_PARTIAL files restored, restart trigger failed (" + type(e).__name__ + "); rerun --rollback")
    man["state"] = "rolled_back"; write_json_atomic(MAN, man)
    out(0, "SD_ROLLED_BACK")

def listener_pid(port):
    """PID of the process listening on 127.0.0.1/::1 `port`, from /proc (no ss dependency)."""
    inodes = set()
    for tbl in ("/proc/net/tcp", "/proc/net/tcp6"):
        try:
            for line in open(tbl).read().splitlines()[1:]:
                f = line.split()
                if f[3] == "0A" and int(f[1].rsplit(":", 1)[1], 16) == port: inodes.add(f[9])
        except FileNotFoundError: pass
    if not inodes: return None
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            for fd in os.listdir("/proc/%s/fd" % pid):
                try: tgt = os.readlink("/proc/%s/fd/%s" % (pid, fd))
                except OSError: continue
                if tgt.startswith("socket:[") and tgt[8:-1] in inodes: return pid
        except OSError: continue
    return None
def listener_ident(port):
    """(pid, start_ticks since boot) of the listener: exact process generation, independent of wall-clock granularity."""
    pid = listener_pid(port)
    if pid is None: return None
    try:
        raw = open("/proc/%s/stat" % pid).read()
        return {"pid": int(pid), "start_ticks": int(raw[raw.rindex(")") + 2:].split()[19])}
    except Exception: return None
def listener_start(port):
    pid = listener_pid(port)
    if pid is None: return None
    try:
        raw = open("/proc/%s/stat" % pid).read()
        rest = raw[raw.rindex(")") + 2:].split()
        btime = [int(l.split()[1]) for l in open("/proc/stat") if l.startswith("btime")][0]
        return int(btime + int(rest[19]) / os.sysconf("SC_CLK_TCK"))
    except Exception: return None
def probe(url):
    req = urllib.request.Request(url, data=b"{}", method="POST", headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=3) as r: return r.status
    except urllib.error.HTTPError as e: return e.code
    except Exception: return 0

def verify():
    man = load_man()
    if not man or man["state"] != "applied": out(1, "SD_NOT_APPLIED")
    if sha(S) != man["server_target_sha"]: out(1, "SD_SERVER_HASH_MISMATCH")
    if sha(M) != man["module_target_sha"]: out(1, "SD_MODULE_MISMATCH")
    if not node_check(S) or not node_check(M): out(1, "SD_SYNTAX_FAILED")
    pre = man.get("pre_listener"); cur = None; start = None
    def proven():
        nonlocal cur, start
        cur = listener_ident(CFG["port"]); start = listener_start(CFG["port"])
        if cur is None: return False
        if pre is not None: return cur != pre                 # a different process generation than the one running at apply time
        return start is not None and start >= man["apply_ts"]   # no listener at apply time: fall back to the (1 s granular) clock check
    for _ in range(CFG["wait_iters"]):
        if proven(): break
        time.sleep(2)
    if not proven():
        out(1, "SD_RESTART_NOT_PROVEN listener=%s before_apply=%s" % (cur, pre))
    c1 = probe(CFG["url"]); c2 = probe(CFG["url"].rsplit("/", 1)[0] + "/message")
    ctl = probe(CFG["url"] + "-nx-%08x" % random.getrandbits(32))      # control: a route that cannot exist
    if c1 not in (401, 403): out(1, "SD_ROUTE_PROBE_FAILED http=%s" % c1)
    if c2 not in (401, 403): out(1, "SD_LEGACY_PROBE_FAILED http=%s" % c2)
    if ctl != 404: out(1, "SD_ROUTE_NOT_DISTINGUISHABLE sophia=%s control(nonexistent)=%s: 401/403 cannot prove the handler is registered" % (c1, ctl))
    out(0, "SD_VERIFIED hashes+syntax ok, new process generation proven (pid=%s, before apply=%s), route registered (sophia=%s legacy=%s control=404). "
           "Authenticated route probe, empty-allowlist 403 at the handler and synthetic positive probe are a SEPARATE authorized step." % (cur["pid"], pre["pid"] if pre else None, c1, c2))

cmd = sys.argv[1] if len(sys.argv) > 1 else ""
if cmd in ("--apply", "--verify", "--rollback"): take_lock()
{"--apply": apply, "--verify": verify, "--rollback": rollback}.get(cmd, lambda: out(2, "usage: --apply|--verify|--rollback"))()
'''

def build(a):
    sha = hashlib.sha256(open(a.module, "rb").read()).hexdigest()
    m = re.search(r":(\d+)/", a.url)
    cfg = {"api": a.api, "src": a.src, "sha": sha, "orig_sha": a.orig_sha, "bk": a.bk_root + "/backup-sophia-direct-" + sha[:12],
           "trigger": a.trigger, "url": a.url, "port": int(m.group(1)), "hooks": bool(a.test_hooks),
           "wait_iters": a.wait_iters, "anchor": ANCHOR, "snippet": SNIPPET}
    body = PAYLOAD.replace("@CFG@", repr(json.dumps(cfg)))
    assert "\nPY\n" not in body
    s = "#!/bin/bash\n# NYXA admin bundle: sophia-direct-v1 (DRAFT v3). --apply | --verify | --rollback\nset -u\nexec python3 - \"$@\" <<'PY'\n" + body + "PY\n"
    open(a.out, "w").write(s)
    disp = "sophia-direct-v1: neue Route /api/room/sophia (dormant bis Service-Nutzer gesetzt), server.js-Patch mit Manifest/Recovery, Room-Neustart. Rollback vorhanden."
    assert len(disp) <= 300
    open(a.out[:-3] + ".json" if a.out.endswith(".sh") else a.out + ".json", "w").write(json.dumps({"display": disp}))
    print(a.out, hashlib.sha256(s.encode()).hexdigest(), "module_sha", sha)

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--module", required=True); p.add_argument("--orig-sha", required=True); p.add_argument("--out", required=True)
    p.add_argument("--api", default="/opt/thechat/apps/console/api"); p.add_argument("--src", default="/home/jo/nyxa-sophia-direct/sophia-direct.js")
    p.add_argument("--bk-root", default="/var/lib/nyxa-admin"); p.add_argument("--trigger", default="/var/lib/nyxa-room-control/restart.trigger")
    p.add_argument("--url", default="http://127.0.0.1:3000/api/room/sophia")
    p.add_argument("--wait-iters", type=int, default=20); p.add_argument("--test-hooks", action="store_true")
    build(p.parse_args())
