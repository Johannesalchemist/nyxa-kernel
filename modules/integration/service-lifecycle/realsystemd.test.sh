#!/bin/bash
# lifecycle.sh and listen.probe against a REAL systemd (user instance), with throw-away units nyxa-lct-*. No root, no system unit is touched.
set -u; HERE=$(cd "$(dirname "$0")" && pwd); W=$(mktemp -d); U=${XDG_RUNTIME_DIR:?}/systemd/user; mkdir -p "$U"; F=0; N=0
export LC_DIR=$W/lc LC_UID=$(id -u) LC_SETTLE=1 LC_RETRIES=5 LC_PROBE_DIR=$W/probes LC_REQUIRE_PROBES=nyxa-lct-a.service BUNDLE_ID=lct; mkdir "$W/probes" "$W/bin"
printf '#!/bin/bash\nexec /usr/bin/systemctl --user "$@"\n' > "$W/bin/systemctl"; chmod +x "$W/bin/systemctl"; export PATH=$W/bin:$PATH
clean() { systemctl stop nyxa-lct-a.service nyxa-lct-b.service nyxa-lct-c.timer nyxa-lct-c.service nyxa-lct-d.service 2>/dev/null; rm -f "$U"/nyxa-lct-*; systemctl daemon-reload; systemctl reset-failed 'nyxa-lct-*' 2>/dev/null; rm -rf "$W"; }; trap clean EXIT
ADDR=${1:-127.0.0.2}   # not 127.0.0.1: the live bridges listen on one other address only
PORT=$(python3 -c "import socket;s=socket.socket();s.bind(('127.0.0.1',0));print(s.getsockname()[1])")
printf '[Service]\nExecStart=/usr/bin/python3 -m http.server %s --bind %s --directory %s\nRestart=always\n[Install]\nWantedBy=default.target\n' "$PORT" "$ADDR" "$W/probes" > "$U/nyxa-lct-a.service"
printf '[Service]\nExecStart=/bin/sleep 600\n' > "$U/nyxa-lct-b.service"; printf '[Service]\nType=oneshot\nExecStart=/bin/true\n' > "$U/nyxa-lct-c.service"
printf '[Timer]\nOnActiveSec=1h\n' > "$U/nyxa-lct-c.timer"; printf '[Service]\nExecStart=/bin/sleep 600\n' > "$U/nyxa-lct-d.service"
systemctl daemon-reload; systemctl start nyxa-lct-a.service nyxa-lct-b.service nyxa-lct-c.timer; cp "$HERE/probes/listen.probe" "$W/probes/nyxa-lct-a.service.probe"; sleep 1
units() { printf 'nyxa-lct-%s\n' a.service b.service c.service c.timer d.service; }; . "$HERE/lifecycle.sh"
st() { for u in $(units); do printf '%s ' "$(systemctl is-active "$u")"; done; }; t() { N=$((N+1)); [ "$2" = "$3" ] && echo "PASS $1" || { F=1; echo "FAIL $1: got '$3', expected '$2'"; cat "$W/log"; }; }
t "unit a runs with autostart off, like the bound bridge" disabled "$(systemctl is-enabled nyxa-lct-a.service)"; t "start state" "active active inactive active inactive " "$(st)"
stop_all > "$W/log" 2>&1; t "stop: rc" 0 $?; t "all consumers down" "inactive inactive inactive inactive inactive " "$(st)"; t "baseline holds the real port" "nyxa-lct-a.service	$ADDR:$PORT" "$(cat "$LC_DIR/tx.open/baseline")"
systemctl start nyxa-lct-b.service nyxa-lct-d.service; lc_requiesce > "$W/log" 2>&1; t "re-quiesce: rc" 0 $?; t "also stops the unit that was inactive before" "inactive inactive inactive inactive inactive " "$(st)"
restart_all > "$W/log" 2>&1; t "restore: rc" 0 $?; t "exactly the units from before" "active active inactive active inactive " "$(st)"; grep -q "PROBE_OK nyxa-lct-a.service" "$W/log"; t "function proven on the real port" 0 $?
lc_verify_active > "$W/log" 2>&1; t "verify" 0 $?
sed -i "s/http.server $PORT/http.server $((PORT+1))/" "$U/nyxa-lct-a.service"; stop_all > "$W/log" 2>&1; systemctl daemon-reload; LC_PROBE_TRIES=1; restart_all > "$W/log" 2>&1; t "service comes back on another port: not accepted" 1 $?
sed -i "s/http.server $((PORT+1))/http.server $PORT/" "$U/nyxa-lct-a.service"; systemctl daemon-reload; systemctl restart nyxa-lct-a.service; lc_recover > "$W/log" 2>&1; t "recover after the repair" 0 $?
echo "$N checks"; [ $F = 0 ] && echo "REAL SYSTEMD PASS" || { echo "REAL SYSTEMD FAIL"; exit 1; }
