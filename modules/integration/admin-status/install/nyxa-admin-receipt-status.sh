#!/bin/bash
# rev v3 2026-12-03: unchanged logic; re-submission after expiry of request 28ee574e (bundle 39131d0e, never applied).
# NYXA I0 capability nyxa.admin.receipt.status (owner order 2026-12-03, candidate 2e1cae2 reviewed by Claude).
# (1) root projection: admin receipts -> /var/lib/nyxa-admin-status/<grant>.json with ONLY grant_id, bundle_sha256, status,
#     verification (0640 root:nyxamcp); oneshot service + path unit on the receipts dir. (2) runtime: read-only module +
#     server/registry wiring (pinned live hashes), ReadOnlyPaths drop-in for the four nyxamcp runtime units, restart.
# nyxa_authority_status (development lifecycle, actor check) is NOT touched. No raw receipts, no new execution rights.
set -u
S=/home/jo/admin-status-src2; RT=/opt/nyxa-governed-memory-mcp-runtime; D=$RT/dist; OUT=/var/lib/nyxa-admin-status
REC=/var/lib/nyxa-admin/receipts; LIB=/opt/nyxa-admin-status; BK=/var/lib/nyxa-admin/backup-admin-receipt-status
DROP=87-admin-status.conf; PU=nyxa-admin-status-project
UNITS="nyxa-claude-mcp-bridge-bound.service nyxa-governed-memory-mcp.service nyxa-claude-mcp-bridge.service nyxa-tunnel-client.service"
LIVE_SERVER=071519edc50d624a996febbf80d69f5cbd334bf44e008d4971c4609be68f0ffe; LIVE_REG=3213c200a6edc58f9cb0bc5051bad3887d574d099f48146f8b75b42414f085f3
NEW_SERVER=5ad526179690133ea1f0d460d8471ea7180a808f9f9dc630a556a63e883ea93d; NEW_REG=6e27fe86e1002cc8cebef7edfb34fd6c478f7d07e11025c7322cb3b707e3ff8e
MOD=d7a0a96a27c69a402d50144dafbee992e291949f2351e38b7e5f53588c3c6765; DC=88661587964a81657e71b0845b5a0106c504967a776f472b558d38312577704d; PY1=d97de731ab2a583c1e870ea627ad81033c44ad00bb486c3528ad5986f9440288; PY2=44d251df31bb07bbb5d174fe47ee41eab9c08ee47404eb072a19ba8f40795d9f
GRANT_TEST=a96d197b-ccfe-4c5e-a361-945ccdad1923
h() { sha256sum "$1" | cut -d' ' -f1; }
live_units() { for u in $UNITS; do systemctl cat "$u" >/dev/null 2>&1 && echo "$u"; done; }
restart_all() { U=$(live_units | tr '\n' ' '); systemctl daemon-reload || return 1; systemctl restart $U || return 1; sleep 5
  for u in $U; do systemctl is-active --quiet "$u" || { echo "DOWN $u"; return 1; }; done; }
put() { install -o "$(stat -c %U "$D/$2")" -g "$(stat -c %G "$D/$2")" -m "$(stat -c %a "$D/$2")" "$1" "$D/$2"; }
undo() { # used by --rollback and on failure after files were touched
  [ -f "$BK/server.js" ] && put "$BK/server.js" server.js; [ -f "$BK/registry.js" ] && put "$BK/registry.js" toolbox/registry.js
  rm -f "$D/toolbox/adminReceiptStatusV1.js"
  for u in $UNITS; do rm -f "/etc/systemd/system/$u.d/$DROP"; done
  systemctl disable --now $PU.path >/dev/null 2>&1; rm -f /etc/systemd/system/$PU.service /etc/systemd/system/$PU.path
  rm -rf -- "$OUT" "$LIB"; restart_all; }
case "${1:-}" in
--apply)
  [ "$(hostname)" = ubuntu-4gb-nbg1-1 ] || { echo AS_HOST; exit 4; }
  [ -e "$BK" ] || [ -e "$OUT" ] || [ -e "$LIB" ] && { echo AS_ALREADY_PRESENT; exit 3; }
  getent group nyxamcp >/dev/null && [ -d "$REC" ] || { echo AS_PRECONDITION; exit 4; }
  [ "$(h $D/server.js)" = $LIVE_SERVER ] && [ "$(h $D/toolbox/registry.js)" = $LIVE_REG ] || { echo AS_LIVE_HASH_CHANGED; exit 5; }
  W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
  for f in admin_status.py admin_status_project.py adminReceiptStatusV1.mjs dispatch_check.mjs patched/server.js patched/toolbox__registry.js; do
    [ -f "$S/$f" ] && [ ! -L "$S/$f" ] || { echo "AS_NO_SOURCE $f"; exit 4; }; cp --no-dereference "$S/$f" "$W/${f##*/}" || exit 4; done
  [ "$(h $W/admin_status.py)" = $PY1 ] && [ "$(h $W/admin_status_project.py)" = $PY2 ] && [ "$(h $W/adminReceiptStatusV1.mjs)" = $MOD ] && [ "$(h $W/dispatch_check.mjs)" = $DC ] \
    && [ "$(h $W/server.js)" = $NEW_SERVER ] && [ "$(h $W/toolbox__registry.js)" = $NEW_REG ] || { echo AS_SOURCE_HASH; exit 5; }
  mkdir -m 700 "$BK" || exit 7; cp -p "$D/server.js" "$BK/server.js" && cp -p "$D/toolbox/registry.js" "$BK/registry.js" || exit 7
  # (1) projection
  install -d -o root -g root -m 755 "$LIB" && install -o root -g root -m 644 "$W/admin_status.py" "$W/admin_status_project.py" "$W/dispatch_check.mjs" "$LIB/" || { undo; exit 8; }
  install -d -o root -g nyxamcp -m 750 "$OUT" || { undo; exit 8; }
  printf '%s\n' "[Unit]" "Description=NYXA admin receipt status projection (four fields only)" "[Service]" "Type=oneshot" \
    "ExecStart=/usr/bin/python3 -I $LIB/admin_status_project.py $REC $OUT nyxamcp" "ProtectSystem=strict" "ProtectHome=yes" \
    "ReadWritePaths=$OUT" "PrivateNetwork=yes" "PrivateTmp=yes" "NoNewPrivileges=yes" > /etc/systemd/system/$PU.service
  printf '%s\n' "[Unit]" "Description=Re-project admin receipt status on new receipts" "[Path]" "PathChanged=$REC" "[Install]" "WantedBy=multi-user.target" > /etc/systemd/system/$PU.path
  systemctl daemon-reload && systemctl start $PU.service && systemctl enable --now $PU.path >/dev/null 2>&1 || { echo AS_PROJECTION_FAILED; undo; exit 8; }
  # (2) runtime wiring (dispatch gate: principalOf -> ari|claude only)
  install -o root -g nyxamcp -m 644 "$W/adminReceiptStatusV1.mjs" "$D/toolbox/adminReceiptStatusV1.js" && put "$W/server.js" server.js && put "$W/toolbox__registry.js" toolbox/registry.js || { undo; exit 8; }
  for u in $(live_units); do mkdir -p "/etc/systemd/system/$u.d" && printf '[Service]\nReadOnlyPaths=%s\n' "$OUT" > "/etc/systemd/system/$u.d/$DROP"; done
  restart_all || { echo AS_ROLLING_BACK; undo; exit 6; }
  printf '%s\n' "applied_at=$(date -u +%FT%TZ)" "server=$NEW_SERVER" "registry=$NEW_REG" "module=$MOD" > "$BK/MANIFEST"
  echo AS_APPLIED;;
--verify)
  [ "$(h $D/server.js)" = $NEW_SERVER ] && [ "$(h $D/toolbox/registry.js)" = $NEW_REG ] && [ "$(h $D/toolbox/adminReceiptStatusV1.js)" = $MOD ] || { echo AS_RUNTIME_HASH; exit 1; }
  [ "$(stat -c '%U %G %a' $OUT)" = "root nyxamcp 750" ] || { echo AS_OUT_PERMS; exit 1; }
  F=$OUT/$GRANT_TEST.json; [ -f "$F" ] && [ "$(stat -c '%U %G %a' $F)" = "root nyxamcp 640" ] || { echo AS_NO_PROJECTION; exit 1; }
  python3 -I -c "import json,sys; d=json.load(open(sys.argv[1])); assert sorted(d)==['bundle_sha256','grant_id','status','verification'] and d['status']=='APPLIED' and d['verification']=='PASSED'" "$F" || { echo AS_PROJECTION_CONTENT; exit 1; }
  ! grep -rqE 'stdout_tail|stderr_tail|bundle_path|reason|binding' "$OUT" || { echo AS_LEAK; exit 1; }
  runuser -u nyxamcp -- test -r "$F" || { echo AS_MCP_CANNOT_READ; exit 1; }
  runuser -u nyxamcp -- sh -c "touch '$OUT/.p' 2>/dev/null" && { echo AS_MCP_CAN_WRITE; exit 1; }
  runuser -u nyxamcp -- ls "$REC" >/dev/null 2>&1 && { echo AS_RAW_RECEIPTS_EXPOSED; exit 1; }
  (cd "$D/toolbox" && runuser -u nyxamcp -- node --input-type=module -e "import('$D/toolbox/adminReceiptStatusV1.js').then(m=>{const r=m.readAdminReceiptStatus('$OUT',{grant_id:'$GRANT_TEST'}); if(r.status!=='APPLIED'||r.verification!=='PASSED'||r.raw) process.exit(1); const e=m.readAdminReceiptStatus('$OUT',{grant_id:'../receipts'}); if(e.error?.code!=='invalid_grant_id') process.exit(1);})") || { echo AS_MODULE_READ; exit 1; }
  # real dispatch block from the live server.js, executed as nyxamcp with the live channel map: ari/claude -> 4 fields, codex/unknown -> refused
  runuser -u nyxamcp -- node "$LIB/dispatch_check.mjs" "$D/server.js" "$D/toolbox" "$OUT" /etc/nyxa-agent-channels.json "$GRANT_TEST" || { echo AS_DISPATCH_GATE; exit 1; }
  grep -c 'ARS-DISPATCH-BEGIN' "$D/server.js" | grep -qx 1 || { echo AS_DISPATCH_BLOCK; exit 1; }
  systemctl is-enabled --quiet $PU.path || { echo AS_PATH_UNIT; exit 1; }
  for u in $(live_units); do systemctl is-active --quiet "$u" && [ -f "/etc/systemd/system/$u.d/$DROP" ] || { echo "AS_UNIT $u"; exit 1; }; done
  echo AS_VERIFIED;;
--rollback)
  [ -d "$BK" ] || exit 1; undo || exit 1; mv "$BK" "$BK.rolled-back-$(date -u +%s)" && echo AS_ROLLED_BACK;;
*) exit 2;;
esac
