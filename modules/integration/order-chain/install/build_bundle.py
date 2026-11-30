#!/usr/bin/env python3
"""Builds the order-chain admin bundle (passkey on its exact SHA). Pins are the live hashes observed on Server B on
2026-11-30; the bundle patches on the host itself, refuses on any drift, node-checks the output, restarts the two MCP
services and rolls back automatically if they do not come up. Also ships the [Circular] schema fix for digitalleria.
usage: build_bundle.py <out.sh>"""
import base64, hashlib, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]
PIN = {"server": "0badc226f76ba563bf224dea2b48f02f8efe371237e6ce5fde82cf27402c4d16",
       "registry": "932f23ab8c30ef9480ee5498a404157f90a486b12b75ba5b15454623bd277e39",
       "dgl_old": "aa9fa285f4ec7d4f4aa9b2e13cd4317cce72f2fd832af5808d1607ff87b36d9e"}
sha = lambda b: hashlib.sha256(b).hexdigest(); b64 = lambda b: base64.b64encode(b).decode()
patcher = (HERE / "runtime_patch.py").read_bytes(); passport = (HERE.parent / "orderPassportV1.mjs").read_bytes()
dgl = (ROOT / "publishing/digitalleria/nyxa/digitalleriaPublishingV1.js").read_bytes()
B = "/var/lib/nyxa-admin/backup-order-chain"; SVC = "nyxa-claude-mcp-bridge-bound.service nyxa-governed-memory-mcp.service"
s = f"""#!/bin/bash
# NYXA order chain: run_test effect radius (configured targets only) + nyxa.order.passport (evaluator / Evidence Passport)
# + digitalleria [Circular] schema fix. Admin bundle; reversible; refuses on drift.
set -u; D=/opt/nyxa-governed-memory-mcp-runtime/dist; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; BK={B}
unpack() {{ printf %s "$1" | base64 -d > "$2"; [ "$(sha256sum "$2" | cut -d' ' -f1)" = "$3" ] || {{ echo "BUNDLE_PAYLOAD_CORRUPT $2"; exit 10; }}; }}
up() {{ for u in {SVC}; do systemctl is-active --quiet $u || return 1; done; }}
restore() {{ install -o "$(stat -c %U $BK/server.js)" -g "$(stat -c %G $BK/server.js)" -m "$(stat -c %a $BK/server.js)" $BK/server.js $D/server.js
  install -o "$(stat -c %U $BK/registry.js)" -g "$(stat -c %G $BK/registry.js)" -m "$(stat -c %a $BK/registry.js)" $BK/registry.js $D/toolbox/registry.js
  install -o root -g nyxamcp -m 0644 $BK/digitalleriaPublishingV1.js $D/toolbox/digitalleriaPublishingV1.js; rm -f $D/toolbox/orderPassportV1.js
  systemctl restart {SVC}; sleep 4; }}
case "${{1:-}}" in
--apply)
  [ -e "$BK" ] && {{ echo ORDER_CHAIN_ALREADY_APPLIED; exit 3; }}
  [ "$(sha256sum $D/toolbox/digitalleriaPublishingV1.js | cut -d' ' -f1)" = "{PIN['dgl_old']}" ] || {{ echo ORDER_CHAIN_DGL_DRIFT; exit 4; }}
  unpack '{b64(patcher)}' $W/p.py {sha(patcher)}
  unpack '{b64(passport)}' $W/orderPassportV1.js {sha(passport)}
  unpack '{b64(dgl)}' $W/dgl.js {sha(dgl)}
  python3 -I $W/p.py $D $W/out {PIN['server']} {PIN['registry']} || {{ echo ORDER_CHAIN_INPUT_DRIFT; exit 4; }}
  for f in $W/out/server.js $W/out/toolbox__registry.js $W/orderPassportV1.js $W/dgl.js; do node --check $f || {{ echo ORDER_CHAIN_SYNTAX; exit 5; }}; done
  mkdir -m 700 $BK && cp -a $D/server.js $D/toolbox/registry.js $D/toolbox/digitalleriaPublishingV1.js $BK/
  install -o "$(stat -c %U $D/server.js)" -g "$(stat -c %G $D/server.js)" -m "$(stat -c %a $D/server.js)" $W/out/server.js $D/server.js
  install -o "$(stat -c %U $D/toolbox/registry.js)" -g "$(stat -c %G $D/toolbox/registry.js)" -m "$(stat -c %a $D/toolbox/registry.js)" $W/out/toolbox__registry.js $D/toolbox/registry.js
  install -o root -g nyxamcp -m 0644 $W/orderPassportV1.js $D/toolbox/orderPassportV1.js
  install -o root -g nyxamcp -m 0644 $W/dgl.js $D/toolbox/digitalleriaPublishingV1.js
  systemctl restart {SVC}; sleep 5
  up || {{ echo ORDER_CHAIN_SERVICES_DOWN_ROLLING_BACK; restore; mv $BK $BK.auto-rolled-back-$(date -u +%s); exit 6; }}
  echo ORDER_CHAIN_APPLIED;;
--verify)
  up || exit 1
  grep -q 'const runTestRadius = proposal.action === "nyxa_run_test"' $D/server.js || exit 1
  grep -q 'case "nyxa.order.passport"' $D/server.js || exit 1
  grep -q "'nyxa.order.passport': 'order'" $D/toolbox/registry.js || exit 1
  [ "$(sha256sum $D/toolbox/orderPassportV1.js | cut -d' ' -f1)" = "{sha(passport)}" ] || exit 1
  [ "$(sha256sum $D/toolbox/digitalleriaPublishingV1.js | cut -d' ' -f1)" = "{sha(dgl)}" ] || exit 1
  echo ORDER_CHAIN_VERIFIED;;
--rollback)
  [ -d "$BK" ] || exit 1; restore; mv $BK $BK.rolled-back-$(date -u +%s); echo ORDER_CHAIN_ROLLED_BACK;;
*) exit 2;;
esac
"""
Path(sys.argv[1]).write_text(s); print("BUNDLE", sha(s.encode()), len(s))
