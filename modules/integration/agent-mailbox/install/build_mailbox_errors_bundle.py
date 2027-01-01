#!/usr/bin/env python3
"""Mailbox error surfacing bundle: server.js patch (pinned to live d54318b6), restart of all runtime consumers (own executor unit
excluded), checked rollback. usage: build_mailbox_errors_bundle.py <out.sh>"""
import base64, hashlib, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]
sha = lambda b: hashlib.sha256(b).hexdigest(); b64 = lambda b: base64.b64encode(b).decode()
PIN = "d54318b652dcab64578d1890fba79cff44fa95ac2c401e415b96471030fed092"
patcher = (HERE / "mailbox_errors_patch.py").read_bytes()
lib = (ROOT / "integration/order-chain/install/lib_runtime_consumers.sh").read_text()
KNOWN = "nyxa-claude-mcp-bridge-bound.service nyxa-governed-memory-mcp.service nyxa-claude-mcp-bridge.service nyxa-tunnel-client.service"
s = f"""#!/bin/bash
# Mailbox rejection codes surfaced as ConnectorError (no more generic internal_error). Reversible.
set -u; RT=/opt/nyxa-governed-memory-mcp-runtime; D=$RT/dist; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; BK=/var/lib/nyxa-admin/backup-mailbox-errors
die() {{ echo "MBERR_ABORT $*"; exit 7; }}
{lib}
SELF=$(sed -n 's#^0::.*/\\([^/]*\\.service\\)$#\\1#p' /proc/self/cgroup)
units() {{ {{ printf '%s\\n' {KNOWN}; runtime_consumers; }} | sort -u | grep -vx -- "${{SELF:-none}}" | while read -r u; do systemctl cat "$u" >/dev/null 2>&1 && echo "$u"; done; }}
restart_all() {{ U=$(units | tr '\\n' ' '); echo "RESTART $U"; systemctl restart $U || return 1; sleep 5; for u in $U; do systemctl is-active --quiet $u || {{ echo "DOWN $u"; return 1; }}; done; }}
restore() {{ install -o "$(stat -c %U $BK/server.js)" -g "$(stat -c %G $BK/server.js)" -m "$(stat -c %a $BK/server.js)" $BK/server.js $D/server.js && restart_all; }}
case "${{1:-}}" in
--apply)
  [ -e "$BK" ] && {{ echo MBERR_ALREADY_APPLIED; exit 3; }}
  printf %s '{b64(patcher)}' | base64 -d > $W/p.py; [ "$(sha256sum $W/p.py | cut -d' ' -f1)" = "{sha(patcher)}" ] || exit 10
  python3 -I $W/p.py $D/server.js $W/server.js {PIN} > $W/hashes || {{ echo MBERR_INPUT_DRIFT; exit 4; }}
  node --check $W/server.js || exit 5
  mkdir -m 700 $BK && cp -a $D/server.js $BK/ && cp $W/hashes $BK/expected-hashes || die backup
  install -o "$(stat -c %U $D/server.js)" -g "$(stat -c %G $D/server.js)" -m "$(stat -c %a $D/server.js)" $W/server.js $D/server.js || {{ restore; die "install (restored)"; }}
  restart_all || {{ echo MBERR_ROLLING_BACK; if restore; then mv $BK $BK.auto-rolled-back-$(date -u +%s); exit 6; else echo MBERR_ROLLBACK_FAILED; exit 8; fi; }}
  echo MBERR_APPLIED;;
--verify)
  [ "$(sha256sum $D/server.js | cut -d' ' -f1)" = "$(awk '$1=="server.js"{{print $2}}' $BK/expected-hashes)" ] || exit 1
  for u in $(units); do systemctl is-active --quiet $u || exit 1; done; echo MBERR_VERIFIED;;
--rollback) [ -d "$BK" ] || exit 1; if restore; then mv $BK $BK.rolled-back-$(date -u +%s); echo MBERR_ROLLED_BACK; else echo MBERR_ROLLBACK_FAILED; exit 8; fi;;
*) exit 2;;
esac
"""
Path(sys.argv[1]).write_text(s); print("BUNDLE", sha(s.encode()))
