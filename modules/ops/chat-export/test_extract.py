import gzip, json, os, subprocess, sys, tempfile, unittest, zipfile
H = os.path.dirname(os.path.abspath(__file__))
def msg(i, role, parts, parent, t=1.7e9): return {"id": i, "parent": parent, "message": {"id": i, "author": {"role": role}, "create_time": t, "content": {"parts": parts}, "metadata": {}}}
def conv(i, title="Titel ä", extra=()):
    m = {"r": {"id": "r", "parent": None, "message": None}, "a": msg("a", "user", ["Frage [mit] {Klammern} \"und\" ß"], "r"), "b": msg("b", "assistant", ["Antwort"], "a"), "x": msg("x", "assistant", ["verworfen"], "a"),
         "v": msg("v", "user", [{"content_type": "audio_transcription", "text": "gesprochen"}, {"content_type": "image_asset_pointer"}], "b")}
    m.update(extra); return {"id": i, "title": title, "create_time": 1.7e9, "update_time": 1.7e9, "current_node": "v", "mapping": m}
def run(files, *args):
    d = tempfile.mkdtemp(); z = os.path.join(d, "e.zip")
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
        for n, b in files.items(): f.writestr(n, b)
    p = subprocess.run([sys.executable, H + "/extract.py", z, d + "/o", *args], capture_output=True, text=True)
    if not os.path.exists(d + "/o/report.json"): return p, None, []
    return p, json.load(open(d + "/o/report.json")), [json.loads(l) for l in gzip.open(d + "/o/chats.jsonl.gz", "rt", encoding="utf-8")]
class T(unittest.TestCase):
    def test_text_branch_voice_media(self):
        p, r, c = run({"conversations.json": json.dumps([conv("1")]), "bild.png": b"x"})
        self.assertEqual((p.returncode, [m["text"] for m in c[0]["messages"]], c[0]["media"], c[0]["other_branches"]), (0, ['Frage [mit] {Klammern} "und" ß', "Antwort", "gesprochen"], 1, 1))
    def test_split_files_duplicates_and_empty_are_accounted_for(self):
        e = conv("9"); e["mapping"] = {}
        p, r, c = run({"conversations-000.json": json.dumps([conv("1"), e], ensure_ascii=False), "sub/conversations-001.json": json.dumps([conv("1"), conv("2")])})
        self.assertEqual((r["read"], r["written"], r["duplicates"], r["empty"], r["complete"]), (4, 2, 1, ["9"], True))
    def test_large_elements_across_chunks(self):
        big = "äß€" * 900_000
        p, r, c = run({"conversations.json": json.dumps([conv("1", big), conv("2"), conv("3", big)], ensure_ascii=False).encode()})
        self.assertEqual(([x["id"] for x in c], c[2]["title"] == big), (["1", "2", "3"], True))
    def test_truncated_file_is_reported_not_hidden(self):
        p, r, c = run({"conversations.json": json.dumps([conv("1"), conv("2")])[:-40]})
        self.assertEqual((p.returncode, r["complete"], len(c)), (1, False, 1))
    def test_remote_ranges_fetch_only_what_is_needed(self):
        import http.server, threading
        d = tempfile.mkdtemp(); z = d + "/e.zip"
        with zipfile.ZipFile(z, "w") as f: f.writestr("a.bin", os.urandom(40 << 20)); f.writestr("conversations.json", json.dumps([conv("1"), conv("2")])); f.writestr("z.bin", os.urandom(30 << 20))
        data = open(z, "rb").read()
        class S(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self):
                if "gone" in self.path: self.send_error(403); return
                a, b = map(int, self.headers["Range"][6:].split("-")); p = data[a:b + 1]
                self.send_response(206 if "norange" not in self.path else 200); self.send_header("Content-Range", f"bytes {a}-{a + len(p) - 1}/{len(data)}"); self.send_header("Content-Length", str(len(p))); self.end_headers(); self.wfile.write(p)
        s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), S); threading.Thread(target=s.serve_forever, daemon=True).start()
        def go(path):
            open(d + "/u", "w").write(f"http://127.0.0.1:{s.server_port}/{path}?sig=geheim"); return subprocess.run([sys.executable, H + "/extract.py", "-", d + "/o", "--url-file", d + "/u"], capture_output=True, text=True)
        p = go("ok"); r = json.load(open(d + "/o/report.json"))
        self.assertEqual((p.returncode, r["written"]), (0, 2)); self.assertLess(r["remote"]["fetched"], len(data) // 2)
        for x, why in (("gone", "http_403"), ("norange", "server_has_no_ranges")):
            p = go(x); self.assertNotEqual(p.returncode, 0); self.assertIn(why, p.stderr); self.assertNotIn("geheim", p.stdout + p.stderr)
        s.shutdown()
    def test_wrong_zip(self): self.assertNotEqual(run({"a.txt": "x"})[0].returncode, 0)
if __name__ == "__main__": unittest.main()
