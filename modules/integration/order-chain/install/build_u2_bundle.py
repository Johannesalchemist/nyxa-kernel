#!/usr/bin/env python3
"""Update u2 = u1 (reproducible verdictDigest, restart of ALL discovered runtime consumers) + experience integration
(nyxa_experience_record, nyxa.experience.recall). Pins = live hashes on Server B 2026-11-30 after the order-chain bundle.
Patches on the host, node-checks, restarts every runtime consumer, auto-rollback of all four files if a service fails.
usage: build_u2_bundle.py <out.sh>"""
import base64, hashlib, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sha = lambda b: hashlib.sha256(b).hexdigest(); b64 = lambda b: base64.b64encode(b).decode()
PIN = {"server": "5192f48491ae44747706211a7f42ebd956ba09324de97dcf3ac839fd4b0b03f3", "registry": "f9348b3a4b091321feca3d074f3c71fdeb439240d8966963938c5056d71c5f71",
       "policy": "f135eed019090440e595b6f1f2bd92b41eb7f677e6f92d571d4b256f5d6e550c", "module": "bc7d1389affc8cbe6577724c899652db25080f5d8d613809f9784d45adbb44bc"}
patcher = (HERE / "experience_patch.py").read_bytes(); mod = (HERE.parent / "orderPassportV1.mjs").read_bytes(); lib = (HERE / "lib_runtime_consumers.sh").read_text()
B = "/var/lib/nyxa-admin/backup-order-chain-u2"; KNOWN = "nyxa-claude-mcp-bridge-bound.service nyxa-governed-memory-mcp.service nyxa-claude-mcp-bridge.service nyxa-tunnel-client.service"
s = f"""#!/bin/bash
# Order chain u2: reproducible verdictDigest + experience integration (autobiography) + restart of all runtime consumers.
set -u; RT=/opt/nyxa-governed-memory-mcp-runtime; D=$RT/dist; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; BK={B}
F="server.js toolbox/registry.js policy/toolPolicy.js toolbox/orderPassportV1.js"
{lib}
restart_all() {{ U=$( {{ printf '%s\\n' {KNOWN}; runtime_consumers; }} | sort -u | tr '\\n' ' '); echo "RESTART $U"; systemctl restart $U; sleep 5
  for u in $U; do systemctl is-active --quiet $u || {{ echo "DOWN $u"; return 1; }}; done; }}
put() {{ install -o "$(stat -c %U $D/$2)" -g "$(stat -c %G $D/$2)" -m "$(stat -c %a $D/$2)" "$1" $D/$2; }}
restore() {{ for f in $F; do put $BK/$(echo $f | tr / _) $f; done; restart_all; }}
case "${{1:-}}" in
--apply)
  [ -e "$BK" ] && {{ echo U2_ALREADY_APPLIED; exit 3; }}
  [ "$(sha256sum $D/toolbox/orderPassportV1.js | cut -d' ' -f1)" = "{PIN['module']}" ] || {{ echo U2_MODULE_DRIFT; exit 4; }}
  printf %s '{b64(patcher)}' | base64 -d > $W/p.py; [ "$(sha256sum $W/p.py | cut -d' ' -f1)" = "{sha(patcher)}" ] || exit 10
  printf %s '{b64(mod)}' | base64 -d > $W/m.js; [ "$(sha256sum $W/m.js | cut -d' ' -f1)" = "{sha(mod)}" ] || exit 10
  python3 -I $W/p.py $D $W/out {PIN['server']} {PIN['registry']} {PIN['policy']} || {{ echo U2_INPUT_DRIFT; exit 4; }}
  for f in $W/out/server.js $W/out/toolbox__registry.js $W/out/policy__toolPolicy.js $W/m.js; do node --check $f || {{ echo U2_SYNTAX; exit 5; }}; done
  mkdir -m 700 $BK && for f in $F; do cp -a $D/$f $BK/$(echo $f | tr / _); done
  put $W/out/server.js server.js; put $W/out/toolbox__registry.js toolbox/registry.js; put $W/out/policy__toolPolicy.js policy/toolPolicy.js; put $W/m.js toolbox/orderPassportV1.js
  restart_all || {{ echo U2_ROLLING_BACK; restore; mv $BK $BK.auto-rolled-back-$(date -u +%s); exit 6; }}
  echo U2_APPLIED;;
--verify)
  [ "$(sha256sum $D/toolbox/orderPassportV1.js | cut -d' ' -f1)" = "{sha(mod)}" ] || exit 1
  grep -q 'case "nyxa_experience_record":' $D/server.js && grep -q 'case "nyxa.experience.recall"' $D/server.js || exit 1
  grep -q 'nyxa_experience_record: {{' $D/policy/toolPolicy.js && grep -q "'nyxa.experience.recall': 'query'" $D/toolbox/registry.js || exit 1
  for u in {KNOWN} $(runtime_consumers); do systemctl is-active --quiet $u || exit 1; done
  echo "U2_VERIFIED consumers: $(runtime_consumers | tr '\\n' ' ')";;
--rollback) [ -d "$BK" ] || exit 1; restore; mv $BK $BK.rolled-back-$(date -u +%s); echo U2_ROLLED_BACK;;
*) exit 2;;
esac
"""
Path(sys.argv[1]).write_text(s); print("BUNDLE", sha(s.encode()))
