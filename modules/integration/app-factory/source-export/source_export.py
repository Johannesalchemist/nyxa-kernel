#!/usr/bin/env python3
"""NYXA App Factory - commit-bound source export (Server B, read-only).

Replaces base64 bundles in build requests. The Android adapter on Server A asks for exactly one commit of one
allowlisted project and receives a git bundle that contains only that commit's history under refs/heads/export.

Authorization (no shared secret anywhere):
  - listens only on the tailnet address of Server B;
  - accepts only peers listed in AUTHORIZED_PEERS (Tailscale addresses are bound to WireGuard device keys);
  - serves only projects in PROJECTS and only commits reachable from an allowlisted branch pattern;
  - read-only: the source repository is never written (export happens in a temporary bare repository).

  GET /health                         liveness
  GET /bundle/<project>/<40-hex>      application/x-git-bundle, headers X-Commit, X-Bundle-SHA256
Every request is logged as one JSON line (peer, project, commit, decision, sha256).
"""
import fnmatch, hashlib, http.server, json, os, re, subprocess, tempfile, time

CONF = json.load(open(os.environ.get("SE_CONFIG", os.path.join(os.path.dirname(os.path.abspath(__file__)), "projects.json"))))
BIND = (CONF.get("bind", "100.116.58.45"), int(CONF.get("port", 7102)))
PEERS = set(CONF["authorized_peers"])
PROJECTS = CONF["projects"]          # name -> {"repo": path, "branches": ["claude/*", "main"]}
LOG = CONF.get("log", os.path.expanduser("~/.nyxa-source-export.log"))
GENV = {"PATH": "/usr/bin:/bin", "HOME": "/tmp", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "GIT_NO_REPLACE_OBJECTS": "1"}


def git(*a, cwd=None, timeout=60):
    p = subprocess.run(["git", *a], cwd=cwd, env=GENV, capture_output=True, timeout=timeout)
    return p.returncode, p.stdout


def authorized_commit(repo, commit, patterns):
    rc, out = git("-C", repo, "for-each-ref", "--format=%(refname:short)", "refs/heads/")
    if rc: return None
    for br in out.decode().split():
        if any(fnmatch.fnmatchcase(br, p) for p in patterns):
            if git("-C", repo, "merge-base", "--is-ancestor", commit, br)[0] == 0: return br
    return None


def export(repo, commit):
    with tempfile.TemporaryDirectory(prefix="se-") as d:
        bare = d + "/x.git"
        for args in (("init", "-q", "--bare", bare), ("-C", bare, "fetch", "-q", "--no-tags", repo, f"{commit}:refs/heads/export")):
            rc, _ = git(*args, timeout=120)
            if rc: raise RuntimeError("export failed")
        rc, _ = git("-C", bare, "bundle", "create", "-q", d + "/out.bundle", "refs/heads/export", timeout=120)
        if rc: raise RuntimeError("bundle failed")
        return open(d + "/out.bundle", "rb").read()


def log(rec):
    rec["at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with open(LOG, "a") as f: f.write(json.dumps(rec) + "\n")


class H(http.server.BaseHTTPRequestHandler):
    def j(self, n, o):
        b = json.dumps(o).encode(); self.send_response(n); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        peer = self.client_address[0]
        if self.path == "/health": return self.j(200, {"ok": True, "service": "nyxa-source-export", "scope": "liveness_only"})
        m = re.fullmatch(r"/bundle/([A-Za-z0-9._-]{1,60})/([0-9a-f]{40})", self.path)
        rec = {"peer": peer, "path": self.path[:200]}
        if not m: log({**rec, "decision": "not_found"}); return self.j(404, {"error": "not found"})
        project, commit = m.groups(); rec.update(project=project, commit=commit)
        if peer not in PEERS: log({**rec, "decision": "deny_peer"}); return self.j(403, {"error": "peer not authorized"})
        p = PROJECTS.get(project)
        if not p: log({**rec, "decision": "deny_project"}); return self.j(403, {"error": "project not allowlisted"})
        br = authorized_commit(p["repo"], commit, p["branches"])
        if not br: log({**rec, "decision": "deny_commit"}); return self.j(403, {"error": "commit not on an allowlisted branch"})
        try: data = export(p["repo"], commit)
        except Exception as e: log({**rec, "decision": "error", "error": str(e)}); return self.j(500, {"error": "export failed"})
        sha = hashlib.sha256(data).hexdigest(); log({**rec, "decision": "allow", "branch": br, "sha256": sha, "bytes": len(data)})
        self.send_response(200); self.send_header("Content-Type", "application/x-git-bundle")
        self.send_header("Content-Length", str(len(data))); self.send_header("X-Commit", commit)
        self.send_header("X-Bundle-SHA256", sha); self.send_header("X-Source-Branch", br); self.end_headers(); self.wfile.write(data)

    def log_message(self, *a): pass


if __name__ == "__main__":
    http.server.ThreadingHTTPServer(BIND, H).serve_forever()
