#!/usr/bin/env python3
"""Order chain update bundle: ships orderPassportV1 with the reproducible verdictDigest and restarts EVERY runtime consumer
discovered at apply time (WP5: lib_runtime_consumers.sh) plus the known MCP services. Pins the live module (commit e4f6bf5).
usage: build_update_bundle.py <out.sh>"""
import base64, hashlib, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sha = lambda b: hashlib.sha256(b).hexdigest(); b64 = lambda b: base64.b64encode(b).decode()
old = subprocess.run(["git", "-C", str(HERE), "show", "e4f6bf5:modules/integration/order-chain/orderPassportV1.mjs"], capture_output=True, check=True).stdout
new = (HERE.parent / "orderPassportV1.mjs").read_bytes(); lib = (HERE / "lib_runtime_consumers.sh").read_text()
B = "/var/lib/nyxa-admin/backup-order-chain-u1"; KNOWN = "nyxa-claude-mcp-bridge-bound.service nyxa-governed-memory-mcp.service nyxa-claude-mcp-bridge.service nyxa-tunnel-client.service"
s = f"""#!/bin/bash
# Order chain update u1: reproducible verdictDigest in nyxa.order.passport; restarts all discovered runtime consumers.
set -u; RT=/opt/nyxa-governed-memory-mcp-runtime; M=$RT/dist/toolbox/orderPassportV1.js; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; BK={B}
{lib}
restart_all() {{ U=$( {{ printf '%s\\n' {KNOWN}; runtime_consumers; }} | sort -u | tr '\\n' ' '); echo "RESTART $U"; systemctl restart $U; sleep 5
  for u in $U; do systemctl is-active --quiet $u || {{ echo "DOWN $u"; return 1; }}; done; }}
case "${{1:-}}" in
--apply)
  [ -e "$BK" ] && {{ echo U1_ALREADY_APPLIED; exit 3; }}
  [ "$(sha256sum $M | cut -d' ' -f1)" = "{sha(old)}" ] || {{ echo U1_INPUT_DRIFT; exit 4; }}
  printf %s '{b64(new)}' | base64 -d > $W/m.js; [ "$(sha256sum $W/m.js | cut -d' ' -f1)" = "{sha(new)}" ] || exit 10
  node --check $W/m.js || exit 5
  mkdir -m 700 $BK && cp -a $M $BK/ && install -o root -g nyxamcp -m 0644 $W/m.js $M
  restart_all || {{ echo U1_ROLLING_BACK; install -o root -g nyxamcp -m 0644 $BK/orderPassportV1.js $M; restart_all; mv $BK $BK.auto-rolled-back-$(date -u +%s); exit 6; }}
  echo U1_APPLIED;;
--verify)
  [ "$(sha256sum $M | cut -d' ' -f1)" = "{sha(new)}" ] || exit 1
  for u in {KNOWN} $(runtime_consumers); do systemctl is-active --quiet $u || exit 1; done
  echo "U1_VERIFIED consumers: $(runtime_consumers | tr '\\n' ' ')";;
--rollback) [ -d "$BK" ] || exit 1; install -o root -g nyxamcp -m 0644 $BK/orderPassportV1.js $M; restart_all; mv $BK $BK.rolled-back-$(date -u +%s); echo U1_ROLLED_BACK;;
*) exit 2;;
esac
"""
Path(sys.argv[1]).write_text(s); print("BUNDLE", sha(s.encode()))
