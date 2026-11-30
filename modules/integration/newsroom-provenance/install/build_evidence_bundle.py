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
set -u; RT=/opt/nyxa-governed-memory-mcp-runtime; D=$RT/dist; EV=/var/lib/nyxa-evidence-newsroom; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
BK=/var/lib/nyxa-admin/backup-newsroom-evidence; DROP=85-newsroom-evidence.conf
die() {{ echo "EVIDENCE_ABORT $*"; exit 7; }}
{lib}
SELF=$(sed -n 's#^0::.*/\\([^/]*\\.service\\)$#\\1#p' /proc/self/cgroup)
units() {{ {{ printf '%s\\n' {KNOWN}; runtime_consumers; }} | sort -u | grep -vx -- "${{SELF:-none}}" || true; }}
restart_all() {{ U=$(units | tr '\\n' ' '); echo "RESTART $U (self=${{SELF:-none}} excluded)"; systemctl daemon-reload || return 1; systemctl restart $U || return 1; sleep 5
  for u in $U; do systemctl is-active --quiet $u || {{ echo "DOWN $u"; return 1; }}; done; }}
put() {{ install -o "$(stat -c %U $D/$2)" -g "$(stat -c %G $D/$2)" -m "$(stat -c %a $D/$2)" "$1" $D/$2; }}
restore() {{ put $BK/server.js server.js && put $BK/registry.js toolbox/registry.js && rm -f $D/toolbox/newsroomEvidenceStoreV1.js || return 1
  for u in $(cat $BK/units 2>/dev/null); do rm -f /etc/systemd/system/$u.d/$DROP; done; restart_all; }}
case "${{1:-}}" in
--apply)
  [ -e "$BK" ] && {{ echo EVIDENCE_ALREADY_APPLIED; exit 3; }}
  [ "$(stat -c %U /var/lib)" = root ] || die "/var/lib not root-owned"; [ -L "$EV" ] && die "evidence path is a symlink"
  [ -d /var/lib/nyxa-admin ] || die "no /var/lib/nyxa-admin"
  printf %s '{b64(patcher)}' | base64 -d > $W/p.py; [ "$(sha256sum $W/p.py | cut -d' ' -f1)" = "{sha(patcher)}" ] || exit 10
  printf %s '{b64(mod)}' | base64 -d > $W/m.js; [ "$(sha256sum $W/m.js | cut -d' ' -f1)" = "{sha(mod)}" ] || exit 10
  python3 -I $W/p.py $D $W/out {PIN['server']} {PIN['registry']} > $W/hashes || {{ echo EVIDENCE_INPUT_DRIFT; exit 4; }}
  for f in $W/out/server.js $W/out/toolbox__registry.js $W/m.js; do node --check $f || {{ echo EVIDENCE_SYNTAX; exit 5; }}; done
  mkdir -m 700 $BK || die "backup dir"; cp -a $D/server.js $D/toolbox/registry.js $BK/ || {{ rm -rf $BK; die "backup copy"; }}
  cp $W/hashes $BK/expected-hashes; units > $BK/units
  if [ -e "$EV" ]; then [ -d "$EV" ] && [ ! -L "$EV" ] || die "evidence path not a directory"; else install -d -o nyxamcp -g nyxamcp -m 0750 $EV || die "evidence dir"; fi
  [ "$(stat -c '%U:%G %a' $EV)" = "nyxamcp:nyxamcp 750" ] || die "evidence dir ownership/mode"
  for u in $(cat $BK/units); do mkdir -p /etc/systemd/system/$u.d && printf '[Service]\\nReadWritePaths=%s\\n' "$EV" > /etc/systemd/system/$u.d/$DROP || die "drop-in $u"; done
  {{ put $W/out/server.js server.js && put $W/out/toolbox__registry.js toolbox/registry.js && install -o root -g nyxamcp -m 0644 $W/m.js $D/toolbox/newsroomEvidenceStoreV1.js; }} || {{ restore; die "install files (restored)"; }}
  restart_all || {{ echo EVIDENCE_ROLLING_BACK; if restore; then mv $BK $BK.auto-rolled-back-$(date -u +%s); exit 6; else echo EVIDENCE_ROLLBACK_FAILED; exit 8; fi; }}
  echo EVIDENCE_APPLIED;;
--verify)
  [ -f $BK/expected-hashes ] || exit 1
  [ "$(sha256sum $D/server.js | cut -d' ' -f1)" = "$(awk '$1=="server.js"{{print $2}}' $BK/expected-hashes)" ] || exit 1
  [ "$(sha256sum $D/toolbox/registry.js | cut -d' ' -f1)" = "$(awk '$1=="toolbox/registry.js"{{print $2}}' $BK/expected-hashes)" ] || exit 1
  [ "$(sha256sum $D/toolbox/newsroomEvidenceStoreV1.js | cut -d' ' -f1)" = "{sha(mod)}" ] || exit 1
  [ ! -L $EV ] && [ "$(stat -c '%U:%G %a' $EV)" = "nyxamcp:nyxamcp 750" ] || exit 1
  for u in $(units); do systemctl is-active --quiet $u && [ -f /etc/systemd/system/$u.d/$DROP ] || {{ echo "UNIT_NOT_READY $u"; exit 1; }}; done
  echo "EVIDENCE_VERIFIED units: $(units | tr '\\n' ' ')";;
--rollback) [ -d "$BK" ] || exit 1; if restore; then mv $BK $BK.rolled-back-$(date -u +%s); echo EVIDENCE_ROLLED_BACK_store_kept; else echo EVIDENCE_ROLLBACK_FAILED; exit 8; fi;;
*) exit 2;;
esac
"""
Path(sys.argv[1]).write_text(s); print("BUNDLE", sha(s.encode()))
