#!/usr/bin/env python3
"""Reads the conversations of a ChatGPT data export straight from the ZIP: nothing is unpacked, standard library only.
A local file needs no network. With --url-file the ZIP stays where it is: only the needed byte ranges are fetched (https).

  python3 extract.py export.zip out/ [--from-date 2025-01-01]

Writes out/chats.jsonl.gz (one conversation per line, text only), out/index.csv and out/report.json.
Every conversation the ZIP holds is either in the output or named in the report: nothing is dropped silently.
Only the visible branch (current_node back to the root) is kept; the number of messages on other branches is counted."""
import argparse, csv, gzip, io, json, os, re, sys, urllib.error, urllib.request, zipfile
from datetime import datetime, timezone

NAME = re.compile(r"(^|/)conversations(-\d+)?\.json$")
CHUNK = 1 << 20

class Remote(io.RawIOBase):
    """Seekable view of a remote file through HTTP range requests. The URL is a secret: it never appears in output or errors."""
    def __init__(self, url, block=8 << 20):
        if not url.startswith(("https://", "http://127.0.0.1:")): raise ValueError("https_only")
        self.url, self.block, self.pos, self.cache, self.fetched = url, block, 0, (-1, b""), 0
        _, h = self._get(0, 0); m = re.fullmatch(r"bytes 0-0/(\d+)", h or "")
        if not m: raise ValueError("server_has_no_ranges")
        self.size = int(m[1])
    def _get(self, a, b):
        try:
            with urllib.request.urlopen(urllib.request.Request(self.url, headers={"Range": f"bytes={a}-{b}"}), timeout=60) as r:
                if r.status != 206: raise ValueError("server_has_no_ranges")
                d = r.read(); self.fetched += len(d); return d, r.headers.get("Content-Range")
        except urllib.error.HTTPError as e: raise ValueError(f"http_{e.code}") from None
        except urllib.error.URLError: raise ValueError("connection_failed") from None
    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.pos
    def seek(self, o, w=0): self.pos = max(0, o + (0 if w == 0 else self.pos if w == 1 else self.size)); return self.pos
    def readinto(self, buf):
        if self.pos >= self.size: return 0
        n = self.pos // self.block
        if self.cache[0] != n: a = n * self.block; self.cache = (n, self._get(a, min(a + self.block, self.size) - 1)[0])
        o = self.pos - n * self.block; d = self.cache[1][o:o + len(buf)]
        if not d: raise ValueError("short_range")
        buf[:len(d)] = d; self.pos += len(d); return len(d)

def objects(f):
    """Yields the elements of a top-level JSON array one by one, so that a file of several GB needs little memory."""
    import codecs
    dec, js = codecs.getincrementaldecoder("utf-8-sig")(), json.JSONDecoder()
    buf, pos, started, need = "", 0, False, 0
    while True:
        raw = f.read(CHUNK); buf = buf[pos:] + dec.decode(raw, not raw); pos = 0
        if raw and len(buf) < need: continue
        while True:
            while pos < len(buf) and buf[pos] in " \r\n\t,": pos += 1
            if pos == len(buf): break
            if not started:
                if buf[pos] != "[": raise ValueError("not_an_array")
                started = True; pos += 1; continue
            if buf[pos] == "]": return
            try: o, pos = js.raw_decode(buf, pos)
            except json.JSONDecodeError:
                need = 2 * (len(buf) - pos); break   # incomplete element: read on, in doubling steps
            need = 0; yield o
        if not raw: raise ValueError("truncated")

def text_of(m):
    c = m.get("content") or {}; out, media = [], 0
    for p in c.get("parts") or ([c["text"]] if isinstance(c.get("text"), str) else []):
        if isinstance(p, str): out.append(p)
        elif isinstance(p, dict):
            if isinstance(p.get("text"), str): out.append(p["text"])   # voice transcripts
            else: media += 1
    return "\n".join(x for x in out if x.strip()), media

def iso(t): return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if isinstance(t, (int, float)) else None

def convert(c):
    mp = c.get("mapping") or {}; path, seen, n = [], set(), c.get("current_node")
    while n in mp and n not in seen: seen.add(n); path.append(n); n = mp[n].get("parent")
    if not path: path = sorted(mp, key=lambda k: ((mp[k].get("message") or {}).get("create_time") or 0))
    msgs, media = [], 0
    for k in reversed(path):
        m = mp[k].get("message")
        if not m or (m.get("author") or {}).get("role") not in ("user", "assistant"): continue
        t, x = text_of(m); media += x
        if t: msgs.append({"id": m.get("id") or k, "role": m["author"]["role"], "at": iso(m.get("create_time")), "model": (m.get("metadata") or {}).get("model_slug"), "text": t})
    other = sum(1 for k in mp if k not in set(path) and ((mp[k].get("message") or {}).get("author") or {}).get("role") in ("user", "assistant"))
    return {"id": c.get("conversation_id") or c.get("id"), "title": c.get("title") or "", "created": iso(c.get("create_time")), "updated": iso(c.get("update_time")),
            "project": c.get("gizmo_id") or c.get("conversation_template_id"), "messages": msgs, "media": media, "other_branches": other}

def main(argv=None):
    a = argparse.ArgumentParser(); a.add_argument("zip", help="path of the ZIP, or - with --url-file"); a.add_argument("out"); a.add_argument("--url-file", help="file (mode 600) that holds the download address"); a.add_argument("--from-date", default="")
    a = a.parse_args(argv); os.makedirs(a.out, exist_ok=True)
    rep = {"files": {}, "read": 0, "written": 0, "empty": [], "too_old": 0, "duplicates": 0, "errors": [], "messages": 0, "characters": 0, "media": 0, "other_branches": 0}
    seen = set()
    src = Remote(open(a.url_file).read().strip()) if a.url_file else a.zip
    with zipfile.ZipFile(io.BufferedReader(src, 1 << 16) if a.url_file else src) as z, gzip.open(os.path.join(a.out, "chats.jsonl.gz"), "wt", encoding="utf-8") as g, open(os.path.join(a.out, "index.csv"), "w", newline="", encoding="utf-8") as ix:
        w = csv.writer(ix); w.writerow(["id", "created", "updated", "messages", "characters", "media", "project", "title"])
        names = sorted(i.filename for i in z.infolist() if NAME.search(i.filename))
        if not names: sys.exit("no_conversations_json_in_zip")
        for name in names:
            n = 0
            try:
                with z.open(name) as f:
                    for c in objects(f):
                        n += 1; rep["read"] += 1
                        try: r = convert(c)
                        except Exception as e: rep["errors"].append([name, str(c.get("id") if isinstance(c, dict) else n), type(e).__name__]); continue
                        if r["id"] in seen: rep["duplicates"] += 1; continue
                        seen.add(r["id"])
                        if a.from_date and (r["updated"] or "9") < a.from_date: rep["too_old"] += 1; continue
                        if not r["messages"]: rep["empty"].append(r["id"]); continue
                        ch = sum(len(m["text"]) for m in r["messages"])
                        g.write(json.dumps(r, ensure_ascii=False) + "\n"); w.writerow([r["id"], r["created"], r["updated"], len(r["messages"]), ch, r["media"], r["project"] or "", r["title"]])
                        rep["written"] += 1; rep["messages"] += len(r["messages"]); rep["characters"] += ch; rep["media"] += r["media"]; rep["other_branches"] += r["other_branches"]
            except (ValueError, zipfile.BadZipFile, EOFError) as e: rep["errors"].append([name, "file", str(e)[:200]])
            rep["files"][name] = n
    if a.url_file: rep["remote"] = {"size": src.size, "fetched": src.fetched}
    rep["complete"] = not rep["errors"] and rep["read"] == rep["written"] + len(rep["empty"]) + rep["too_old"] + rep["duplicates"]
    json.dump(rep, open(os.path.join(a.out, "report.json"), "w"), indent=1)
    print(json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in rep.items()})); return 0 if rep["complete"] else 1

if __name__ == "__main__": sys.exit(main())
