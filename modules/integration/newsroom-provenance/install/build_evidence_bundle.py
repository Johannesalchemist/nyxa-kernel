#!/usr/bin/env python3
"""Evidence Pipeline bundle (one passkey): dedicated evidence store dir (nyxamcp, 0750; jo read-only via group), ReadWritePaths
drop-in for every runtime consumer, server.js + registry.js wiring (pinned to the live u3 hashes), store module, restart of all
discovered consumers, automatic rollback (evidence data is never deleted by rollback).
usage: build_evidence_bundle.py <out.sh>"""
import base64, hashlib, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]
sha = lambda b: hashlib.sha256(b).hexdigest(); b64 = lambda b: base64.b64encode(b).decode()
PIN = {"server": "dd03e9e5474f2fd527ec0de3ae61d6e56413991833b1fd4ac111d71715ad107d", "registry": "69f904d05574ebff61342ae591f7f77c8913341de81a72d044c58b7e847d2a87"}
patcher = (HERE / "evidence_patch.py").read_bytes(); mod = (HERE.parent / "newsroomEvidenceStoreV1.mjs").read_bytes()
lib = (ROOT / "integration/order-chain/install/lib_runtime_consumers.sh").read_text()
KNOWN = "nyxa-claude-mcp-bridge-bound.service nyxa-governed-memory-mcp.service nyxa-claude-mcp-bridge.service nyxa-tunnel-client.service"
s = f"""#!/bin/bash
# NYXA Newsroom Evidence Pipeline: server-side capture of every model contribution before it reaches the caller.
set -u; RT=/opt/nyxa-governed-memory-mcp-runtime; D=$RT/dist; EV=$RT/evidence-newsroom; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
BK=/var/lib/nyxa-admin/backup-newsroom-evidence; DROP=85-newsroom-evidence.conf
{lib}
restart_all() {{ U=$( {{ printf '%s\\n' {KNOWN}; runtime_consumers; }} | sort -u | tr '\\n' ' '); echo "RESTART $U"; systemctl daemon-reload; systemctl restart $U; sleep 5
  for u in $U; do systemctl is-active --quiet $u || {{ echo "DOWN $u"; return 1; }}; done; }}
put() {{ install -o "$(stat -c %U $D/$2)" -g "$(stat -c %G $D/$2)" -m "$(stat -c %a $D/$2)" "$1" $D/$2; }}
restore() {{ put $BK/server.js server.js; put $BK/registry.js toolbox/registry.js; rm -f $D/toolbox/newsroomEvidenceStoreV1.js
  for u in {KNOWN}; do rm -f /etc/systemd/system/$u.d/$DROP; done; restart_all; }}
case "${{1:-}}" in
--apply)
  [ -e "$BK" ] && {{ echo EVIDENCE_ALREADY_APPLIED; exit 3; }}
  printf %s '{b64(patcher)}' | base64 -d > $W/p.py; [ "$(sha256sum $W/p.py | cut -d' ' -f1)" = "{sha(patcher)}" ] || exit 10
  printf %s '{b64(mod)}' | base64 -d > $W/m.js; [ "$(sha256sum $W/m.js | cut -d' ' -f1)" = "{sha(mod)}" ] || exit 10
  python3 -I $W/p.py $D $W/out {PIN['server']} {PIN['registry']} || {{ echo EVIDENCE_INPUT_DRIFT; exit 4; }}
  for f in $W/out/server.js $W/out/toolbox__registry.js $W/m.js; do node --check $f || {{ echo EVIDENCE_SYNTAX; exit 5; }}; done
  mkdir -m 700 $BK && cp -a $D/server.js $D/toolbox/registry.js $BK/
  install -d -o nyxamcp -g nyxamcp -m 0750 $EV
  for u in {KNOWN}; do mkdir -p /etc/systemd/system/$u.d; printf '[Service]\\nReadWritePaths=%s\\n' "$EV" > /etc/systemd/system/$u.d/$DROP; done
  put $W/out/server.js server.js; put $W/out/toolbox__registry.js toolbox/registry.js; install -o root -g nyxamcp -m 0644 $W/m.js $D/toolbox/newsroomEvidenceStoreV1.js
  restart_all || {{ echo EVIDENCE_ROLLING_BACK; restore; mv $BK $BK.auto-rolled-back-$(date -u +%s); exit 6; }}
  echo EVIDENCE_APPLIED;;
--verify)
  [ "$(sha256sum $D/toolbox/newsroomEvidenceStoreV1.js | cut -d' ' -f1)" = "{sha(mod)}" ] || exit 1
  grep -q 'newsroomStore.persistNewsroomEvidence' $D/server.js && grep -q 'case "nyxa.evidence.newsroom"' $D/server.js && grep -q "'nyxa.evidence.newsroom': 'query'" $D/toolbox/registry.js || exit 1
  [ "$(stat -c '%U:%G %a' $EV)" = "nyxamcp:nyxamcp 750" ] || exit 1
  for u in {KNOWN}; do systemctl is-active --quiet $u && [ -f /etc/systemd/system/$u.d/$DROP ] || exit 1; done
  for u in $(runtime_consumers); do systemctl is-active --quiet $u || exit 1; done
  echo "EVIDENCE_VERIFIED consumers: $(runtime_consumers | tr '\\n' ' ')";;
--rollback) [ -d "$BK" ] || exit 1; restore; mv $BK $BK.rolled-back-$(date -u +%s); echo EVIDENCE_ROLLED_BACK_store_kept;;
*) exit 2;;
esac
"""
Path(sys.argv[1]).write_text(s); print("BUNDLE", sha(s.encode()))
