#!/bin/bash
# Regression tests for lifecycle.sh (Codex m-b85b0737 findings + Ari requirements). Fake systemctl; no real services touched.
set -u; HERE=$(cd "$(dirname "$0")" && pwd); W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; FAIL=0; N=0
ok() { N=$((N+1)); echo "PASS $1"; }; bad() { FAIL=1; echo "FAIL $1"; [ -n "${2:-}" ] && echo "$2" | sed 's/^/    /'; }
cat > "$W/env.sh" <<'EOS'
export LC_DIR=$W/lc LC_UID=$(id -u) LC_SETTLE=0 LC_RETRIES=2 LC_PROBE_DIR=$W/probes; ST=$W/state; SELF=exec.service; BUNDLE_ID=b1
reset() { rm -rf $W/lc $W/probes; mkdir -p $W/probes
  printf '%s\n' "k1.service active service no enabled" "dc.service active service no enabled" "off.service inactive service no enabled" \
   "ow.service inactive oneshot no static" "tm.timer active timer no enabled" "rem.service active oneshot yes enabled" "exec.service active service no enabled" > $ST; }
f() { awk -v u="$1" -v c="$2" '$1==u{print $c}' $ST; }
setf() { awk -v u="$1" -v c="$2" -v v="$3" '$1==u{$c=v}1' $ST > $ST.n; mv $ST.n $ST; }
systemctl() { case "$1" in
  cat) grep -q "^$2 " $ST ;;
  is-active) shift; q=0; [ "$1" = --quiet ] && { q=1; shift; }; s=$(f $1 2); [ -z "$s" ] && s=inactive; [ $q = 0 ] && echo "$s"; [ "$s" = active ] ;;
  is-enabled) e=$(f $2 5); echo "${e:-enabled}"; [ "$e" != masked ] ;;
  show) u=${@: -1}; case "$*" in *RemainAfterExit*) f $u 4 ;; *Type*) f $u 3 ;; esac ;;
  stop) setf $2 2 inactive ;;
  start) [ "$(f $2 6)" = stuck ] || setf $2 2 active ;; esac; }
sleep() { :; }
units() { { echo k1.service; echo off.service; echo ow.service; echo tm.timer; echo rem.service; echo exec.service; [ "$(f dc.service 2)" = active ] && echo dc.service; } | sort -u; }
. $HERE/lifecycle.sh
EOS
run() { W=$W HERE=$HERE bash -c ". $W/env.sh; reset; $1" 2>&1; }
runk() { W=$W HERE=$HERE bash -c ". $W/env.sh; $1" 2>&1; }   # no reset (second process on same state)
has() { echo "$1" | grep -q -- "$2"; }
# 1 happy path
O=$(run 'stop_all >/dev/null; for u in k1.service dc.service tm.timer; do [ "$(f $u 2)" = inactive ] || echo NOTSTOPPED $u; done; restart_all; echo rc=$?; cat $ST; ls $LC_DIR/done')
has "$O" "rc=0" && has "$O" "^dc.service active" && has "$O" "^k1.service active" && has "$O" "^tm.timer active" && has "$O" "^off.service inactive" && has "$O" "^ow.service inactive" && has "$O" "SKIP_ONESHOT\|ow.service" && has "$O" "verified" && ! has "$O" NOTSTOPPED && ok "restores process-discovered + fixed consumers, leaves inactive/oneshot alone, archives tx" || bad "happy path" "$O"
has "$O" "exec.service" && ! has "$O" "STOP exec.service" && ok "executor (SELF) never stopped" || bad "self" "$O"
# 2 admin sovereignty
O=$(run 'stop_all >/dev/null; setf k1.service 5 masked; restart_all; echo rc=$?; cat $ST; ls $LC_DIR')
has "$O" "ADMIN_DECISION_RESPECTED k1.service" && has "$O" "^k1.service inactive" && has "$O" "rc=3" && has "$O" "tx.open" && ok "masked unit not started, NEEDS_ADMIN, tx stays open" || bad "admin" "$O"
# 3 no merge with open tx
O=$(run 'stop_all >/dev/null; BUNDLE_ID=b2; stop_all; echo rc=$?; ls $LC_DIR | grep -c "tx.open"')
has "$O" "LC_OPEN_TX_EXISTS" && has "$O" "rc=20" && ok "second transaction refused while one is open (no automatic merge)" || bad "merge" "$O"
O=$(run 'stop_all >/dev/null; LC_ABANDON=wrong lc_abandon; echo rc=$?; id=$(sed -n "s/^id=//p" $LC_DIR/tx.open/meta); LC_ABANDON=$id lc_abandon; ls $LC_DIR/done')
has "$O" "ABANDON_ID_MISMATCH" && has "$O" "abandoned" && ok "explicit administrator resolution requires the exact id" || bad "abandon" "$O"
# 4 crash recovery (SIGKILL at several points), idempotent recovery in a NEW process
for P in after_begin mid_stop after_stop; do
  O=$(run "LC_CRASH_AT=$P stop_all >/dev/null 2>&1; true"; runk 'restart_all; echo rc=$?; cat $ST')
  has "$O" "rc=0" && has "$O" "^dc.service active" && has "$O" "^k1.service active" && has "$O" "^tm.timer active" && ok "crash at $P: recover restores everything" || bad "crash $P" "$O"
done
O=$(run 'stop_all >/dev/null; LC_CRASH_AT=mid_restore restart_all >/dev/null 2>&1; true'; runk 'restart_all >/dev/null; restart_all; echo rc=$?; cat $ST')
has "$O" "rc=0" && has "$O" "^dc.service active" && ok "crash in mid_restore, recovery idempotent (second call after success is a no-op)" || bad "crash mid_restore" "$O"
# 5 concurrency
O=$(run '( lc__lock; touch $W/held; sleep_real=1; read -t 4 _ <> <(:) ) & for i in 1 2 3 4 5 6 7 8 9 10; do [ -e $W/held ] && break; /bin/sleep 0.2; done; stop_all; echo rc=$?; wait')
has "$O" "LC_LOCK_BUSY" && has "$O" "rc=21" && ok "concurrent process fails closed while lock is held" || bad "concurrency" "$O"
# 6 tampering / integrity
O=$(run 'stop_all >/dev/null; echo "evil.service	active	service	no" >> $LC_DIR/tx.open/units; restart_all; echo rc=$?')
has "$O" "SEAL_MISMATCH" && has "$O" "rc=22" && ok "modified transaction file refused (seal)" || bad "seal" "$O"
O=$(run 'stop_all >/dev/null; printf "exec.service\tactive\tservice\tno\n" >> $LC_DIR/tx.open/units; printf "STOPPED %s\n" $(sha256sum $LC_DIR/tx.open/units|cut -d" " -f1) > $LC_DIR/tx.open/state; restart_all; echo rc=$?; cat $ST | grep exec')
has "$O" "LC_SELF_IN_LIST" && has "$O" "rc=22" && ok "executor injected into a re-sealed list is refused" || bad "self inject" "$O"
O=$(run 'stop_all >/dev/null; printf "../etc/x.service\tactive\tservice\tno\n" >> $LC_DIR/tx.open/units; printf "STOPPED %s\n" $(sha256sum $LC_DIR/tx.open/units|cut -d" " -f1) > $LC_DIR/tx.open/state; restart_all; echo rc=$?')
has "$O" "LC_UNIT_NAME_INVALID" && ok "invalid unit name refused" || bad "name" "$O"
O=$(run 'stop_all >/dev/null; chmod 644 $LC_DIR/tx.open/units; restart_all; echo rc=$?')
has "$O" "LC_TX_BAD_MODE" && ok "world-readable transaction file refused" || bad "mode" "$O"
O=$(run 'mkdir -p $LC_DIR; chmod 755 $LC_DIR; stop_all; echo rc=$?')
has "$O" "LC_DIR_NOT_PROTECTED" && ok "unprotected lifecycle directory refused" || bad "dirmode" "$O"
if [ "$(id -u)" = 0 ]; then O=$(run 'stop_all >/dev/null; chown nobody $LC_DIR/tx.open/units; restart_all; echo rc=$?'); has "$O" "LC_TX_FOREIGN_OWNER" && ok "foreign owner refused" || bad "owner" "$O"; fi
# 7 missing units must be an error and keep the list (Codex CRITICAL)
O=$(run 'stop_all >/dev/null; grep -v "^k1.service\|^dc.service\|^tm.timer\|^rem.service" $ST > $ST.n; mv $ST.n $ST; restart_all; echo rc=$?; ls $LC_DIR')
has "$O" "LC_UNIT_MISSING" && has "$O" "rc=1" && has "$O" "tx.open" && ! has "$O" "verified" && ok "missing units => failure, transaction kept (never archived as success)" || bad "missing" "$O"
# 8 probes / function proof
O=$(run 'LC_REQUIRE_PROBES="k1.service dc.service"; stop_all >/dev/null; restart_all; echo rc=$?')
has "$O" "PROBE_MISSING_FAIL_CLOSED" && has "$O" "rc=1" && ok "required unit without probe fails closed (active unit is not enough)" || bad "probe missing" "$O"
O=$(run 'LC_REQUIRE_PROBES="k1.service"; printf "#!/bin/sh\nexit 0\n" > $LC_PROBE_DIR/k1.service.probe; chmod +x $LC_PROBE_DIR/k1.service.probe; stop_all >/dev/null; restart_all; echo rc=$?')
has "$O" "PROBE_OK k1.service" && has "$O" "rc=0" && ok "passing probe accepted" || bad "probe ok" "$O"
O=$(run 'printf "#!/bin/sh\nexit 1\n" > $LC_PROBE_DIR/dc.service.probe; chmod +x $LC_PROBE_DIR/dc.service.probe; stop_all >/dev/null; restart_all; echo rc=$?; ls $LC_DIR')
has "$O" "PROBE_FAILED dc.service" && has "$O" "rc=1" && has "$O" "tx.open" && ok "failing probe => failure, transaction stays open" || bad "probe fail" "$O"
O=$(run 'stop_all >/dev/null; restart_all | grep -c NO_PROBE_DEFINED')
[ "$(echo "$O" | tail -1)" -ge 1 ] 2>/dev/null && ok "units without probe are reported as active-only (not claimed as proven)" || bad "noprobe msg" "$O"
# 9 unit that does not come back (RemainAfterExit oneshot) / start has no effect
O=$(run 'setf rem.service 6 stuck; stop_all >/dev/null; restart_all; echo rc=$?')
has "$O" "DOWN rem.service" && has "$O" "rc=1" && ok "RemainAfterExit oneshot that is not active again is detected (no Result shortcut)" || bad "remain" "$O"
O=$(run 'setf tm.timer 6 stuck; stop_all >/dev/null; restart_all; echo rc=$?')
has "$O" "DOWN tm.timer" && ok "inactive timer detected" || bad "timer" "$O"
# 10 set -e clean start (Codex HIGH)
O=$(W=$W HERE=$HERE bash -e -c ". $W/env.sh; reset; stop_all >/dev/null; echo survived" 2>&1)
has "$O" survived && ok "first call without existing state works under set -e" || bad "set -e" "$O"
# 11 stale foreign transaction is not adopted
O=$(run 'stop_all >/dev/null; BUNDLE_ID=other; stop_all; echo rc=$?')
has "$O" "rc=20" && ok "open transaction of another bundle is not adopted" || bad "foreign tx" "$O"
O=$(run 'stop_all >/dev/null; restart_all >/dev/null; echo rc=$?; stop_all >/dev/null; echo rc2=$?')
has "$O" "rc2=0" && ok "after a verified restore the next transaction starts cleanly" || bad "sequence" "$O"
# 12 same-bundle adoption after a failed restore (rollback path), explicitly same transaction
O=$(run 'printf "#!/bin/sh\nexit 1\n" > $LC_PROBE_DIR/dc.service.probe; chmod +x $LC_PROBE_DIR/dc.service.probe; stop_all >/dev/null; restart_all >/dev/null; rm $LC_PROBE_DIR/dc.service.probe; stop_all; echo rc=$?; restart_all; echo rc2=$?')
has "$O" "LC_ADOPT_OPEN_TX" && has "$O" "rc2=0" && ok "same bundle continues its own failed transaction (adoption), then verifies" || bad "adopt" "$O"
# 13 shipped probes against fake system tools (logic only; real function proof happens on the server in the same mandate)
PB=$W/pb; mkdir -p $PB/bin $PB/cg/system.slice/x.service; echo 4242 > $PB/cg/system.slice/x.service/cgroup.procs
cat > $PB/bin/systemctl <<'EOS'
#!/bin/bash
[ "$1" = show ] && echo /system.slice/x.service
EOS
cat > $PB/bin/ss <<'EOS'
#!/bin/bash
case "$*" in *-tlnp*) echo "LISTEN 0 4096 127.0.0.1:${FAKE_PORT:-1} 0.0.0.0:* users:((\"node\",pid=4242,fd=3))";; *established*) [ -n "${FAKE_EST:-}" ] && echo "ESTAB 0 0 10.0.0.1:5 1.2.3.4:443 users:((\"node\",pid=4242,fd=3))";; esac
EOS
cat > $PB/bin/journalctl <<'EOS'
#!/bin/bash
echo "${FAKE_LOG:-all fine}"
EOS
chmod +x $PB/bin/*; cp $HERE/probes/listen.probe $PB/x.service.probe; cp $HERE/probes/established.probe $PB/y.service.probe
( exec 3>&-; python3 -c "import socket,time;s=socket.socket();s.bind(('127.0.0.1',0));s.listen(1);open('$PB/port','w').write(str(s.getsockname()[1]));time.sleep(6)" ) &
for i in 1 2 3 4 5 6 7 8 9 10; do [ -s $PB/port ] && break; /bin/sleep 0.2; done
mkdir -p $PB/cg/system.slice/y.service
O=$(PATH=$PB/bin:$PATH CG_ROOT=$PB/cg FAKE_PORT=$(cat $PB/port) bash $PB/x.service.probe; echo rc=$?)
has "$O" rc=0 && ok "listen probe: accepts when the unit's process listens and port answers" || bad "listen probe" "$O"
O=$(PATH=$PB/bin:$PATH CG_ROOT=$PB/cg FAKE_PORT=1 bash $PB/x.service.probe; echo rc=$?)
has "$O" rc=1 && ok "listen probe: fails when nothing answers" || bad "listen probe neg" "$O"
mkdir -p $PB/cg/system.slice/x.service; cp $PB/cg/system.slice/x.service/cgroup.procs $PB/cg/system.slice/x.service/cgroup.procs 2>/dev/null
O=$(PATH=$PB/bin:$PATH CG_ROOT=$PB/cg FAKE_EST=1 bash $PB/y.service.probe; echo rc=$?)
has "$O" rc=0 && ok "established probe: connection + clean journal accepted" || bad "est ok" "$O"
O=$(PATH=$PB/bin:$PATH CG_ROOT=$PB/cg FAKE_EST=1 FAKE_LOG="auth failed" bash $PB/y.service.probe; echo rc=$?)
has "$O" rc=1 && ok "established probe: auth error in journal fails" || bad "est log" "$O"
O=$(PATH=$PB/bin:$PATH CG_ROOT=$PB/cg bash $PB/y.service.probe; echo rc=$?)
has "$O" rc=1 && ok "established probe: no connection fails" || bad "est none" "$O"
echo "$N checks"; [ $FAIL = 0 ] && echo "LIFECYCLE PASS" || { echo "LIFECYCLE FAIL"; exit 1; }
