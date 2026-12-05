#!/usr/bin/env python3
"""bridge.py — NYXA Media Bridge v2: geschützte Medienauslieferung (Erweiterung von /opt/nyxa-media-bridge).

Wiederverwendet: Bearer-Token-Modell und Token-Datei der bestehenden Bridge (owner.token, nie geloggt),
Registry aus media_register.py. Neu: Datei-Streaming mit HTTP-Range (Browser/MPV-Seek), HEAD,
Metadaten, kleine Abspielseite. Nur registrierte Medien sind abrufbar (kein Pfadzugriff).

Auth: Header "Authorization: Bearer <token>" (Agenten, mpv --http-header-fields=...) oder
      Cookie nyxa_media=<token> (Browser, gesetzt über /login?t=<token> einmalig, dann Redirect ohne Token).
Endpunkte: /healthz (offen) · /v1/media · /v1/media/<id> · /v1/media/<id>/file · /play/<id>
Bindung: BRIDGE_BIND (Default 127.0.0.1), BRIDGE_PORT (Default 8446). Für Tailnet-Zugriff an die
Tailscale-IP binden; keine öffentliche Bindung vorgesehen.
"""
import hmac, html, json, os, re, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import media_register as reg

TOKEN_FILE = os.environ.get("BRIDGE_TOKEN_FILE", "/var/lib/nyxa-media-bridge/owner.token")
TOKEN = open(TOKEN_FILE).read().strip()
assert len(TOKEN) >= 24, "token too short"
CHUNK = 1 << 16

def index():
    return {e["id"]: e for e in reg.load()}  # spätere Version mit gleicher id gibt es nicht (id = Hash)

class H(BaseHTTPRequestHandler):
    server_version = "nyxa-media-bridge/2"

    def log_message(self, fmt, *args):  # Zugriffsprotokoll ohne Query (Token kann in /login stehen)
        sys.stderr.write("%s %s %s\n" % (self.log_date_time_string(), self.command,
                                          urlparse(self.path).path))

    def authed(self):
        a = self.headers.get("Authorization", "")
        if a.startswith("Bearer ") and hmac.compare_digest(a[7:].strip(), TOKEN):
            return True
        m = re.search(r"(?:^|;\s*)nyxa_media=([^;]+)", self.headers.get("Cookie", ""))
        return bool(m) and hmac.compare_digest(m.group(1), TOKEN)

    def send_json(self, code, obj):
        b = json.dumps(obj, indent=1).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(b)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        u = urlparse(self.path)
        p = u.path.rstrip("/") or "/"
        if p == "/healthz":
            return self.send_json(200, {"status": "ready", "service": "nyxa-media", "version": 2})
        if p == "/login":
            t = parse_qs(u.query).get("t", [""])[0]
            if not hmac.compare_digest(t, TOKEN):
                return self.send_error(401)
            nxt = parse_qs(u.query).get("next", ["/v1/media"])[0]
            if not nxt.startswith("/") or nxt.startswith("//"):
                nxt = "/v1/media"
            self.send_response(303)
            self.send_header("Set-Cookie", f"nyxa_media={TOKEN}; HttpOnly; SameSite=Strict; Path=/; Max-Age=2592000")
            self.send_header("Location", nxt)
            self.end_headers()
            return
        if not self.authed():
            return self.send_error(401)
        idx = index()
        if p == "/v1/media":
            return self.send_json(200, {"media": [
                {k: e[k] for k in ("id", "name", "version", "scene", "canon", "sha256", "bytes")} for e in idx.values()]})
        m = re.fullmatch(r"/(v1/media|play)/([0-9a-f]{16})(/file)?", p)
        if not m or m.group(2) not in idx:
            return self.send_error(404)
        e = idx[m.group(2)]
        if m.group(1) == "play":
            return self.play(e)
        if not m.group(3):
            return self.send_json(200, {k: v for k, v in e.items() if k != "path"})
        return self.stream(e)

    def play(self, e):
        t = html.escape(f'{e["name"]} v{e["version"]}')
        b = (f'<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
             f'<title>{t}</title><body style="background:#111;color:#eee;font:14px sans-serif;margin:16px">'
             f'<h3>{t}</h3><video src="/v1/media/{e["id"]}/file" controls playsinline style="max-width:100%"></video>'
             f'<p>sha256 {e["sha256"]}<br>Szene {html.escape(e["scene"])} · Status {html.escape(e["canon"])}'
             f'<br><a style="color:#9cf" href="/v1/media/{e["id"]}/file" download>Download</a></p>').encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(b)

    def stream(self, e):
        path = e["path"]
        try:
            size = os.path.getsize(path)
        except OSError:
            return self.send_error(410, "file missing")
        start, end, code = 0, size - 1, 200
        r = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", "").strip())
        if r and (r.group(1) or r.group(2)):
            if r.group(1):
                start = int(r.group(1)); end = int(r.group(2)) if r.group(2) else size - 1
            else:
                start = max(0, size - int(r.group(2)))
            end = min(end, size - 1)
            if start > end:
                self.send_response(416); self.send_header("Content-Range", f"bytes */{size}"); self.end_headers(); return
            code = 206
        self.send_response(code)
        ctype = "video/mp4" if path.lower().endswith((".mp4", ".m4v")) else "application/octet-stream"
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("ETag", '"' + e["sha256"] + '"')
        self.send_header("Content-Disposition", f'inline; filename="{e["name"]}-v{e["version"]}{os.path.splitext(path)[1]}"')
        if code == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        if self.command == "HEAD":
            return
        with open(path, "rb") as f:
            f.seek(start); left = end - start + 1
            while left > 0:
                b = f.read(min(CHUNK, left))
                if not b:
                    break
                self.wfile.write(b); left -= len(b)

if __name__ == "__main__":
    bind = os.environ.get("BRIDGE_BIND", "127.0.0.1"); port = int(os.environ.get("BRIDGE_PORT", "8446"))
    ThreadingHTTPServer((bind, port), H).serve_forever()
