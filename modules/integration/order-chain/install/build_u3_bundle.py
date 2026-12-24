#!/usr/bin/env python3
"""Update u3: governance-hold classification, admissibility (only real orders), superseding corrections. Built like u2 =
u1 (reproducible verdictDigest, restart of ALL discovered runtime consumers) + experience integration
(nyxa_experience_record, nyxa.experience.recall). Pins = live hashes on Server B 2026-11-30 after the order-chain bundle.
Patches on the host, node-checks, restarts every runtime consumer, auto-rollback of all four files if a service fails.
usage: build_u3_bundle.py <out.sh>"""
import base64, hashlib, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sha = lambda b: hashlib.sha256(b).hexdigest(); b64 = lambda b: base64.b64encode(b).decode()
import subprocess
PIN = {"server": "01bc330e36dc09ab61989eb7a64f0cb85707c1bcc01574b6192820010c77e307",
       "module": sha(subprocess.run(["git", "-C", str(HERE), "show", "504523b:modules/integration/order-chain/orderPassportV1.mjs"], capture_output=True, check=True).stdout)}
patcher = (HERE / "u3_patch.py").read_bytes(); mod = (HERE.parent / "orderPassportV1.mjs").read_bytes(); lib = (HERE / "lib_runtime_consumers.sh").read_text()
B = "/var/lib/nyxa-admin/backup-order-chain-u3"; KNOWN = "nyxa-claude-mcp-bridge-bound.service nyxa-governed-memory-mcp.service nyxa-claude-mcp-bridge.service nyxa-tunnel-client.service"
s = f"""#!/bin/bash
# Order chain u3: reproducible verdictDigest + experience integration (autobiography) + restart of all runtime consumers.
set -u; RT=/opt/nyxa-governed-memory-mcp-runtime; D=$RT/dist; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; BK={B}
F="server.js toolbox/orderPassportV1.js"
{lib}
restart_all() {{ U=$( {{ printf '%s\\n' {KNOWN}; runtime_consumers; }} | sort -u | tr '\\n' ' '); echo "RESTART $U"; systemctl restart $U; sleep 5
  for u in $U; do systemctl is-active --quiet $u || {{ echo "DOWN $u"; return 1; }}; done; }}
put() {{ install -o "$(stat -c %U $D/$2)" -g "$(stat -c %G $D/$2)" -m "$(stat -c %a $D/$2)" "$1" $D/$2; }}
restore() {{ for f in $F; do put $BK/$(echo $f | tr / _) $f; done; restart_all; }}
case "${{1:-}}" in
--apply)
  [ -e "$BK" ] && {{ echo U3_ALREADY_APPLIED; exit 3; }}
  [ "$(sha256sum $D/toolbox/orderPassportV1.js | cut -d' ' -f1)" = "{PIN['module']}" ] || {{ echo U3_MODULE_DRIFT; exit 4; }}
  printf %s '{b64(patcher)}' | base64 -d > $W/p.py; [ "$(sha256sum $W/p.py | cut -d' ' -f1)" = "{sha(patcher)}" ] || exit 10
  printf %s '{b64(mod)}' | base64 -d > $W/m.js; [ "$(sha256sum $W/m.js | cut -d' ' -f1)" = "{sha(mod)}" ] || exit 10
  python3 -I $W/p.py $D $W/out {PIN['server']} || {{ echo U3_INPUT_DRIFT; exit 4; }}
  for f in $W/out/server.js $W/m.js; do node --check $f || {{ echo U3_SYNTAX; exit 5; }}; done
  mkdir -m 700 $BK && for f in $F; do cp -a $D/$f $BK/$(echo $f | tr / _); done
  put $W/out/server.js server.js; put $W/m.js toolbox/orderPassportV1.js
  restart_all || {{ echo U3_ROLLING_BACK; restore; mv $BK $BK.auto-rolled-back-$(date -u +%s); exit 6; }}
  echo U3_APPLIED;;
--verify)
  [ "$(sha256sum $D/toolbox/orderPassportV1.js | cut -d' ' -f1)" = "{sha(mod)}" ] || exit 1
  grep -q 'throw new Error("experience_not_admissible")' $D/server.js && grep -q 'supersedesSeq: supersedes' $D/server.js || exit 1
  for u in {KNOWN} $(runtime_consumers); do systemctl is-active --quiet $u || exit 1; done
  echo "U3_VERIFIED consumers: $(runtime_consumers | tr '\\n' ' ')";;
--rollback) [ -d "$BK" ] || exit 1; restore; mv $BK $BK.rolled-back-$(date -u +%s); echo U3_ROLLED_BACK;;
*) exit 2;;
esac
"""
Path(sys.argv[1]).write_text(s); print("BUNDLE", sha(s.encode()))
