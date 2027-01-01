#!/usr/bin/env python3
"""Canonical, versioned test vector for one subject at one commit (ADR-0006, Codex m-9f0fb23c HIGH 1).
Every hashed byte comes from `git show <commit>:<path>` with replacement refs disabled; the output is canonical JSON
(sorted keys, no whitespace variance), so the same spec+commit always yields the same vector sha256.
usage: build_test_vector.py <repo> <subject> <commit> <out.json>   -> prints the vector sha256"""
import hashlib, json, os, re, subprocess, sys
repo, subject, commit, out = sys.argv[1:5]
assert re.fullmatch(r"[0-9a-f]{40}", commit), "commit must be a full sha"
assert re.fullmatch(r"[A-Za-z0-9._-]{1,64}", subject), "subject outside the closed alphabet"
env = {**os.environ, "GIT_NO_REPLACE_OBJECTS": "1"}
git = lambda *a: subprocess.run(["git", "--no-replace-objects", "-C", repo, *a], check=True, capture_output=True, env=env).stdout
assert git("rev-parse", "--verify", f"{commit}^{{commit}}").decode().strip() == commit, "commit not in repo"
spec = json.loads(git("show", f"{commit}:research/shared-exec/vector-specs.json"))["subjects"][subject]   # spec of THAT commit
sha = lambda b: hashlib.sha256(b).hexdigest()
at = lambda p: git("show", f"{commit}:{p}")
deployed = [[p, sha(at(src))] for p, src in sorted(spec["deployed"].items())]
v = {"schema": "nyxa-shared-test-vector-v1", "subject": subject, "version": spec["version"], "commit": commit,
     "tree": git("rev-parse", f"{commit}^{{tree}}").decode().strip(), "command": spec["command"], "requires": spec["requires"],
     "files_sha256": {p: sha(at(p)) for p in sorted(spec["files"])}, "expected": spec["expected"],
     "deployed": deployed, "deploy_manifest_sha256": sha("".join(f"{h}  {p}\n" for p, h in deployed).encode())}
b = json.dumps(v, sort_keys=True, separators=(",", ":")).encode()
open(out, "wb").write(b); print(sha(b))
