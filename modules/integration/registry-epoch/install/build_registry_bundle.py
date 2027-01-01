#!/usr/bin/env python3
"""WP5 registry epoch bundle (one passkey): registryEpochV1 module + server.js toolbox.list patch (pinned to the live hash after the
cooperation bundle), restart of all runtime consumers (own executor unit excluded), checked rollback. usage: build_registry_bundle.py <out.sh>"""
import base64, hashlib, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]
sha = lambda b: hashlib.sha256(b).hexdigest(); b64 = lambda b: base64.b64encode(b).decode()
PIN_SERVER = "f49d257fdba4df4303b438d029ff1f536853ff809a2306e4d7ce13fbd84b734a"
patcher = (HERE / "registry_patch.py").read_bytes(); mod = (HERE.parent / "registryEpochV1.mjs").read_bytes()
lib = (ROOT / "integration/order-chain/install/lib_runtime_consumers.sh").read_text()
KNOWN = "nyxa-claude-mcp-bridge-bound.service nyxa-governed-memory-mcp.service nyxa-claude-mcp-bridge.service nyxa-tunnel-client.service"
s = f"""#!/bin/bash
# WP5: registry epoch + capability/component versions in toolbox.list. Reversible.
set -u; RT=/opt/nyxa-governed-memory-mcp-runtime; D=$RT/dist; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; BK=/var/lib/nyxa-admin/backup-registry-epoch
die() {{ echo "REGISTRY_ABORT $*"; exit 7; }}
{lib}
SELF=$(sed -n 's#^0::.*/\\([^/]*\\.service\\)$#\\1#p' /proc/self/cgroup)
units() {{ {{ printf '%s\\n' {KNOWN}; runtime_consumers; }} | sort -u | grep -vx -- "${{SELF:-none}}" | while read -r u; do systemctl cat "$u" >/dev/null 2>&1 && echo "$u"; done; }}
restart_all() {{ U=$(units | tr '\\n' ' '); echo "RESTART $U"; systemctl restart $U || return 1; sleep 5; for u in $U; do systemctl is-active --quiet $u || {{ echo "DOWN $u"; return 1; }}; done; }}
restore() {{ install -o "$(stat -c %U $BK/server.js)" -g "$(stat -c %G $BK/server.js)" -m "$(stat -c %a $BK/server.js)" $BK/server.js $D/server.js && rm -f $D/toolbox/registryEpochV1.js && restart_all; }}
case "${{1:-}}" in
--apply)
  [ -e "$BK" ] && {{ echo REGISTRY_ALREADY_APPLIED; exit 3; }}
  printf %s '{b64(patcher)}' | base64 -d > $W/p.py; [ "$(sha256sum $W/p.py | cut -d' ' -f1)" = "{sha(patcher)}" ] || exit 10
  printf %s '{b64(mod)}' | base64 -d > $W/m.js; [ "$(sha256sum $W/m.js | cut -d' ' -f1)" = "{sha(mod)}" ] || exit 10
  python3 -I $W/p.py $D $W/out {PIN_SERVER} > $W/hashes || {{ echo REGISTRY_INPUT_DRIFT; exit 4; }}
  node --check $W/out/server.js && node --check $W/m.js || exit 5
  mkdir -m 700 $BK && cp -a $D/server.js $BK/ && cp $W/hashes $BK/expected-hashes || die backup
  {{ install -o "$(stat -c %U $D/server.js)" -g "$(stat -c %G $D/server.js)" -m "$(stat -c %a $D/server.js)" $W/out/server.js $D/server.js && install -o root -g nyxamcp -m 0644 $W/m.js $D/toolbox/registryEpochV1.js; }} || {{ restore; die "install (restored)"; }}
  restart_all || {{ echo REGISTRY_ROLLING_BACK; if restore; then mv $BK $BK.auto-rolled-back-$(date -u +%s); exit 6; else echo REGISTRY_ROLLBACK_FAILED; exit 8; fi; }}
  echo REGISTRY_APPLIED;;
--verify)
  [ "$(sha256sum $D/server.js | cut -d' ' -f1)" = "$(awk '$1=="server.js"{{print $2}}' $BK/expected-hashes)" ] && [ "$(sha256sum $D/toolbox/registryEpochV1.js | cut -d' ' -f1)" = "{sha(mod)}" ] || exit 1
  for u in $(units); do systemctl is-active --quiet $u || exit 1; done; echo REGISTRY_VERIFIED;;
--rollback) [ -d "$BK" ] || exit 1; if restore; then mv $BK $BK.rolled-back-$(date -u +%s); echo REGISTRY_ROLLED_BACK; else echo REGISTRY_ROLLBACK_FAILED; exit 8; fi;;
*) exit 2;;
esac
"""
Path(sys.argv[1]).write_text(s); print("BUNDLE", sha(s.encode()))
