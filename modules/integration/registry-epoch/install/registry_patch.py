#!/usr/bin/env python3
"""toolbox.list gets `registry` (epoch + capability/component versions) and toolbox_version 1.2.0. server.js only, input-hash pinned.
usage: registry_patch.py <dist-dir> <out-dir> <sha-server>"""
import hashlib, sys
from pathlib import Path
OLD = ('                    if (name === "toolbox.list")\n'
       '                        return { policy_decision: "ALLOWED", capability_class: "I0", data: { toolbox_version: "1.1.0", capabilities: toolbox.list() } };\n')
NEW = ('                    if (name === "toolbox.list") {\n'
       '                        const capabilities = toolbox.list();\n'
       '                        let registry;\n'
       '                        try { registry = (await import("./toolbox/registryEpochV1.js")).registryManifest(capabilities); } catch { registry = { error: "manifest_module_unavailable" }; }\n'
       '                        return { policy_decision: "ALLOWED", capability_class: "I0", data: { toolbox_version: "1.2.0", capabilities, registry } };\n'
       '                    }\n')
if __name__ == "__main__":
    dist, out, want = sys.argv[1:4]
    if Path(out).resolve() == Path(dist).resolve(): raise SystemExit("REGISTRY_PATCH_REFUSED: out == dist")
    b = (Path(dist) / "server.js").read_bytes()
    if hashlib.sha256(b).hexdigest() != want: raise SystemExit("REGISTRY_PATCH_REFUSED: input hash")
    t = b.decode("utf-8")
    if t.count(OLD) != 1: raise SystemExit("REGISTRY_PATCH_REFUSED: anchor")
    n = t.replace(OLD, NEW)
    if len(n) - len(t) != len(NEW) - len(OLD): raise SystemExit("REGISTRY_PATCH_REFUSED: unexpected diff")
    Path(out).mkdir(parents=True, exist_ok=True); data = n.encode("utf-8"); (Path(out) / "server.js").write_bytes(data); print("server.js", hashlib.sha256(data).hexdigest())
