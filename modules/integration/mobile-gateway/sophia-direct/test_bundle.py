import fcntl, hashlib, json, os, shutil, socket, subprocess, sys, tempfile, time, unittest, urllib.error, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
REAL_MODULE = HERE + "/sophia-direct.js"

# A small but REAL server: express-like app object, auth, the identifiers the patch references, listens on $PORT.
SERVER_JS = r"""'use strict';
const http = require('http');
const PORT = Number(process.env.PORT);
const routes = [];
const app = { get: (p, ...h) => routes.push(['GET', p, h]), post: (p, ...h) => routes.push(['POST', p, h]) };
function requireAuth(req, res, next) {
  const t = String(req.headers.authorization || '').replace('Bearer ', '');
  const u = { 'tok-gw': 'gw', 'tok-other': 'other' }[t];
  if (!u) { res.status(401).json({ error: 'auth' }); return; }
  req.user = { name: u }; next();
}
const ROOM_AGENTS = { sophia: { name: 'Sophia', id: 'sophia', system: 'SYS' } };
async function anthropicCall() { return 'fixture-antwort'; }
async function sophiaReadGateway() { throw new Error('down'); }
function getUserMemories() { return []; }
function loadAgentContext() { return ''; }
app.post('/api/room/message', requireAuth, (req, res) => res.json({ ok: true, legacy: true }));
// GET /api/room/history
app.get('/api/room/history', requireAuth, (req, res) => res.json({ ok: true }));
http.createServer((req, res) => {
  let raw = ''; req.on('data', c => raw += c);
  req.on('end', () => {
    try { req.body = raw ? JSON.parse(raw) : {}; } catch (_) { req.body = {}; }
    res.status = c => { res.statusCode = c; return res; };
    res.json = o => { res.setHeader('content-type', 'application/json'); res.end(JSON.stringify(o)); };
    const r = routes.find(x => x[0] === req.method && x[1] === req.url);
    if (!r) { res.statusCode = Number(process.env.UNKNOWN_STATUS || 404); return res.end('{}'); }
    let i = 0; const next = () => { const h = r[2][i++]; if (h) return h(req, res, next); };
    next();
  });
}).listen(PORT, '127.0.0.1');
"""
GOOD_JS = "module.exports = {};\n"

def sha(p):
    try:
        with open(p, "rb") as f: return hashlib.sha256(f.read()).hexdigest()
    except FileNotFoundError: return None
def tcp_ok():
    try: socket.socket().close(); return True
    except OSError: return False        # e.g. a sandbox that only allows AF_UNIX
TCP = tcp_ok()
def free_port():
    if not TCP: return 65001            # only used to build the bundle URL; tests that need a live server skip
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p
def stat_mode(p): return os.stat(p).st_mode & 0o777
def http_post(port, path, body=None, headers=None):
    req = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), data=json.dumps(body or {}).encode(), method="POST",
                                 headers=dict({"Content-Type": "application/json"}, **(headers or {})))
    try:
        with urllib.request.urlopen(req, timeout=3) as r: return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"{}")

class T(unittest.TestCase):
    def setUp(s):
        s.d = tempfile.mkdtemp(); s.api = s.d + "/api"; os.makedirs(s.api)
        s.port = free_port(); s.procs = []
        open(s.api + "/server.js", "w").write(SERVER_JS)
        s.mod = s.d + "/sophia-direct.js"; shutil.copy(REAL_MODULE, s.mod)
        s.trig = s.d + "/restart.trigger"; s.orig = sha(s.api + "/server.js"); s.bk = None
    def tearDown(s):
        for p in s.procs:
            p.kill(); p.wait()
        shutil.rmtree(s.d, ignore_errors=True)
    def build(s, orig=None, hooks=False, trigger=None):
        out = s.d + "/b.sh"
        cmd = [sys.executable, HERE + "/build_sophia_direct_bundle.py", "--module", s.mod, "--orig-sha", orig or s.orig, "--out", out,
               "--api", s.api, "--src", s.mod, "--bk-root", s.d, "--trigger", trigger or s.trig,
               "--url", "http://127.0.0.1:%d/api/room/sophia" % s.port, "--wait-iters", "2"]
        if hooks: cmd.append("--test-hooks")
        subprocess.run(cmd, check=True, capture_output=True)
        s.bk = s.d + "/backup-sophia-direct-" + sha(s.mod)[:12]
        return out
    def need_tcp(s):
        if not TCP: s.skipTest("sandbox denies TCP sockets: needs a live loopback server (NOT counted as passed)")
    def run_(s, b, m, **env):
        return subprocess.run(["bash", b, m], capture_output=True, text=True, env=dict(os.environ, **env))
    def start_app(s, **env):
        s.need_tcp()
        p = subprocess.Popen(["node", s.api + "/server.js"], env=dict(os.environ, PORT=str(s.port), **env),
                             stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        s.procs.append(p)
        for _ in range(100):
            try: socket.create_connection(("127.0.0.1", s.port), 0.1).close(); return p
            except OSError: time.sleep(0.05)
        raise AssertionError("app did not start: " + p.stderr.read(2000).decode())
    def restart_app(s, **env):
        for p in s.procs: p.kill(); p.wait()
        s.procs = []; return s.start_app(**env)
    def unchanged(s):
        s.assertEqual(sha(s.api + "/server.js"), s.orig); s.assertFalse(os.path.exists(s.trig))
        s.assertEqual([f for f in os.listdir(s.api) if f.startswith(".sd-")], [])

    # ---- happy path with a REAL patched app ----
    def test_apply_restart_verify_and_real_routes_then_rollback(s):
        s.start_app(); time.sleep(1.2)                       # old generation, started before apply
        b = s.build(); r = s.run_(b, "--apply"); s.assertEqual(r.returncode, 0, r.stdout)
        v = s.run_(b, "--verify"); s.assertEqual(v.returncode, 1, v.stdout); s.assertIn("SD_RESTART_NOT_PROVEN", v.stdout)  # old process still serving
        s.restart_app()                                       # the restart watcher's job
        v = s.run_(b, "--verify"); s.assertEqual(v.returncode, 0, v.stdout); s.assertIn("SD_VERIFIED", v.stdout)
        st, _ = http_post(s.port, "/api/room/sophia", {"message": "x"}); s.assertEqual(st, 401)                       # real auth in front
        st, body = http_post(s.port, "/api/room/sophia", {"message": "x"}, {"Authorization": "Bearer tok-other", "X-Nyxa-Device": "a" * 16})
        s.assertEqual((st, body["error"]), (403, "service_identity_required"))                                         # empty allowlist 403 at the handler
        st, body = http_post(s.port, "/api/room/message", {"message": "x"}, {"Authorization": "Bearer tok-gw"}); s.assertEqual((st, body.get("legacy")), (200, True))
        s.restart_app(SOPHIA_DIRECT_SERVICE_USERS="gw")      # synthetic positive probe with the allowlist set
        st, body = http_post(s.port, "/api/room/sophia", {"message": "hi"}, {"Authorization": "Bearer tok-gw", "X-Nyxa-Device": "a" * 16})
        s.assertEqual(st, 200); s.assertEqual(body["responses"][0]["message"], "fixture-antwort")
        r = s.run_(b, "--rollback"); s.assertEqual(r.returncode, 0, r.stdout); s.assertIn("SD_ROLLED_BACK", r.stdout)
        s.assertEqual(sha(s.api + "/server.js"), s.orig); s.assertFalse(os.path.exists(s.api + "/sophia-direct.js"))
        s.restart_app()
        st, _ = http_post(s.port, "/api/room/sophia", {"message": "x"}, {"Authorization": "Bearer tok-gw"}); s.assertEqual(st, 404)  # route gone again

    # ---- v3 hardening (Codex re-review findings) ----
    def test_second_operation_is_refused_while_lock_is_held(s):
        b = s.build(); fd = os.open(s.d + "/.sd-lock-" + os.path.basename(s.bk), os.O_RDWR | os.O_CREAT, 0o600); fcntl.flock(fd, fcntl.LOCK_EX)
        try:
            for m in ("--apply", "--verify", "--rollback"):
                r = s.run_(b, m); s.assertEqual(r.returncode, 13, (m, r.stdout)); s.assertIn("SD_LOCKED", r.stdout)
            s.unchanged(); s.assertFalse(os.path.exists(s.bk + "/manifest.json"))     # nothing touched while locked
        finally: os.close(fd)
        s.assertEqual(s.run_(b, "--apply").returncode, 0)                                # lock released: normal operation resumes
    def test_hard_kill_after_module_replace_is_recovered_by_next_apply(s):
        b = s.build(hooks=True); r = s.run_(b, "--apply", SD_FAULT="hard_after_module")
        s.assertEqual(r.returncode, 137)                                                 # process died: no in-process recovery ran
        s.assertEqual(json.load(open(s.bk + "/manifest.json"))["state"], "prepared")
        s.assertEqual(sha(s.api + "/server.js"), s.orig); s.assertEqual(sha(s.api + "/sophia-direct.js"), sha(s.mod))   # half-applied on disk
        r = s.run_(b, "--apply"); s.assertEqual(r.returncode, 0, r.stdout)                # next run restores, then applies cleanly
        s.assertEqual(json.load(open(s.bk + "/manifest.json"))["state"], "applied")
        s.assertEqual([f for f in os.listdir(s.api) if f.startswith(".sd-")], [])
    def test_rollback_restores_original_module_metadata_not_server_js_metadata(s):
        open(s.api + "/sophia-direct.js", "w").write("// vorhandene Fremdversion\n"); os.chmod(s.api + "/sophia-direct.js", 0o640)
        os.chmod(s.api + "/server.js", 0o600); s.orig = sha(s.api + "/server.js")
        b = s.build(); s.assertEqual(s.run_(b, "--apply").returncode, 0)
        m = json.load(open(s.bk + "/manifest.json")); s.assertEqual(m["module_meta"]["mode"], 0o640)
        s.assertEqual(stat_mode(s.api + "/sophia-direct.js"), 0o600)                     # patched copy follows server.js
        r = s.run_(b, "--rollback"); s.assertEqual(r.returncode, 0, r.stdout)
        s.assertEqual(stat_mode(s.api + "/sophia-direct.js"), 0o640)                     # original metadata back (was server.js's 0o600 before the fix)
        s.assertEqual(stat_mode(s.api + "/server.js"), 0o600)
    def test_kill_before_first_manifest_leaves_no_staging_files_after_next_apply(s):
        b = s.build(hooks=True); r = s.run_(b, "--apply", SD_FAULT="hard_before_manifest")
        s.assertEqual(r.returncode, 137); s.assertFalse(os.path.exists(s.bk + "/manifest.json"))
        s.assertTrue([f for f in os.listdir(s.api) if f.startswith(".sd-")])             # the kill really left staging files behind
        r = s.run_(b, "--apply"); s.assertEqual(r.returncode, 0, r.stdout)
        s.assertEqual([f for f in os.listdir(s.api) if f.startswith(".sd-")], [])
    def test_rollback_restores_metadata_even_when_module_content_is_identical(s):
        shutil.copy(s.mod, s.api + "/sophia-direct.js"); os.chmod(s.api + "/sophia-direct.js", 0o640)   # same bytes as the bundle's module
        os.chmod(s.api + "/server.js", 0o600); s.orig = sha(s.api + "/server.js")
        b = s.build(); s.assertEqual(s.run_(b, "--apply").returncode, 0)
        s.assertEqual(stat_mode(s.api + "/sophia-direct.js"), 0o600)                     # apply re-staged it with server.js metadata
        r = s.run_(b, "--rollback"); s.assertEqual(r.returncode, 0, r.stdout)
        s.assertEqual(stat_mode(s.api + "/sophia-direct.js"), 0o640)
    @unittest.skipUnless(os.geteuid() == 0, "needs root to chown")
    def test_rollback_restores_original_owner(s):
        open(s.api + "/sophia-direct.js", "w").write("// vorhandene Fremdversion\n"); os.chown(s.api + "/sophia-direct.js", 4242, 4343)
        b = s.build(); s.assertEqual(s.run_(b, "--apply").returncode, 0)
        s.assertEqual(os.stat(s.api + "/sophia-direct.js").st_uid, os.stat(s.api + "/server.js").st_uid)   # patched copy follows server.js
        r = s.run_(b, "--rollback"); s.assertEqual(r.returncode, 0, r.stdout)
        st = os.stat(s.api + "/sophia-direct.js"); s.assertEqual((st.st_uid, st.st_gid), (4242, 4343))
    def test_verify_proves_new_process_even_when_restart_is_within_the_same_second(s):
        s.start_app(); b = s.build(); s.assertEqual(s.run_(b, "--apply").returncode, 0)  # no sleep: old and new generation share a clock second
        s.restart_app(); v = s.run_(b, "--verify"); s.assertEqual(v.returncode, 0, v.stdout); s.assertIn("SD_VERIFIED", v.stdout)
    def test_verify_fails_when_401_cannot_prove_route_registration(s):
        s.start_app(); b = s.build(); s.assertEqual(s.run_(b, "--apply").returncode, 0)
        s.restart_app(UNKNOWN_STATUS="401")                                              # app answers 401 for ANY unknown path
        v = s.run_(b, "--verify"); s.assertEqual(v.returncode, 1, v.stdout); s.assertIn("SD_ROUTE_NOT_DISTINGUISHABLE", v.stdout)

    def test_patch_inserted_once_before_anchor_and_module_installed(s):
        b = s.build(); s.run_(b, "--apply"); t = open(s.api + "/server.js").read()
        s.assertEqual(t.count("SOPHIA_DIRECT_V1_BEGIN"), 1)
        s.assertLess(t.index("SOPHIA_DIRECT_V1_END"), t.index("app.get('/api/room/history'"))
        s.assertEqual(sha(s.api + "/sophia-direct.js"), sha(s.mod))
        m = json.load(open(s.bk + "/manifest.json")); s.assertEqual(m["state"], "applied")
        s.assertEqual((m["server_orig_sha"], m["server_target_sha"], m["module_target_sha"]), (s.orig, sha(s.api + "/server.js"), sha(s.mod)))
        s.assertIsNone(m["module_orig_sha"]); s.assertEqual(sha(s.bk + "/server.js.orig"), s.orig)

    def test_preexisting_module_is_backed_up_and_restored(s):
        open(s.api + "/sophia-direct.js", "w").write("// vorhandene Fremdversion\n"); before = sha(s.api + "/sophia-direct.js")
        b = s.build(); s.assertEqual(s.run_(b, "--apply").returncode, 0)
        s.assertEqual(sha(s.bk + "/sophia-direct.js.orig"), before); s.assertEqual(sha(s.api + "/sophia-direct.js"), sha(s.mod))
        r = s.run_(b, "--rollback"); s.assertEqual(r.returncode, 0, r.stdout); s.assertEqual(sha(s.api + "/sophia-direct.js"), before)

    # ---- failures leave nothing behind and can be retried ----
    def test_base_mismatch_changes_nothing(s):
        b = s.build(orig="0" * 64); r = s.run_(b, "--apply"); s.assertEqual(r.returncode, 5); s.assertIn("SD_BASE_MISMATCH", r.stdout)
        s.assertFalse(os.path.exists(s.api + "/sophia-direct.js")); s.assertFalse(os.path.exists(s.trig)); s.assertEqual(sha(s.api + "/server.js"), s.orig)
    def test_missing_anchor_changes_nothing_and_retry_works(s):
        good = open(s.api + "/server.js").read(); open(s.api + "/server.js", "w").write("const app={};\n"); s.orig = sha(s.api + "/server.js")
        b = s.build(); r = s.run_(b, "--apply"); s.assertEqual(r.returncode, 9); s.assertIn("SD_PATCH_FAILED", r.stdout)
        s.unchanged(); s.assertFalse(os.path.exists(s.api + "/sophia-direct.js"))
        open(s.api + "/server.js", "w").write(good); s.orig = sha(s.api + "/server.js"); b = s.build()
        s.assertEqual(s.run_(b, "--apply").returncode, 0)                         # retry not blocked by earlier failure
    def test_syntax_error_module_changes_nothing_and_retry_works(s):
        open(s.mod, "w").write("function ( {\n"); b = s.build(); r = s.run_(b, "--apply")
        s.assertEqual(r.returncode, 9); s.assertIn("SD_SYNTAX_FAILED", r.stdout); s.unchanged(); s.assertFalse(os.path.exists(s.api + "/sophia-direct.js"))
        shutil.copy(REAL_MODULE, s.mod); b = s.build(); s.assertEqual(s.run_(b, "--apply").returncode, 0)
    def test_source_tampered_after_build_has_no_side_effects(s):
        b = s.build(); open(s.mod, "w").write("module.exports={x:2};\n"); r = s.run_(b, "--apply")
        s.assertEqual(r.returncode, 5); s.assertIn("SD_SOURCE_MISMATCH", r.stdout); s.unchanged()
        s.assertFalse(os.path.exists(s.api + "/sophia-direct.js")); s.assertFalse(os.path.exists(s.bk + "/manifest.json"))
    def test_trigger_failure_on_apply_restores_everything_and_retry_works(s):
        os.mkdir(s.trig)                                                         # writing the trigger must fail
        b = s.build(); r = s.run_(b, "--apply"); s.assertEqual(r.returncode, 8); s.assertIn("SD_APPLY_FAILED_RECOVERED", r.stdout)
        s.assertEqual(sha(s.api + "/server.js"), s.orig); s.assertFalse(os.path.exists(s.api + "/sophia-direct.js"))
        s.assertEqual([f for f in os.listdir(s.api) if f.startswith(".sd-")], [])
        os.rmdir(s.trig); r = s.run_(b, "--apply"); s.assertEqual(r.returncode, 0, r.stdout)
    def test_crash_between_module_and_server_is_recovered_on_next_apply(s):
        b = s.build(hooks=True); r = s.run_(b, "--apply", SD_FAULT="after_module")
        s.assertEqual(r.returncode, 8)                                           # in-process recovery already ran
        s.assertEqual(sha(s.api + "/server.js"), s.orig); s.assertFalse(os.path.exists(s.api + "/sophia-direct.js"))
        # simulate a hard crash: state stuck at 'prepared' with the module already replaced
        shutil.copy(s.mod, s.api + "/sophia-direct.js"); m = json.load(open(s.bk + "/manifest.json")); m["state"] = "prepared"; json.dump(m, open(s.bk + "/manifest.json", "w"))
        b2 = s.build(); r = s.run_(b2, "--apply"); s.assertEqual(r.returncode, 0, r.stdout)
        s.assertTrue(any(f.endswith(".old.json") for f in os.listdir(s.bk)))
    def test_second_apply_refused_state_unchanged_and_backup_still_original(s):
        b = s.build(); s.assertEqual(s.run_(b, "--apply").returncode, 0); after = sha(s.api + "/server.js")
        r = s.run_(b, "--apply"); s.assertEqual(r.returncode, 6); s.assertIn("SD_ALREADY_APPLIED", r.stdout)
        s.assertEqual(sha(s.api + "/server.js"), after); s.assertEqual(sha(s.bk + "/server.js.orig"), s.orig)   # read AFTER the second call

    # ---- rollback honesty ----
    def test_rollback_refuses_when_server_changed_after_apply(s):
        b = s.build(); s.run_(b, "--apply")
        with open(s.api + "/server.js", "a") as f: f.write("// fremde spaetere Aenderung\n")
        edited = sha(s.api + "/server.js"); r = s.run_(b, "--rollback")
        s.assertEqual(r.returncode, 11); s.assertIn("SD_ROLLBACK_CONFLICT", r.stdout); s.assertNotIn("SD_ROLLED_BACK", r.stdout)
        s.assertEqual(sha(s.api + "/server.js"), edited); s.assertTrue(os.path.exists(s.api + "/sophia-direct.js"))
    def test_rollback_trigger_failure_is_never_reported_as_success_then_completes(s):
        b = s.build(); s.run_(b, "--apply"); os.unlink(s.trig); os.mkdir(s.trig)
        r = s.run_(b, "--rollback"); s.assertEqual(r.returncode, 12); s.assertIn("SD_ROLLBACK_PARTIAL", r.stdout); s.assertNotIn("SD_ROLLED_BACK", r.stdout)
        s.assertEqual(sha(s.api + "/server.js"), s.orig)                                   # files restored
        os.rmdir(s.trig); r = s.run_(b, "--rollback"); s.assertEqual(r.returncode, 0, r.stdout); s.assertIn("SD_ROLLED_BACK", r.stdout)
        r = s.run_(b, "--rollback"); s.assertEqual(r.returncode, 0); s.assertIn("SD_ALREADY_ROLLED_BACK", r.stdout)
    def test_rollback_delete_failure_is_never_reported_as_success(s):
        b = s.build(hooks=True); s.run_(b, "--apply")
        r = s.run_(b, "--rollback", SD_FAULT="rollback_delete"); s.assertNotEqual(r.returncode, 0); s.assertNotIn("SD_ROLLED_BACK", r.stdout); s.assertIn("SD_ROLLBACK_FAILED", r.stdout)
        r = s.run_(b, "--rollback"); s.assertEqual(r.returncode, 0, r.stdout)              # controlled retry works
        s.assertFalse(os.path.exists(s.api + "/sophia-direct.js"))
    def test_rollback_without_manifest_refused(s):
        b = s.build(); r = s.run_(b, "--rollback"); s.assertEqual(r.returncode, 1); s.assertIn("SD_NO_MANIFEST", r.stdout)

    # ---- verify honesty ----
    def test_verify_fails_when_route_missing_in_running_app(s):
        s.need_tcp()
        b = s.build(); s.run_(b, "--apply"); time.sleep(1.1)
        shutil.copy(s.api + "/server.js", s.d + "/patched.js")
        text = open(s.api + "/server.js").read(); i = text.index("// SOPHIA_DIRECT_V1_BEGIN"); j = text.index("// SOPHIA_DIRECT_V1_END")
        open(s.d + "/nopatch.js", "w").write(text[:i] + text[j:])                          # running generation without the route
        p = subprocess.Popen(["node", s.d + "/nopatch.js"], env=dict(os.environ, PORT=str(s.port)), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); s.procs.append(p)
        time.sleep(0.5); v = s.run_(b, "--verify"); s.assertEqual(v.returncode, 1); s.assertIn("SD_ROUTE_PROBE_FAILED http=404", v.stdout)
    def test_verify_fails_when_patched_app_cannot_start(s):
        b = s.build(); s.run_(b, "--apply")                                                 # nothing listens: no restart happened
        v = s.run_(b, "--verify"); s.assertEqual(v.returncode, 1); s.assertIn("SD_RESTART_NOT_PROVEN", v.stdout)
    def test_verify_detects_hash_drift(s):
        b = s.build(); s.run_(b, "--apply"); open(s.api + "/sophia-direct.js", "a").write("//x\n")
        v = s.run_(b, "--verify"); s.assertEqual(v.returncode, 1); s.assertIn("SD_MODULE_MISMATCH", v.stdout)
    def test_verify_without_apply_refused(s):
        b = s.build(); v = s.run_(b, "--verify"); s.assertEqual(v.returncode, 1); s.assertIn("SD_NOT_APPLIED", v.stdout)
    def test_display_within_limit_and_production_build_has_no_hooks(s):
        b = s.build(); s.assertLessEqual(len(json.load(open(s.d + "/b.json"))["display"]), 300)
        r = s.run_(b, "--apply", SD_FAULT="after_module"); s.assertEqual(r.returncode, 0, "fault hook must be inert without --test-hooks")

if __name__ == "__main__": unittest.main()
