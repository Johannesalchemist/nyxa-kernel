#!/usr/bin/env python3
"""Admin bundle #2: runtime wiring for digitalleria.article.* (argument allow-list for the read capabilities, stage policy + dispatch,
stage governedAction). Pins are read live by this builder on Server B; the bundle refuses on any drift and can roll back.
usage (as jo on Server B, from the pinned kernel checkout): build_wiring_bundle.py <out.sh>"""
import base64, hashlib, subprocess, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent; RT = "/opt/nyxa-governed-memory-mcp-runtime"; DIST = f"{RT}/dist"
FILES = ["server.js"]
sha = lambda b: hashlib.sha256(b).hexdigest()
ins = [sha(Path(DIST, f).read_bytes()) for f in FILES]
tmp = tempfile.mkdtemp(); outs = subprocess.run([sys.executable, "-I", str(HERE / "runtime_wiring_patch2.py"), DIST, tmp, *ins], capture_output=True, text=True, check=True).stdout.split("\n")
outs = [l.split()[1] for l in outs if l.strip()]
for f in FILES: subprocess.run(["node", "--check", str(Path(tmp) / f.replace("/", "__"))], check=True)
mod = (HERE.parent / "nyxa" / "digitalleriaPublishingV1.js").read_bytes(); patcher = (HERE / "runtime_wiring_patch2.py").read_bytes()
B = "/var/lib/nyxa-admin/backup-publishing-wiring2"
s = f"""#!/bin/bash
# Digitalleria publishing: runtime wiring #2, server-trusted stage effect radius (admin bundle; passkey on this exact SHA). Reversible.
set -u; D={DIST}; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; BK={B}
case "${{1:-}}" in
--apply)
  [ -e "$BK" ] && {{ echo WIRE2_ALREADY_APPLIED; exit 3; }}
  printf %s '{base64.b64encode(patcher).decode()}' | base64 -d > $W/p.py; [ "$(sha256sum $W/p.py | cut -d' ' -f1)" = "{sha(patcher)}" ] || exit 10
  printf %s '{base64.b64encode(mod).decode()}' | base64 -d > $W/m.js; [ "$(sha256sum $W/m.js | cut -d' ' -f1)" = "{sha(mod)}" ] || exit 10
  python3 -I $W/p.py $D $W/out {' '.join(ins)} > $W/h || {{ echo WIRE2_INPUT_DRIFT; exit 4; }}
  [ "$(cut -d' ' -f2 $W/h | tr '\\n' ' ')" = "{' '.join(outs)} " ] || {{ echo WIRE2_OUTPUT_MISMATCH; exit 5; }}
  mkdir -m 700 $BK && cp -a $D/server.js $D/toolbox/digitalleriaPublishingV1.js $BK/
  for f in {' '.join(FILES)}; do install -o "$(stat -c %U $D/$f)" -g "$(stat -c %G $D/$f)" -m "$(stat -c %a $D/$f)" $W/out/$(echo $f | tr / _ | sed 's/_/__/') $D/$f; done
  install -o root -g nyxamcp -m 0644 $W/m.js $D/toolbox/digitalleriaPublishingV1.js
  systemctl restart nyxa-claude-mcp-bridge-bound.service nyxa-governed-memory-mcp.service; sleep 4; echo WIRE2_APPLIED;;
--verify)
  for u in nyxa-claude-mcp-bridge-bound.service nyxa-governed-memory-mcp.service; do systemctl is-active --quiet $u || exit 1; done
  [ "$(sha256sum $D/server.js | cut -d' ' -f1 | tr '\\n' ' ')" = "{' '.join(outs)} " ] || exit 1
  grep -q "export function assessStageRadius" $D/toolbox/digitalleriaPublishingV1.js || exit 1; echo WIRE2_VERIFIED;;
--rollback)
  [ -d "$BK" ] || exit 1; install -m 0644 -o root -g nyxamcp $BK/digitalleriaPublishingV1.js $D/toolbox/digitalleriaPublishingV1.js
  cp -a $BK/server.js $D/server.js
  systemctl restart nyxa-claude-mcp-bridge-bound.service nyxa-governed-memory-mcp.service; mv $BK $BK.rolled-back-$(date -u +%s); echo WIRE2_ROLLED_BACK;;
*) exit 2;;
esac
"""
Path(sys.argv[1]).write_text(s); print("IN", ins); print("OUT", outs); print("BUNDLE", sha(s.encode()))
