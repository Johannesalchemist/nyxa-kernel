#!/usr/bin/env python3
"""Cooperation bundle (one passkey): (1) explicit read-back errors in newsroomEvidenceStoreV1 (fixes ChatGPT's INVALID/internal_error),
(2) agent mailbox: module, store /var/lib/nyxa-agent-mailbox (nyxamcp 0750), root-owned channel map /etc/nyxa-agent-channels.json,
ReadWritePaths drop-ins for every runtime consumer, server/registry/toolPolicy wiring pinned to the live hashes; restart of all
consumers (own executor unit excluded), checked rollback (mailbox data kept).  usage: build_coop_bundle.py <out.sh>"""
import base64, hashlib, json, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]
sha = lambda b: hashlib.sha256(b).hexdigest(); b64 = lambda b: base64.b64encode(b).decode()
PIN = {"server": "5e88cae2f73fbcba78779304a72242c847b53ca2a5a05b3ca0f47b6a0653c9a3", "registry": "b00cc9c8c8fb03782ecc99d6eda2a6936b61d9a4c34fd4552a80bfdffb2a88a9",
       "policy": "0c37be95872ae99cd2235161c96b42717f7ae27b9514051f1fe1dca9430af261", "evmod": "fa6af536be3151680d99e91159ece6c8a7766d7b1283de563aeda7e811cd6825"}
patcher = (HERE / "mailbox_patch.py").read_bytes(); mbx = (HERE.parent / "agentMailboxV1.mjs").read_bytes()
evmod = (ROOT / "integration/newsroom-provenance/newsroomEvidenceStoreV1.mjs").read_bytes()
cmap = (json.dumps({"data-tunnel-v2": "ari", "data-claude-epoch-20261106": "claude", "data-claude-bridge-bound": "claude"}, indent=1) + "\n").encode()
lib = (ROOT / "integration/order-chain/install/lib_runtime_consumers.sh").read_text()
KNOWN = "nyxa-claude-mcp-bridge-bound.service nyxa-governed-memory-mcp.service nyxa-claude-mcp-bridge.service nyxa-tunnel-client.service"
s = f"""#!/bin/bash
# NYXA cooperation bundle: evidence read-back errors + agent mailbox (Ari <-> Claude).
set -u; RT=/opt/nyxa-governed-memory-mcp-runtime; D=$RT/dist; MB=/var/lib/nyxa-agent-mailbox; MAP=/etc/nyxa-agent-channels.json; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
BK=/var/lib/nyxa-admin/backup-coop-mailbox; DROP=86-agent-mailbox.conf
die() {{ echo "COOP_ABORT $*"; exit 7; }}
# before any runtime file is replaced: undo drop-ins and the backup dir so a re-apply is possible (RT L2)
abort_early() {{ for u in $(cat $BK/units 2>/dev/null); do rm -f /etc/systemd/system/$u.d/$DROP; done; systemctl daemon-reload; rm -rf $BK; die "$*"; }}
{lib}
SELF=$(sed -n 's#^0::.*/\\([^/]*\\.service\\)$#\\1#p' /proc/self/cgroup)
units() {{ {{ printf '%s\\n' {KNOWN}; runtime_consumers; }} | sort -u | grep -vx -- "${{SELF:-none}}" | while read -r u; do systemctl cat "$u" >/dev/null 2>&1 && echo "$u"; done; }}
restart_all() {{ U=$(units | tr '\\n' ' '); echo "RESTART $U (self=${{SELF:-none}} excluded)"; systemctl daemon-reload || return 1; systemctl restart $U || return 1; sleep 5
  for u in $U; do systemctl is-active --quiet $u || {{ echo "DOWN $u"; return 1; }}; done; }}
put() {{ install -o "$(stat -c %U $D/$2)" -g "$(stat -c %G $D/$2)" -m "$(stat -c %a $D/$2)" "$1" $D/$2; }}
restore() {{ put $BK/server.js server.js && put $BK/registry.js toolbox/registry.js && put $BK/toolPolicy.js policy/toolPolicy.js && put $BK/newsroomEvidenceStoreV1.js toolbox/newsroomEvidenceStoreV1.js && rm -f $D/toolbox/agentMailboxV1.js || return 1
  for u in $(cat $BK/units 2>/dev/null); do rm -f /etc/systemd/system/$u.d/$DROP; done; restart_all; }}
case "${{1:-}}" in
--apply)
  [ -e "$BK" ] && {{ echo COOP_ALREADY_APPLIED; exit 3; }}
  [ "$(stat -c %U /var/lib)" = root ] || die "/var/lib"; [ -L "$MB" ] && die "mailbox path is a symlink"; [ -L "$MAP" ] && die "map is a symlink"
  [ "$(sha256sum $D/toolbox/newsroomEvidenceStoreV1.js | cut -d' ' -f1)" = "{PIN['evmod']}" ] || {{ echo COOP_EVMOD_DRIFT; exit 4; }}
  printf %s '{b64(patcher)}' | base64 -d > $W/p.py; [ "$(sha256sum $W/p.py | cut -d' ' -f1)" = "{sha(patcher)}" ] || exit 10
  printf %s '{b64(mbx)}' | base64 -d > $W/mbx.js; [ "$(sha256sum $W/mbx.js | cut -d' ' -f1)" = "{sha(mbx)}" ] || exit 10
  printf %s '{b64(evmod)}' | base64 -d > $W/ev.js; [ "$(sha256sum $W/ev.js | cut -d' ' -f1)" = "{sha(evmod)}" ] || exit 10
  printf %s '{b64(cmap)}' | base64 -d > $W/map.json; [ "$(sha256sum $W/map.json | cut -d' ' -f1)" = "{sha(cmap)}" ] || exit 10
  python3 -I $W/p.py $D $W/out {PIN['server']} {PIN['registry']} {PIN['policy']} > $W/hashes || {{ echo COOP_INPUT_DRIFT; exit 4; }}
  for f in $W/out/server.js $W/out/toolbox__registry.js $W/out/policy__toolPolicy.js $W/mbx.js $W/ev.js; do node --check $f || {{ echo COOP_SYNTAX; exit 5; }}; done
  mkdir -m 700 $BK || die "backup dir"; {{ cp -a $D/server.js $D/toolbox/registry.js $D/policy/toolPolicy.js $D/toolbox/newsroomEvidenceStoreV1.js $BK/; }} || {{ rm -rf $BK; die "backup copy"; }}
  cp $W/hashes $BK/expected-hashes; units > $BK/units
  if [ -e "$MB" ]; then [ -d "$MB" ] || abort_early "mailbox path"; else install -d -o nyxamcp -g nyxamcp -m 0750 $MB || abort_early "mailbox dir"; fi
  [ "$(stat -c '%U:%G %a' $MB)" = "nyxamcp:nyxamcp 750" ] || abort_early "mailbox ownership/mode"
  install -o root -g root -m 0644 $W/map.json $MAP || abort_early "channel map"
  for u in $(cat $BK/units); do mkdir -p /etc/systemd/system/$u.d && printf '[Service]\\nReadWritePaths=%s\\n' "$MB" > /etc/systemd/system/$u.d/$DROP || abort_early "drop-in $u"; done
  {{ put $W/out/server.js server.js && put $W/out/toolbox__registry.js toolbox/registry.js && put $W/out/policy__toolPolicy.js policy/toolPolicy.js && put $W/ev.js toolbox/newsroomEvidenceStoreV1.js && install -o root -g nyxamcp -m 0644 $W/mbx.js $D/toolbox/agentMailboxV1.js; }} || {{ restore; die "install files (restored)"; }}
  restart_all || {{ echo COOP_ROLLING_BACK; if restore; then mv $BK $BK.auto-rolled-back-$(date -u +%s); exit 6; else echo COOP_ROLLBACK_FAILED; exit 8; fi; }}
  echo COOP_APPLIED;;
--verify)
  [ -f $BK/expected-hashes ] || exit 1
  for f in server.js toolbox/registry.js policy/toolPolicy.js; do [ "$(sha256sum $D/$f | cut -d' ' -f1)" = "$(awk -v f=$f '$1==f{{print $2}}' $BK/expected-hashes)" ] || {{ echo "HASH $f"; exit 1; }}; done
  [ "$(sha256sum $D/toolbox/agentMailboxV1.js | cut -d' ' -f1)" = "{sha(mbx)}" ] && [ "$(sha256sum $D/toolbox/newsroomEvidenceStoreV1.js | cut -d' ' -f1)" = "{sha(evmod)}" ] || exit 1
  [ "$(sha256sum $MAP | cut -d' ' -f1)" = "{sha(cmap)}" ] && [ "$(stat -c '%U %a' $MAP)" = "root 644" ] && [ "$(stat -c '%U:%G %a' $MB)" = "nyxamcp:nyxamcp 750" ] || exit 1
  for u in $(units); do systemctl is-active --quiet $u && [ -f /etc/systemd/system/$u.d/$DROP ] || {{ echo "UNIT_NOT_READY $u"; exit 1; }}; done
  echo "COOP_VERIFIED units: $(units | tr '\\n' ' ')";;
--rollback) [ -d "$BK" ] || exit 1; if restore; then mv $BK $BK.rolled-back-$(date -u +%s); echo COOP_ROLLED_BACK_mailbox_kept; else echo COOP_ROLLBACK_FAILED; exit 8; fi;;
*) exit 2;;
esac
"""
Path(sys.argv[1]).write_text(s); print("BUNDLE", sha(s.encode()))
