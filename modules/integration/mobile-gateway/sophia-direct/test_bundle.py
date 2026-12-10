import hashlib, http.server, os, shutil, subprocess, sys, tempfile, threading, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
GOOD_JS = "console.log(1);\n"
SERVER_JS = "const app={};\nfunction a(){}\n// GET /api/room/history\napp.get('/api/room/history', ()=>{});\n"

def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()

class H(http.server.BaseHTTPRequestHandler):
    codes = {"/api/room/sophia": 403, "/api/room/message": 401}
    def do_POST(self):
        self.send_response(H.codes.get(self.path, 404)); self.end_headers()
    def log_message(self, *a): pass

class T(unittest.TestCase):
    @classmethod
    def setUpClass(c):
        c.srv = http.server.HTTPServer(("127.0.0.1", 0), H); c.port = c.srv.server_address[1]
        threading.Thread(target=c.srv.serve_forever, daemon=True).start()
    @classmethod
    def tearDownClass(c): c.srv.shutdown()
    def setUp(s):
        H.codes = {"/api/room/sophia": 403, "/api/room/message": 401}
        s.d = tempfile.mkdtemp(); s.api = s.d + "/api"; os.makedirs(s.api)
        open(s.api + "/server.js", "w").write(SERVER_JS)
        s.mod = s.d + "/sophia-direct.js"; open(s.mod, "w").write(GOOD_JS)
        s.trig = s.d + "/restart.trigger"; s.orig = sha(s.api + "/server.js")
    def tearDown(s): shutil.rmtree(s.d)
    def build(s, orig=None):
        out = s.d + "/b.sh"
        subprocess.run([sys.executable, HERE + "/build_sophia_direct_bundle.py", "--module", s.mod, "--orig-sha", orig or s.orig,
            "--out", out, "--api", s.api, "--src", s.mod, "--bk-root", s.d, "--trigger", s.trig,
            "--url", "http://127.0.0.1:%d/api/room/sophia" % s.port], check=True, capture_output=True)
        return out
    def run_(s, b, m): return subprocess.run(["bash", b, m], capture_output=True, text=True)

    def test_apply_verify_rollback(s):
        b = s.build(); r = s.run_(b, "--apply"); s.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        s.assertIn("SOPHIA_DIRECT_V1_BEGIN", open(s.api + "/server.js").read())
        s.assertEqual(sha(s.api + "/sophia-direct.js"), sha(s.mod)); s.assertTrue(os.path.exists(s.trig))
        v = s.run_(b, "--verify"); s.assertEqual(v.returncode, 0, v.stdout); s.assertIn("SD_VERIFIED", v.stdout)
        r = s.run_(b, "--rollback"); s.assertEqual(r.returncode, 0, r.stdout); s.assertIn("SD_ROLLED_BACK", r.stdout)
        s.assertEqual(sha(s.api + "/server.js"), s.orig); s.assertFalse(os.path.exists(s.api + "/sophia-direct.js"))
    def test_patch_inserted_once_before_anchor(s):
        b = s.build(); s.run_(b, "--apply"); t = open(s.api + "/server.js").read()
        s.assertEqual(t.count("SOPHIA_DIRECT_V1_BEGIN"), 1)
        s.assertLess(t.index("SOPHIA_DIRECT_V1_END"), t.index("app.get('/api/room/history'"))
    def test_base_mismatch_changes_nothing(s):
        b = s.build(orig="0" * 64); r = s.run_(b, "--apply")
        s.assertEqual(r.returncode, 5); s.assertIn("SD_BASE_MISMATCH", r.stdout)
        s.assertEqual(sha(s.api + "/server.js"), s.orig); s.assertFalse(os.path.exists(s.api + "/sophia-direct.js")); s.assertFalse(os.path.exists(s.trig))
    def test_missing_anchor_changes_nothing(s):
        open(s.api + "/server.js", "w").write("const app={};\n"); s.orig = sha(s.api + "/server.js")
        b = s.build(); r = s.run_(b, "--apply"); s.assertIn("SD_PATCH_FAILED", r.stdout)
        s.assertEqual(sha(s.api + "/server.js"), s.orig); s.assertFalse(os.path.exists(s.api + "/sophia-direct.js")); s.assertFalse(os.path.exists(s.trig))
    def test_syntax_error_module_changes_nothing(s):
        open(s.mod, "w").write("function ( {\n"); b = s.build(); r = s.run_(b, "--apply")
        s.assertIn("SD_SYNTAX_FAILED", r.stdout); s.assertEqual(sha(s.api + "/server.js"), s.orig)
        s.assertFalse(os.path.exists(s.api + "/sophia-direct.js")); s.assertFalse(os.path.exists(s.trig))
    def test_source_tampered_after_build(s):
        b = s.build(); open(s.mod, "w").write("console.log(2);\n"); r = s.run_(b, "--apply")
        s.assertEqual(r.returncode, 5); s.assertIn("SD_SOURCE_MISMATCH", r.stdout)
    def test_second_apply_refused(s):
        b = s.build(); s.run_(b, "--apply"); after = sha(s.api + "/server.js"); bk = sha(s.d + "/backup-sophia-direct-" + sha(s.mod)[:12] + "/server.js.orig")
        r = s.run_(b, "--apply")
        s.assertEqual(r.returncode, 5); s.assertIn("SD_BASE_MISMATCH", r.stdout)
        s.assertEqual(sha(s.api + "/server.js"), after); s.assertEqual(bk, s.orig)
    def test_verify_fails_when_route_missing(s):
        b = s.build(); s.run_(b, "--apply"); H.codes = {"/api/room/message": 401}
        v = s.run_(b, "--verify"); s.assertEqual(v.returncode, 1); s.assertIn("SD_ROUTE_PROBE_FAILED http=404", v.stdout)
    def test_verify_fails_when_legacy_broken(s):
        b = s.build(); s.run_(b, "--apply"); H.codes = {"/api/room/sophia": 403, "/api/room/message": 500}
        v = s.run_(b, "--verify"); s.assertEqual(v.returncode, 1); s.assertIn("SD_LEGACY_PROBE_FAILED", v.stdout)
    def test_rollback_without_backup_refused(s):
        b = s.build(); r = s.run_(b, "--rollback"); s.assertEqual(r.returncode, 1); s.assertIn("SD_NO_VALID_BACKUP", r.stdout)
    def test_display_within_limit(s):
        s.build(); import json; s.assertLessEqual(len(json.load(open(s.d + "/b.json"))["display"]), 300)

if __name__ == "__main__": unittest.main()
