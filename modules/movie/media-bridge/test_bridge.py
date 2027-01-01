#!/usr/bin/env python3
"""Tests für media_register.py und bridge.py (lokal, temporäre Registry/Token, Port zufällig)."""
import json, os, socket, subprocess, sys, tempfile, time, urllib.request, urllib.error
HERE = os.path.dirname(os.path.abspath(__file__))
T = tempfile.mkdtemp(prefix="bridge-")
os.environ["MEDIA_REGISTRY"] = os.path.join(T, "reg.jsonl")
tok = os.path.join(T, "owner.token"); open(tok, "w").write("t" * 40)
vid = os.path.join(T, "clip.mp4")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=24:duration=1",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", vid], check=True)
sys.path.insert(0, HERE); import media_register as reg
ok = []
def check(n, c): ok.append(c); print(("PASS " if c else "FAIL ") + n)

e1 = reg.add(vid, name="clip", scene="S12", provenance="test", canon="technical_test")
e2 = reg.add(vid, name="clip")
check("register idempotent by hash", e1["id"] == e2["id"] and len(reg.load()) == 1)
check("metadata probed", e1["media"]["width"] == 320 and e1["media"]["codec"] == "h264")
open(vid, "ab").write(b"\0")  # neue Version (anderer Hash)
e3 = reg.add(vid, name="clip")
check("new hash -> version 2", e3["version"] == 2 and len(reg.load()) == 2)
try:
    reg.add(vid, canon="bogus"); check("invalid canon rejected", False)
except SystemExit:
    check("invalid canon rejected", True)

s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
env = dict(os.environ, BRIDGE_TOKEN_FILE=tok, BRIDGE_PORT=str(port))
p = subprocess.Popen([sys.executable, os.path.join(HERE, "bridge.py")], env=env, stderr=subprocess.PIPE)
base = f"http://127.0.0.1:{port}"
for _ in range(50):
    try: urllib.request.urlopen(base + "/healthz"); break
    except Exception: time.sleep(0.1)

def get(path, hdr=None):
    r = urllib.request.Request(base + path, headers=hdr or {})
    try:
        with urllib.request.urlopen(r) as resp: return resp.status, dict(resp.headers), resp.read()
    except urllib.error.HTTPError as ex: return ex.code, dict(ex.headers), b""

A = {"Authorization": "Bearer " + "t" * 40}
try:
    check("healthz open", get("/healthz")[0] == 200)
    check("list needs auth", get("/v1/media")[0] == 401)
    check("wrong token rejected", get("/v1/media", {"Authorization": "Bearer x"})[0] == 401)
    c, _, b = get("/v1/media", A); check("list with token", c == 200 and len(json.loads(b)["media"]) == 2)
    c, _, b = get(f"/v1/media/{e1['id']}", A); check("meta hides path", c == 200 and "path" not in json.loads(b))
    size = os.path.getsize(vid)
    c, h, b = get(f"/v1/media/{e3['id']}/file", A); check("full file 200", c == 200 and len(b) == size and h.get("Accept-Ranges") == "bytes")
    c, h, b = get(f"/v1/media/{e3['id']}/file", dict(A, Range="bytes=10-99")); check("range 206", c == 206 and len(b) == 90 and h["Content-Range"] == f"bytes 10-99/{size}")
    c, h, b = get(f"/v1/media/{e3['id']}/file", dict(A, Range="bytes=-16")); check("suffix range", c == 206 and len(b) == 16)
    check("range beyond size 416", get(f"/v1/media/{e3['id']}/file", dict(A, Range=f"bytes={size+5}-"))[0] == 416)
    check("unknown id 404", get("/v1/media/0123456789abcdef/file", A)[0] == 404)
    check("path traversal 404", get("/v1/media/../../etc/passwd", A)[0] in (401, 404))
    # Cookie-Login (Browser)
    class NoRedir(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k): return None
    op = urllib.request.build_opener(NoRedir)
    try: op.open(base + "/login?t=" + "t" * 40 + f"&next=/play/{e1['id']}")
    except urllib.error.HTTPError as ex: lc, lh = ex.code, dict(ex.headers)
    check("login sets cookie + redirect", lc == 303 and "nyxa_media=" in lh.get("Set-Cookie", "") and lh["Location"] == f"/play/{e1['id']}")
    try: op.open(base + "/login?t=" + "t" * 40 + "&next=//evil.example")
    except urllib.error.HTTPError as ex: check("open redirect blocked", dict(ex.headers)["Location"] == "/v1/media")
    c, _, b = get(f"/play/{e1['id']}", {"Cookie": "nyxa_media=" + "t" * 40}); check("play page via cookie", c == 200 and b"<video" in b)
    check("bad login 401", get("/login?t=nope")[0] == 401)
finally:
    p.terminate(); log = p.stderr.read().decode()
check("token never logged", "t" * 40 not in log)
print(f"\n{sum(ok)}/{len(ok)} passed"); sys.exit(0 if all(ok) else 1)
