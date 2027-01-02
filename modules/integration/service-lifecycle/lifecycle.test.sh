#!/bin/bash
# Regression tests for lifecycle.sh (Codex m-b85b0737 findings + Ari requirements). Fake systemctl; no real services touched.
set -u; HERE=$(cd "$(dirname "$0")" && pwd); W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; FAIL=0; N=0; SK=0
ok() { N=$((N+1)); echo "PASS $1"; }; skip() { SK=$((SK+1)); echo "SKIP $1 (NOT counted as a pass: $2)"; }; bad() { FAIL=1; echo "FAIL $1"; [ -n "${2:-}" ] && echo "$2" | sed 's/^/    /'; }
case "$W" in /tmp/*|"${TMPDIR:-/nonexistent}"/*) ;; *) echo "REFUSED: scratch dir $W is outside /tmp"; exit 2;; esac   # tests only ever touch their own mktemp dir, never /var/lib/nyxa-admin
cat > "$W/env.sh" <<'EOS'
export LC_DIR=$W/lc LC_UID=$(id -u) LC_SETTLE=0 LC_PROBE_WAIT=0 LC_RETRIES=2 LC_PROBE_DIR=$W/probes; ST=$W/state; SELF=exec.service; BUNDLE_ID=b1
reset() { rm -rf $W/lc $W/probes; mkdir -p $W/probes
  printf '%s\n' "k1.service active service no enabled" "dc.service active service no enabled" "off.service inactive service no enabled" \
   "ow.service inactive oneshot no static" "tm.timer active timer no enabled" "rem.service active oneshot yes enabled" "exec.service active service no enabled" > $ST; }
f() { awk -v u="$1" -v c="$2" '$1==u{print $c}' $ST; }
setf() { awk -v u="$1" -v c="$2" -v v="$3" '$1==u{$c=v}1' $ST > $ST.n; mv $ST.n $ST; }
systemctl() { local s q u t e; case "$1" in   # locals: the mock must never overwrite the caller's (dynamically scoped) variables
  cat) grep -q "^$2 " $ST ;;
  is-active) shift; q=0; [ "$1" = --quiet ] && { q=1; shift; }; s=$(f $1 2); [ -z "$s" ] && s=inactive; [ $q = 0 ] && echo "$s"; [ "$s" = active ] ;;
  is-enabled) e=$(f $2 5); echo "${e:-enabled}"; [ "$e" != masked ] ;;
  show) u=${@: -1}; case "$*" in *RemainAfterExit*) f $u 4 ;; *Type*) f $u 3 ;; *Unit*) t=$(f $u 7); echo "${t:-${u%.timer}.service}" ;; esac ;;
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
O=$(run 'stop_all >/dev/null; printf "exec.service\tactive\tservice\tno\n" >> $LC_DIR/tx.open/units; printf "STOPPED %s\n" $(lc__seal $LC_DIR/tx.open) > $LC_DIR/tx.open/state; restart_all; echo rc=$?; cat $ST | grep exec')
has "$O" "LC_SELF_IN_LIST" && has "$O" "rc=22" && ok "executor injected into a re-sealed list is refused" || bad "self inject" "$O"
O=$(run 'stop_all >/dev/null; printf "../etc/x.service\tactive\tservice\tno\n" >> $LC_DIR/tx.open/units; printf "STOPPED %s\n" $(lc__seal $LC_DIR/tx.open) > $LC_DIR/tx.open/state; restart_all; echo rc=$?')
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
O=$(run 'LC_REQUIRE_PROBES="k1.service"; stop_all; echo rc=$?; cat $ST | grep "^k1" | cut -d" " -f1,2; ls $LC_DIR | grep -c tx'; run 'LC_REQUIRE_PROBES="k1.service"; echo x > $LC_PROBE_DIR/k1.service.probe; stop_all; echo rc=$?')
[ "$(echo "$O" | grep -c "LC_PROBE_MISSING k1.service")" = 2 ] && [ "$(echo "$O" | grep -c "rc=22")" = 2 ] && has "$O" "k1.service active" && ok "required probe missing or not executable: refused before any stop" || bad "probe preflight" "$O"
O=$(run 'LC_REQUIRE_PROBES="k1.service"; printf "#!/bin/sh\necho x; exit 3\n" > $LC_PROBE_DIR/k1.service.probe; chmod +x $LC_PROBE_DIR/k1.service.probe; stop_all; echo rc=$?; cat $ST | grep "^k1" | cut -d" " -f1,2')
has "$O" "LC_BASELINE_EMPTY k1.service (required" && has "$O" "rc=22" && has "$O" "k1.service active" && ok "required probe whose baseline call fails: refused before any stop" || bad "probe preflight rc" "$O"
O=$(run 'stop_all >/dev/null; LC_REQUIRE_PROBES="k1.service dc.service"; restart_all; echo rc=$?')
has "$O" "PROBE_MISSING_FAIL_CLOSED" && has "$O" "rc=1" && ok "required unit without probe fails closed (active unit is not enough)" || bad "probe missing" "$O"
O=$(run 'LC_REQUIRE_PROBES="k1.service"; printf "#!/bin/sh\necho seen; exit 0\n" > $LC_PROBE_DIR/k1.service.probe; chmod +x $LC_PROBE_DIR/k1.service.probe; stop_all >/dev/null; restart_all; echo rc=$?')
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
PB=$W/pb; mkdir -p $PB/bin $PB/cg/system.slice/x.service $PB/cg/system.slice/y.service; echo 4242 > $PB/cg/system.slice/x.service/cgroup.procs; echo 4242 > $PB/cg/system.slice/y.service/cgroup.procs
cat > $PB/bin/systemctl <<'EOS'
#!/bin/bash
[ "$1" = show ] && echo /system.slice/${FAKE_UNIT:-x}.service
EOS
cat > $PB/bin/ss <<'EOS'
#!/bin/bash
case "$*" in *-tlnp*) echo "LISTEN 0 4096 ${FAKE_ADDR:-127.0.0.1}:${FAKE_PORT:-1} 0.0.0.0:* users:((\"node\",pid=4242,fd=3))";; *established*) [ -n "${FAKE_EST:-}" ] && echo "0 0 10.0.0.1:5 ${FAKE_PEER:-1.2.3.4}:${FAKE_EST} users:((\"node\",pid=4242,fd=3))";; esac
EOS
cat > $PB/bin/journalctl <<'EOS'
#!/bin/bash
[ -n "${FAKE_JFAIL:-}" ] && exit 1
case "$*" in *--show-cursor*) echo "-- cursor: C1";; *--after-cursor=*) echo "${FAKE_LOG_NEW-}";; *) echo "${FAKE_LOG:-}";; esac
EOS
chmod +x $PB/bin/*; cp $HERE/probes/listen.probe $PB/x.service.probe; cp $HERE/probes/established.probe $PB/y.service.probe; cp $HERE/probes/worker-timer.probe $PB/w.probe
( exec 3>&-; python3 -c "import socket,time;s=socket.socket();s.bind(('127.0.0.1',0));s.listen(50);open('$PB/port','w').write(str(s.getsockname()[1]));time.sleep(40)" ) &
for i in 1 2 3 4 5 6 7 8 9 10; do [ -s $PB/port ] && break; /bin/sleep 0.2; done
PORT=$(cat $PB/port 2>/dev/null); PX="PATH=$PB/bin:$PATH CG_ROOT=$PB/cg"
if [ -n "$PORT" ]; then   # positive socket tests need a working loopback listener; an empty port must never turn into an accidental pass (Codex m-c853b3bb)
O=$(env $PX FAKE_PORT=$PORT bash $PB/x.service.probe baseline 2>&1; echo rc=$?)
[ "$(echo "$O" | head -1)" = "127.0.0.1:$PORT" ] && ok "listen probe: baseline mode reports the unit's own listening address and port (exact)" || bad "listen baseline" "$O"
O=$(env $PX FAKE_PORT=$PORT LC_BASELINE=127.0.0.1:$PORT bash $PB/x.service.probe 2>&1; echo rc=$?)
has "$O" rc=0 && ok "listen probe: baseline port listens again and accepts" || bad "listen probe" "$O"
O=$(env $PX FAKE_PORT=$PORT LC_BASELINE="127.0.0.1:$PORT 127.0.0.1:9" bash $PB/x.service.probe 2>&1; echo rc=$?)
has "$O" "BASELINE_LISTENER_MISSING 127.0.0.1:9" && has "$O" rc=1 && ok "listen probe: a different/other listener than before is refused" || bad "listen other" "$O"
else skip "listen probe positive/accept tests (3)" "no loopback listener could be opened in this environment (socket EPERM)"; fi
O=$(env $PX FAKE_PORT=${PORT:-1} bash $PB/x.service.probe 2>&1; echo rc=$?)
has "$O" "NO_BASELINE" && has "$O" rc=1 && ok "listen probe: no baseline => fail closed (an arbitrary listener is not proof)" || bad "listen nobaseline" "$O"
O=$(env $PX FAKE_PORT=1 LC_BASELINE=127.0.0.1:1 bash $PB/x.service.probe 2>&1; echo rc=$?)
has "$O" rc=1 && ok "listen probe: listener that does not answer fails" || bad "listen probe neg" "$O"
O=$(env $PX FAKE_UNIT=y FAKE_EST=443 bash $PB/y.service.probe baseline 2>&1; echo rc=$?)
[ "$(echo "$O" | head -1)" = "1.2.3.4:443" ] && ok "established probe: baseline records the exact peer address:port" || bad "est baseline" "$O"
O=$(env $PX FAKE_UNIT=y FAKE_EST=443 LC_BASELINE=1.2.3.4:443 bash $PB/y.service.probe 2>&1; echo rc=$?)
has "$O" rc=0 && ok "established probe: baseline peer established + clean journal accepted" || bad "est ok" "$O"
O=$(env $PX FAKE_UNIT=y FAKE_EST=22 LC_BASELINE=1.2.3.4:443 bash $PB/y.service.probe 2>&1; echo rc=$?)
has "$O" rc=1 && ok "established probe: any other established connection is not accepted" || bad "est other" "$O"
O=$(env $PX FAKE_UNIT=y FAKE_EST=443 FAKE_PEER=6.6.6.6 LC_BASELINE=1.2.3.4:443 bash $PB/y.service.probe 2>&1; echo rc=$?)
has "$O" "BASELINE_PEER_NOT_ESTABLISHED" && has "$O" rc=1 && ok "established probe: another HOST on the same port is refused (Codex m-c853b3bb #4)" || bad "est other host" "$O"
O=$(env $PX FAKE_UNIT=y FAKE_EST=443 LC_BASELINE=1.2.3.4:443 FAKE_LOG="auth failed" bash $PB/y.service.probe 2>&1; echo rc=$?)
has "$O" rc=1 && ok "established probe: auth error in journal fails" || bad "est log" "$O"
O=$(env $PX FAKE_UNIT=y FAKE_EST=443 LC_BASELINE=1.2.3.4:443 FAKE_JFAIL=1 bash $PB/y.service.probe 2>&1; echo rc=$?)
has "$O" "JOURNAL_UNAVAILABLE" && has "$O" rc=1 && ok "established probe: unreadable journal fails closed (no silent pass)" || bad "est jfail" "$O"
O=$(env $PX FAKE_UNIT=y FAKE_EST=443 LC_BASELINE=1.2.3.4:443 LC_RESTORE_CURSOR=C1 FAKE_LOG="auth failed (old, before restore)" FAKE_LOG_NEW="" bash $PB/y.service.probe 2>&1; echo rc=$?)
has "$O" rc=0 && ok "established probe: only journal lines AFTER the restore cursor count (older lines are ignored)" || bad "est cursor" "$O"
O=$(env $PX FAKE_UNIT=y FAKE_EST=443 LC_BASELINE=1.2.3.4:443 LC_RESTORE_CURSOR=C1 FAKE_LOG_NEW="ECONNREFUSED" bash $PB/y.service.probe 2>&1; echo rc=$?)
has "$O" rc=1 && ok "established probe: error line after the cursor fails" || bad "est cursor err" "$O"
O=$(env $PX FAKE_UNIT=y LC_BASELINE=1.2.3.4:443 bash $PB/y.service.probe 2>&1; echo rc=$?)
has "$O" rc=1 && ok "established probe: no connection fails" || bad "est none" "$O"
O=$(env $PX FAKE_UNIT=y FAKE_EST=443 bash $PB/y.service.probe 2>&1; echo rc=$?)
has "$O" "NO_BASELINE" && ok "established probe: no baseline => fail closed" || bad "est nobase" "$O"
! grep -n -- '-s "\$P"' $HERE/probes/*.probe >/dev/null && ok "probes never test virtual cgroup.procs with -s (size is always 0)" || bad "-s cgroup"
O=$(env $PX FAKE_LOG='{"principal":"codex","polled":1}' LC_WORKER_WAIT=0 bash $PB/w.probe 2>&1; echo rc=$?)
has "$O" rc=0 && ok "worker probe: fresh poller line without error accepted" || bad "worker ok" "$O"
O=$(env $PX FAKE_LOG='{"principal":"codex","error":true}' LC_WORKER_WAIT=0 bash $PB/w.probe 2>&1; echo rc=$?)
has "$O" "WORKER_REPORTS_ERROR" && has "$O" rc=1 && ok "worker probe: poller line with error:true fails" || bad "worker err" "$O"
O=$(env $PX FAKE_LOG='' LC_WORKER_WAIT=0 bash $PB/w.probe 2>&1; echo rc=$?)
has "$O" "NO_FRESH_WORKER_RUN" && has "$O" rc=1 && ok "worker probe: nothing since restore began => fails (old journal lines cannot satisfy it)" || bad "worker none" "$O"
grep -q 'LC_RESTORE_SINCE' $HERE/probes/worker-timer.probe && grep -q -- '--since "\$S"' $HERE/probes/worker-timer.probe && ok "worker probe is bound to the restore start time" || bad "worker since"
O=$(env $PX LC_RESTORE_CURSOR=C1 FAKE_LOG='{"principal":"codex","polled":1}' FAKE_LOG_NEW='' LC_WORKER_WAIT=0 bash $PB/w.probe 2>&1; echo rc=$?)
has "$O" "NO_FRESH_WORKER_RUN" && has "$O" rc=1 && ok "worker probe: with the restore cursor an older poller line cannot satisfy it" || bad "worker cursor old" "$O"
O=$(env $PX LC_RESTORE_CURSOR=C1 FAKE_LOG_NEW='{"principal":"codex","polled":1}' LC_WORKER_WAIT=0 bash $PB/w.probe 2>&1; echo rc=$?)
has "$O" rc=0 && ok "worker probe: poller line after the restore cursor accepted" || bad "worker cursor new" "$O"
O=$(env $PX FAKE_JFAIL=1 LC_WORKER_WAIT=0 bash $PB/w.probe 2>&1; echo rc=$?)
has "$O" "JOURNAL_UNAVAILABLE" && has "$O" rc=1 && ok "worker probe: unreadable journal fails closed" || bad "worker jfail" "$O"
# 14 persistence failures abort BEFORE any consumer is stopped (Codex HIGH)
O=$(run 'sync() { return 1; }; stop_all; echo rc=$?; cat $ST | grep "active" | cut -d" " -f1,2 | tr "\n" ";"')
! has "$O" "rc=0" && has "$O" "LC_SYNC_FAILED" && has "$O" "k1.service active" && has "$O" "dc.service active" && ok "failing fsync at begin: operation fails, no consumer stopped" || bad "sync begin" "$O"
O=$(run 'stop_all >/dev/null; sync() { return 1; }; restart_all; echo rc=$?')
! has "$O" "rc=0" && has "$O" "LC_SYNC_FAILED\|LC_STATE_NOT_PERSISTED" && ok "failing fsync during restore state change: no success" || bad "sync restore" "$O"
O=$(run 'lc__begin_state() { :; }; stop_all >/dev/null; sync() { [ "${1:-}" = "$LC_DIR/tx.open/state.tmp.$$" ] && return 1; return 0; }; lc__put() { return 1; }; stop_all; echo rc=$?')
! has "$O" "rc=0" && ok "state not persisted at STOPPING => lc_stop returns failure without stopping" || bad "state put" "$O"
# 15 recovery validates state value and bundle membership (Codex HIGH)
O=$(run 'stop_all >/dev/null; printf "INVALID %s\n" $(lc__seal $LC_DIR/tx.open) > $LC_DIR/tx.open/state; restart_all; echo rc=$?; cat $ST | grep "^k1"')
has "$O" "LC_TX_STATE_INVALID" && has "$O" "rc=22" && has "$O" "k1.service inactive" && ok "invalid transaction state refused, nothing started" || bad "state invalid" "$O"
O=$(run 'stop_all >/dev/null; BUNDLE_ID=b2; restart_all; echo rc=$?; cat $ST | grep "^k1"')
has "$O" "LC_TX_FOREIGN_BUNDLE" && has "$O" "rc=22" && has "$O" "k1.service inactive" && ok "transaction of a foreign bundle is not restored by another bundle" || bad "foreign bundle" "$O"
O=$(run 'stop_all >/dev/null; BUNDLE_ID=b2; LC_ALLOW_FOREIGN_BUNDLE=wrong restart_all >/dev/null; echo rc=$?; LC_ALLOW_FOREIGN_BUNDLE=b1 restart_all >/dev/null; echo rc2=$?')
has "$O" "rc=22" && has "$O" "rc2=0" && ok "administrator can recover a foreign transaction only with the exact bundle id" || bad "foreign override" "$O"
# 16 missing units abort at begin; empty list is no success (Codex CRITICAL)
O=$(run 'units() { echo k1.service; echo ghost.service; }; stop_all; echo rc=$?; cat $ST | grep "^k1"; ls $LC_DIR | grep -c tx.open')
has "$O" "LC_UNIT_MISSING ghost.service" && has "$O" "rc=22" && has "$O" "k1.service active" && ok "missing known unit aborts at begin: nothing stopped, no transaction" || bad "missing begin" "$O"
O=$(run 'units() { :; }; stop_all; echo rc=$?')
has "$O" "LC_NO_UNITS" && has "$O" "rc=22" && ok "empty consumer list is refused (never '0 units VERIFIED')" || bad "empty" "$O"
U=$(python3 -I -c "import sys; sys.path.insert(0, '$HERE'); import bundle_lib; print(bundle_lib.shell_block('t'))"); UL=$(echo "$U" | grep -m1 '^units() ')
[ -n "$UL" ] && ! echo "$UL" | grep -q 'systemctl' && ok "bundle_lib: units() does not drop missing units" || bad "units filter" "$UL"
for B in build_mailbox_limit_bundle.py build_mailbox_v2_bundle.py; do grep -q 'shell_block(' $HERE/../agent-mailbox/install/$B && ! grep -q '^units()\|KNOWN = ' $HERE/../agent-mailbox/install/$B && ok "builder $B uses the shared consumer list" || bad "builder $B"; done
O=$(run "runtime_consumers() { echo desktop-commander-remote.service; echo extra.service; }; SELF=exec.service; $UL"$'\n'"units")
has "$O" "^extra.service" && has "$O" "^nyxa-tunnel-client.service" && ! has "$O" "desktop-commander" && ok "Desktop Commander (remote shell) is never stopped, every other discovered unit is kept" || bad "dc excluded" "$O"
# 17 re-quiesce before an automatic rollback
O=$(run 'stop_all >/dev/null; setf k1.service 2 active; setf dc.service 2 active; lc_requiesce; echo rc=$?; cat $ST | grep "^k1\|^dc" | cut -d" " -f1,2 | tr "\n" ";"')
has "$O" "rc=0" && has "$O" "k1.service inactive" && has "$O" "dc.service inactive" && ok "re-quiesce stops consumers a failed resume had already started" || bad "requiesce" "$O"
# 18 oneshot that is running at begin: not stopped, not restarted, never "VERIFIED" without a trigger timer
O=$(run 'printf "job.service active oneshot no static\n" >> $ST; units() { echo k1.service; echo job.service; }; stop_all; echo rc=$?; restart_all; echo rc2=$?; cat $ST | grep "^job"; ls $LC_DIR | tr "\n" ";"')
has "$O" "LEAVE_RUNNING_ONESHOT job.service" && has "$O" "ONESHOT_NOT_PROVEN job.service" && has "$O" "rc2=4" && has "$O" "tx.open" && ! has "$O" "verified" && ok "running oneshot without trigger timer: left alone, result NOT verified (rc 4)" || bad "oneshot" "$O"
O=$(run 'printf "job.service active oneshot no static\njob.timer active timer no enabled\n" >> $ST; units() { echo k1.service; echo job.service; echo job.timer; }; stop_all >/dev/null; restart_all; echo rc=$?')
has "$O" "ONESHOT_VIA_TIMER job.service" && has "$O" "rc=0" && ok "running oneshot with active trigger timer: accepted via the timer" || bad "oneshot timer" "$O"
# 19 baseline is recorded at begin, handed to the probe, and sealed
O=$(run 'printf "#!/bin/sh\n[ \"\$1\" = baseline ] && { echo 4711; exit 0; }\n[ \"\$LC_BASELINE\" = 4711 ] && exit 0; exit 1\n" > $LC_PROBE_DIR/k1.service.probe; chmod +x $LC_PROBE_DIR/k1.service.probe; stop_all >/dev/null; cat $LC_DIR/tx.open/baseline; restart_all; echo rc=$?')
has "$O" "k1.service.4711" && has "$O" "PROBE_OK k1.service" && has "$O" "rc=0" && ok "baseline recorded at begin and passed to the probe at restore" || bad "baseline flow" "$O"
O=$(run 'printf "#!/bin/sh\n[ \"\$1\" = baseline ] && { echo 4711; exit 0; }\nexit 0\n" > $LC_PROBE_DIR/k1.service.probe; chmod +x $LC_PROBE_DIR/k1.service.probe; stop_all >/dev/null; echo "k1.service	9999" >> $LC_DIR/tx.open/baseline; restart_all; echo rc=$?')
has "$O" "SEAL_MISMATCH" && has "$O" "rc=22" && ok "tampering with the baseline is refused (sealed)" || bad "baseline seal" "$O"
# 21 seal covers the owning bundle (Codex m-c853b3bb #2)
O=$(run 'stop_all >/dev/null; sed -i "s/^bundle=b1/bundle=b2/" $LC_DIR/tx.open/meta; BUNDLE_ID=b2; restart_all; echo rc=$?; cat $ST | grep "^k1"')
has "$O" "SEAL_MISMATCH" && has "$O" "rc=22" && has "$O" "k1.service inactive" && ok "changing the owning bundle in meta breaks the seal: recovery refused" || bad "meta seal" "$O"
grep -q 'shell_block("mailbox-v2-" + kind)' $HERE/../agent-mailbox/install/build_mailbox_v2_bundle.py && ok "v2 deploy/enable/recovery bundles have distinct lifecycle bundle ids" || bad "v2 bundle ids"
# 22 persistence of the failure state and of the archive (Codex #3)
O=$(run 'printf "#!/bin/sh\nexit 1\n" > $LC_PROBE_DIR/dc.service.probe; chmod +x $LC_PROBE_DIR/dc.service.probe; stop_all >/dev/null; lc__setstate() { [ "$1" = RESTORE_FAILED ] && return 1; printf "%s %s\n" "$1" "$(lc__seal $LC_DIR/tx.open)" | lc__put $LC_DIR/tx.open/state; }; restart_all; echo rc=$?')
has "$O" "LC_STATE_NOT_PERSISTED (RESTORE_FAILED" && ! has "$O" "rc=0" && ok "RESTORE_FAILED that cannot be written is reported, never silent" || bad "restore_failed persist" "$O"
O=$(run 'stop_all >/dev/null; sync() { [ "${1:-}" = "$LC_DIR/done" ] && return 1; return 0; }; restart_all; echo rc=$?')
has "$O" "LC_SYNC_FAILED" && ! has "$O" "rc=0" && ok "fsync of the archive directory is checked (no success if the archive entry is not durable)" || bad "done sync" "$O"
# 23 requiesce covers every listed consumer and treats unknown status as failure (Codex #5)
O=$(run 'stop_all >/dev/null; setf off.service 2 active; lc_requiesce; echo rc=$?; cat $ST | grep "^off" | cut -d" " -f1,2')
has "$O" "STOP off.service" && has "$O" "off.service inactive" && has "$O" "rc=0" && ok "re-quiesce also stops a consumer that was inactive at begin but runs now" || bad "requiesce inactive" "$O"
O=$(run 'stop_all >/dev/null; setf k1.service 2 weird; lc_requiesce; echo rc=$?')
has "$O" "LC_STATUS_UNKNOWN k1.service" && has "$O" "rc=1" && ok "re-quiesce: unknown unit status is a failure, not 'stopped'" || bad "requiesce unknown" "$O"
O=$(run 'stop_all >/dev/null; setf k1.service 2 active; eval "__orig_$(declare -f systemctl)"; systemctl() { if [ "$1" = stop ] && [ "$2" = k1.service ]; then return 0; fi; __orig_systemctl "$@"; }; lc_requiesce; echo rc=$?')
has "$O" "LC_STILL_RUNNING k1.service" && has "$O" "rc=1" && ok "re-quiesce: a unit that does not stop is reported (rc 1), file replacement must not follow" || bad "requiesce still running" "$O"
# 24 activating at begin counts as active; a oneshot in flight is never silently 'inactive' (Codex #6)
O=$(run 'setf ow.service 2 activating; stop_all >/dev/null; grep "^ow" $LC_DIR/tx.open/units | cut -f1,2; restart_all; echo rc=$?')
has "$O" "ow.service	active" && has "$O" "ONESHOT_NOT_PROVEN ow.service" && has "$O" "rc=4" && ok "oneshot that is activating at begin is recorded as active and ends UNPROVEN (rc 4), not '0 units VERIFIED'" || bad "activating" "$O"
O=$(run 'setf k1.service 2 activating; stop_all >/dev/null; grep "^k1" $LC_DIR/tx.open/units | cut -f1,2; restart_all; echo rc=$?; cat $ST | grep "^k1" | cut -d" " -f1,2')
has "$O" "k1.service	active" && has "$O" "rc=0" && has "$O" "k1.service active" && ok "a service that is activating at begin is recorded as active and restored" || bad "activating svc" "$O"
O=$(run 'setf k1.service 2 weird; stop_all; echo rc=$?; ls $LC_DIR | grep -c tx')
has "$O" "LC_STATUS_UNKNOWN k1.service" && has "$O" "rc=22" && ok "unknown unit status at begin aborts (nothing recorded as inactive)" || bad "unknown begin" "$O"
O=$(run 'printf "job.service active oneshot no static\njob.timer active timer no enabled - other.service\n" >> $ST; units() { echo k1.service; echo job.service; echo job.timer; }; stop_all >/dev/null; restart_all; echo rc=$?')
has "$O" "ONESHOT_NOT_PROVEN job.service" && has "$O" "rc=4" && ok "a same-named timer that triggers a different unit does not prove the oneshot" || bad "timer target" "$O"
# 25 --verify uses the units that were active before (not every consumer)
O=$(run 'stop_all >/dev/null; restart_all >/dev/null; lc_verify_active; echo rc=$?; setf k1.service 2 inactive; lc_verify_active; echo rc2=$?; BUNDLE_ID=zz lc_verify_active; echo rc3=$?')
has "$O" "LC_VERIFY_ACTIVE ok" && has "$O" "rc=0" && has "$O" "DOWN k1.service" && has "$O" "rc2=1" && has "$O" "LC_NO_VERIFIED_TX" && has "$O" "rc3=1" && ok "--verify: previously active units must be active, previously inactive ones are not demanded, other bundles' history is not used" || bad "verify_active" "$O"
# 26 a probe that records nothing is visible at begin
O=$(run 'printf "#!/bin/sh\n[ \"\$1\" = baseline ] && exit 0\nexit 0\n" > $LC_PROBE_DIR/k1.service.probe; chmod +x $LC_PROBE_DIR/k1.service.probe; stop_all 2>&1 >/dev/null')
has "$O" "LC_BASELINE_EMPTY k1.service" && ok "empty probe baseline is reported at begin" || bad "empty baseline" "$O"
# 27 injected write failures at every begin boundary: nothing stopped, no transaction left (Ari R3 #3)
O=$(run 'chmod() { case "$*" in *baseline) return 1;; esac; command chmod "$@"; }; stop_all; echo rc=$?; cat $ST | grep "^k1" | cut -d" " -f1,2; ls $LC_DIR | grep -c "tx"')
has "$O" "LC_WRITE_FAILED baseline" && ! has "$O" "rc=0" && has "$O" "k1.service active" && ok "baseline write failure at begin: no consumer stopped, no transaction left" || bad "baseline write inj" "$O"
O=$(run 'chmod() { case "$*" in *meta) return 1;; esac; command chmod "$@"; }; stop_all; echo rc=$?; cat $ST | grep "^k1" | cut -d" " -f1,2; ls $LC_DIR | grep -c "tx"')
has "$O" "LC_WRITE_FAILED meta/state" && ! has "$O" "rc=0" && has "$O" "k1.service active" && ok "meta/state write failure at begin: no consumer stopped, no transaction left" || bad "meta write inj" "$O"
# 28 invalid listen baseline patterns are refused explicitly (no empty-pattern pass)
if [ -n "$PORT" ]; then for BADP in "abc" "4711" "127.0.0.1:0" "127.0.0.1:70000" "1.2:80" "*" ; do O=$(env $PX FAKE_PORT=$PORT LC_BASELINE="$BADP" bash $PB/x.service.probe 2>&1; echo rc=$?); has "$O" "INVALID_BASELINE_LISTENER" && has "$O" rc=1 && ok "listen probe: invalid baseline '$BADP' refused" || bad "listen invalid $BADP" "$O"; done
else for BADP in "abc" "4711" "127.0.0.1:0" "127.0.0.1:70000" "1.2:80" "*"; do O=$(env $PX FAKE_PORT=1 LC_BASELINE="$BADP" bash $PB/x.service.probe 2>&1; echo rc=$?); has "$O" "INVALID_BASELINE_LISTENER" && ok "listen probe: invalid baseline '$BADP' refused (no socket needed)" || bad "listen invalid $BADP" "$O"; done; fi
# 29 a stop that fails half way starts the already stopped consumers again (2026-12-27)
SF='eval "__orig_$(declare -f systemctl)"; systemctl() { if [ "$1" = stop ] && [ "$2" = rem.service ]; then return ${SRC:-1}; fi; __orig_systemctl "$@"; }'
O=$(run "$SF"'; stop_all; echo rc=$?; cat $ST | cut -d" " -f1,2; ls $LC_DIR')
has "$O" "LC_STOP_FAILED rem.service" && has "$O" "LC_STOP_REVERTED" && has "$O" "rc=1" && has "$O" "^k1.service active" && has "$O" "^dc.service active" && ! has "$O" "tx.open" && ok "failed stop: consumers run again, the stop is still reported as failed" || bad "stop revert" "$O"
O=$(run "$SF"'; SRC=0; stop_all; echo rc=$?; cat $ST | cut -d" " -f1,2')
has "$O" "LC_STILL_RUNNING rem.service" && has "$O" "rc=1" && has "$O" "^k1.service active" && ok "a unit that ignores the stop is noticed before anything is changed" || bad "stop ignored" "$O"
O=$(run "$SF"'; printf "#!/bin/sh\nexit 1\n" > $LC_PROBE_DIR/dc.service.probe; chmod +x $LC_PROBE_DIR/dc.service.probe; stop_all; echo rc=$?; ls $LC_DIR')
has "$O" "LC_STOP_REVERT_FAILED" && has "$O" "rc=9" && has "$O" "tx.open" && ok "failed stop + failed restart: transaction kept for lc_recover, nothing claimed" || bad "stop revert fail" "$O"
O=$(run 'stop_all >/dev/null; BUNDLE_ID=b2; stop_all; echo rc=$?; cat $ST | grep "^k1" | cut -d" " -f1,2')
has "$O" "rc=20" && ! has "$O" "LC_STOP_INCOMPLETE" && has "$O" "k1.service inactive" && ok "a refused begin never starts units of a foreign transaction" || bad "refused begin" "$O"
# 30 a unit that is just stopping (half of a restart) is not recorded as inactive
O=$(run 'setf k1.service 2 deactivating; stop_all; echo rc=$?; ls $LC_DIR | grep -c tx; cat $ST | grep "^dc" | cut -d" " -f1,2')
has "$O" "LC_STATUS_UNKNOWN k1.service (deactivating)" && has "$O" "rc=22" && has "$O" "dc.service active" && ok "deactivating at begin: refused, nothing stopped" || bad "deactivating" "$O"
# 31 a required function that cannot be observed before the change aborts before any stop
O=$(run 'LC_REQUIRE_PROBES="k1.service"; printf "#!/bin/sh\nexit 0\n" > $LC_PROBE_DIR/k1.service.probe; chmod +x $LC_PROBE_DIR/k1.service.probe; stop_all; echo rc=$?; cat $ST | grep "^k1" | cut -d" " -f1,2; ls $LC_DIR | grep -c tx')
has "$O" "LC_BASELINE_EMPTY k1.service (required" && has "$O" "rc=22" && has "$O" "k1.service active" && ok "required probe with empty baseline: refused, nothing stopped" || bad "required baseline" "$O"
O=$(env $PX LC_WORKER_WAIT=0 bash $PB/w.probe baseline 2>&1; echo rc=$?); [ "$(echo "$O" | head -1)" = journal ] && has "$O" rc=0 && ok "worker probe: baseline answers at once (it used to run into the 20 s limit and record nothing)" || bad "worker baseline" "$O"
# 32 service behind several addresses: siblings of the same host count, other hosts do not
cat > $PB/bin/getent <<'EOS'
#!/bin/bash
[ "$2" = api.test ] && printf '%s STREAM\n' 1.2.3.4 1.2.3.5 2001:db8::1; [ "$2" = other.test ] && echo "9.9.9.9 STREAM"; exit 0
EOS
chmod +x $PB/bin/getent; printf 'api.test\nother.test\nbad;host\n' > $PB/y.service.hosts
O=$(env $PX FAKE_UNIT=y FAKE_EST=443 bash $PB/y.service.probe baseline 2>&1)
[ "$(echo "$O" | tr '\n' ' ')" = "1.2.3.4:443 1.2.3.5:443 [2001:db8::1]:443 " ] && ok "established probe: baseline holds all addresses of the connected host, none of other hosts" || bad "siblings" "$O"
SIB=$O; O=$(env $PX FAKE_UNIT=y FAKE_EST=443 FAKE_PEER=1.2.3.5 LC_BASELINE="$SIB" bash $PB/y.service.probe 2>&1; echo rc=$?); has "$O" rc=0 && ok "established probe: reconnect to a sibling address accepted" || bad "sibling ok" "$O"
for q in "9.9.9.9 443" "1.2.3.5 22"; do set -- $q; O=$(env $PX FAKE_UNIT=y FAKE_EST=$2 FAKE_PEER=$1 LC_BASELINE="$SIB" bash $PB/y.service.probe 2>&1; echo rc=$?); has "$O" rc=1 && ok "established probe: $1:$2 is not accepted" || bad "sibling neg $q" "$O"; done
O=$(env $PX FAKE_UNIT=y FAKE_EST=443 FAKE_PEER=7.7.7.7 bash $PB/y.service.probe baseline 2>&1); [ -z "$O" ] && ok "established probe: a connection to another host is no baseline when the hosts are named" || bad "sibling foreign" "$O"
# 33 Codex m-cbfe6b7f: unchecked inventory write, unsafe retry, exit code
O=$(run 'printf() { case "$*" in *k1.service*active*) return 1;; esac; builtin printf "$@"; }; stop_all; echo rc=$?; cat $ST | grep "^dc\|^k1" | cut -d" " -f1,2; ls $LC_DIR | grep -c tx')
has "$O" "LC_WRITE_FAILED units" && ! has "$O" "rc=0" && has "$O" "dc.service active" && has "$O" "k1.service active" && ok "unit record that cannot be written: refused, nothing stopped, no transaction" || bad "units write" "$O"
O=$(run 'stop_all >/dev/null; setf off.service 2 active; setf dc.service 2 active; stop_all; echo rc=$?; cat $ST | cut -d" " -f1,2 | tr "\n" ";"; restart_all; echo rc2=$?; cat $ST | cut -d" " -f1,2 | tail -7')
has "$O" "LC_ADOPT_OPEN_TX" && has "$O" "rc=0" && has "$O" "off.service inactive;" && has "$O" "dc.service inactive;" && has "$O" "rc2=0" && ok "retry stops every listed consumer again, also one that was inactive at begin" || bad "retry" "$O"
O=$(run 'stop_all >/dev/null; echo "new.service active service no enabled" >> $ST; eval "__u_$(declare -f units)"; units() { __u_units; echo new.service; }; stop_all; echo rc=$?; ls $LC_DIR')
has "$O" "LC_CONSUMER_SET_CHANGED new.service" && has "$O" "rc=22" && has "$O" "tx.open" && ok "retry with a consumer the transaction does not know: refused" || bad "retry set" "$O"
O=$(run 'LC_PROBE_DIR=$W/pp; mkdir -p $LC_PROBE_DIR; echo x | lc_put_probe a.probe 700; echo rc=$?; lc__lock; echo x | lc_put_probe a.probe 700; echo rc2=$?; stat -c %a $LC_PROBE_DIR/a.probe; ls $LC_PROBE_DIR | grep -c tmp')
has "$O" "LC_NOT_LOCKED" && has "$O" "rc=1" && has "$O" "rc2=0" && has "$O" "^700" && ok "probes are only installed under the lock, atomically" || bad "put probe" "$O"
O=$(run 'eval "$(python3 -I -c "import sys; sys.path.insert(0, \"$HERE\"); import bundle_lib; print([l for l in bundle_lib.shell_block(\"t\").splitlines() if l.startswith(\"gated_stop\")][0])")"; stop_all() { return 9; }; (gated_stop); echo rc=$?; stop_all() { return 1; }; (gated_stop); echo rc2=$?')
has "$O" "rc=8" && has "$O" "rc2=1" && ok "bundles exit 8 when consumers may be down, not the harmless code" || bad "gated stop" "$O"
# 34 Codex m-e8a0c35e: the automatic rollback refuses a consumer the transaction does not know
NEW='echo "new.service active service no enabled" >> $ST; eval "__u_$(declare -f units)"; units() { __u_units; echo new.service; }'
O=$(run "stop_all >/dev/null; $NEW"'; lc_requiesce; echo rc=$?; cat $ST | grep "^new" | cut -d" " -f1,2; ls $LC_DIR')
has "$O" "LC_CONSUMER_SET_CHANGED new.service" && has "$O" "rc=22" && has "$O" "tx.open" && ok "rollback with an unknown running consumer: refused, no file may be replaced underneath it" || bad "requiesce set" "$O"
O=$(run 'eval "__orig_$(declare -f systemctl)"; eval "__u_$(declare -f units)"; units() { __u_units; [ -e $W/late ] && echo new.service; :; }; rm -f $W/late; systemctl() { [ "$1" = stop ] && [ ! -e $W/late ] && { echo "new.service active service no enabled" >> $ST; : > $W/late; }; __orig_systemctl "$@"; }; stop_all; echo rc=$?; cat $ST | grep "^k1" | cut -d" " -f1,2; rm -f $W/late')
has "$O" "LC_CONSUMER_SET_CHANGED new.service" && ! has "$O" "rc=0" && has "$O" "LC_STOP_REVERTED" && has "$O" "k1.service active" && ok "consumer that appears during the stop: refused, the others run again" || bad "late consumer" "$O"
# 35 Codex m-9afa4e91: a failed or empty discovery never reads as "no consumers"
for M in 'units() { echo k1.service; return 1; }' 'units() { :; }' 'units() { return 1; }'; do
  O=$(run "$M"'; stop_all; echo rc=$?; cat $ST | grep "^k1" | cut -d" " -f1,2; ls $LC_DIR | grep -c tx'); has "$O" "LC_DISCOVERY_FAILED\|LC_NO_UNITS" && has "$O" "rc=22" && has "$O" "k1.service active" && [ "$(echo "$O" | tail -1)" = 0 ] && ok "discovery '$M' at begin: refused, nothing stopped" || bad "discovery begin" "$O"
  O=$(run "stop_all >/dev/null; $M"'; lc_requiesce; echo rc=$?; ls $LC_DIR'); has "$O" "LC_DISCOVERY_FAILED\|LC_NO_UNITS" && has "$O" "rc=22" && has "$O" "tx.open" && ok "discovery '$M' at rollback: refused, transaction kept" || bad "discovery rollback" "$O"
done
LIB=$HERE/../order-chain/install/lib_runtime_consumers.sh; mkdir -p $W/pr/1 $W/pr/7; printf 'node\0/rt/dist/a.js\0' > $W/pr/7/cmdline; echo '0::/system.slice/a.service' > $W/pr/7/cgroup; printf 'init\0' > $W/pr/1/cmdline
O=$(bash -c ". $LIB; RT=/rt PROC=$W/pr CONSUMER_SELF_PID=1 runtime_consumers; echo rc=\$?; RT=/rt PROC=$W/none runtime_consumers; echo rc2=\$?; RT= PROC=$W/pr CONSUMER_SELF_PID=1 runtime_consumers; echo rc3=\$?" 2>&1)
has "$O" "^a.service" && has "$O" "rc=0" && has "$O" "rc2=1" && has "$O" "rc3=1" && ok "consumer discovery: finds by command line, unreadable /proc or missing runtime path is a failure" || bad "discovery lib" "$O"
O=$(run 'eval "$(declare -f units | sed "1s/units/units0/")"; units() { echo "bash: /proc/4711/cmdline: No such file" >&2; units0; }; stop_all; echo rc=$?; restart_all; echo rc2=$?'); has "$O" "rc=0" && has "$O" "rc2=0" && ! has "$O" "LC_UNIT_NAME_INVALID" && ok "a message on stderr during discovery never becomes a unit name" || bad "discovery stderr" "$O"
# 36 found live 2026-12-30 while preparing the gate package
O=$(run 'setf k1.service 5 disabled; stop_all >/dev/null; [ "$(f k1.service 2)" = inactive ] || echo NOTSTOPPED; restart_all; echo rc=$?; cat $ST | grep "^k1" | cut -d" " -f1,2')
has "$O" "START k1.service" && has "$O" "rc=0" && has "$O" "k1.service active" && ! has "$O" "ADMIN_DECISION" && ok "a unit that ran with autostart off before the change is started again" || bad "disabled before" "$O"
O=$(run 'stop_all >/dev/null; setf k1.service 5 disabled; restart_all; echo rc=$?; cat $ST | grep "^k1" | cut -d" " -f1,2')
has "$O" "ADMIN_DECISION_RESPECTED k1.service" && has "$O" "rc=3" && has "$O" "k1.service inactive" && ok "a unit disabled DURING the change stays off (admin decision)" || bad "disabled during" "$O"
O=$(run 'setf k1.service 5 masked; stop_all; echo rc=$?; cat $ST | grep "^k1" | cut -d" " -f1,2; ls $LC_DIR | grep -c tx')
has "$O" "LC_NOT_RESTARTABLE k1.service" && has "$O" "rc=22" && has "$O" "k1.service active" && [ "$(echo "$O" | tail -1)" = 0 ] && ok "a running unit that could not be started again: refused, nothing stopped" || bad "masked before" "$O"
O=$(run 'printf "#!/bin/sh\n[ \"\$1\" = baseline ] && { echo x; exit 0; }\nexit 1\n" > $LC_PROBE_DIR/k1.service.probe; chmod +x $LC_PROBE_DIR/k1.service.probe; stop_all; echo rc=$?; cat $ST | grep "^k1" | cut -d" " -f1,2; ls $LC_DIR | grep -c tx')
has "$O" "LC_PROBE_FAILS_BEFORE_CHANGE k1.service" && has "$O" "rc=22" && has "$O" "k1.service active" && [ "$(echo "$O" | tail -1)" = 0 ] && ok "a check that rejects the unchanged service: refused, nothing stopped" || bad "probe before" "$O"
if [ -n "$PORT" ]; then O=$(env $PX FAKE_ADDR='*' FAKE_PORT=$PORT LC_BASELINE="*:$PORT" bash $PB/x.service.probe 2>&1; echo rc=$?); has "$O" rc=0 && ok "listen probe: wildcard listener is asked on loopback" || bad "listen wildcard" "$O"
O=$(env $PX FAKE_PORT=$PORT LC_BASELINE="100.64.0.9:$PORT" bash $PB/x.service.probe 2>&1; echo rc=$?); has "$O" "BASELINE_LISTENER_MISSING" && ok "listen probe: same port on another address than before is refused" || bad "listen address" "$O"; fi
O=$(run 'printf "#!/bin/sh\n[ \"\$1\" = baseline ] && { echo x; exit 0; }\n[ -n \"\$LC_RESTORE_SINCE\" ] || exit 0\nn=\$(cat $W/tries 2>/dev/null || echo 0); echo \$((n+1)) > $W/tries; [ \$n -ge 3 ]\n" > $LC_PROBE_DIR/k1.service.probe; chmod +x $LC_PROBE_DIR/k1.service.probe; export LC_PROBE_WAIT=5; unset -f sleep; LC_SETTLE=0.3; stop_all >/dev/null; restart_all; echo rc=$?')
has "$O" "PROBE_OK k1.service" && has "$O" "rc=0" && ok "a service that answers only on the fourth question is accepted within the waiting time" || bad "slow start" "$O"
# 37 Codex m-3bb3e804: the time budget holds with real clock time, also when every check hangs
O=$(run 'for u in k1.service dc.service rem.service tm.timer; do printf "#!/bin/sh\n[ \"\$1\" = baseline ] && { echo x; exit 0; }\n[ -n \"\$LC_RESTORE_SINCE\" ] && exec /bin/sleep 60\nexit 0\n" > $LC_PROBE_DIR/$u.probe; chmod +x $LC_PROBE_DIR/$u.probe; done; LC_T_RESTORE=3 LC_PROBE_WAIT=40; stop_all >/dev/null; t=$SECONDS; restart_all; echo rc=$? took=$((SECONDS-t))')
S=$(echo "$O" | sed -n 's/.*took=//p'); has "$O" "rc=1" && [ -n "$S" ] && [ "$S" -le 4 ] && [ "$(echo "$O" | grep -cE "PROBE_FAILED|NOT_CHECKED")" = 4 ] && ok "four hanging checks end within the budget of the restore ($S s, budget 3 s)" || bad "restore budget" "$O"
O=$(run 'printf "#!/bin/sh\nexec /bin/sleep 60\n" > $LC_PROBE_DIR/k1.service.probe; chmod +x $LC_PROBE_DIR/k1.service.probe; LC_REQUIRE_PROBES=k1.service LC_T_BEGIN=2; t=$SECONDS; stop_all; echo rc=$? took=$((SECONDS-t)); cat $ST | grep "^k1" | cut -d" " -f1,2')
S=$(echo "$O" | sed -n 's/.*took=//p'); has "$O" "rc=22" && [ -n "$S" ] && [ "$S" -le 3 ] && has "$O" "k1.service active" && ok "a hanging check at begin: refused within the budget, nothing stopped" || bad "begin budget" "$O"
[ $((20+20+90+20+90)) -le 250 ] && grep -q '^LC_T_BEGIN=${LC_T_BEGIN:-20}; LC_T_STOP=${LC_T_STOP:-20}; LC_T_RESTORE=${LC_T_RESTORE:-90};' $HERE/lifecycle.sh && ok "sum of the default budgets stays below the 300 s of the executor" || bad "budget sum"
# Codex m-01db2a59: with an expired budget nothing is called any more, and a unit that stays down costs no retries
O=$(run 'setf k1.service 2 inactive; stop_all >/dev/null; unset -f sleep; LC_T_RESTORE=0; t=$SECONDS; restart_all; echo rc=$? took=$((SECONDS-t)); [ -e $LC_DIR/tx.open ] && echo KEPT')
S=$(echo "$O" | sed -n 's/.*took=//p'); has "$O" "rc=1" && has "$O" KEPT && [ -n "$S" ] && [ "$S" -le 1 ] && ! has "$O" "PROBE_OK" && ok "restore without any time left: fails closed at once, transaction stays open" || bad "expired budget" "$O"
[ "$(grep -vE '^\s*#' $HERE/lifecycle.sh | grep -oE '(^|[^_a-z"])(systemctl|journalctl) [a-z-]' | wc -l)" = 1 ] && ok "every systemctl and journalctl call goes through the time limit" || bad "uncapped call" "$(grep -nE '(systemctl|journalctl) [a-z-]' $HERE/lifecycle.sh | cut -c1-160)"
O=$(run 'for u in dc.service k1.service rem.service tm.timer; do printf "#!/bin/sh\n[ \"\$1\" = baseline ] && { echo x; exit 0; }\n[ -n \"\$LC_RESTORE_SINCE\" ] && /bin/sleep 1.2\nexit 0\n" > $LC_PROBE_DIR/$u.probe; chmod +x $LC_PROBE_DIR/$u.probe; done; stop_all >/dev/null; LC_T_RESTORE=3; restart_all; echo rc=$?')
has "$O" "PROBE_OK" && has "$O" "NOT_CHECKED" && has "$O" "rc=1" && ! has "$O" "LC_RESTORED_AND_VERIFIED" && ok "time runs out after the first units answered well: the rest is reported as not checked, no success" || bad "late timeout" "$O"
# Codex m-73a5f097: one query without an answer during verification (the start before it was fine)
Q='eval "$(declare -f systemctl | sed "1s/systemctl/systemctl0/")"; systemctl() { if [ -e $W/hang ] && [ "$1" = "$HQ" ] && [ "${@: -1}" = k1.service ]; then n=$(cat $W/hang); echo $((n+1)) > $W/hang; [ $n -lt ${HF:-0} ] || return 137; fi; systemctl0 "$@"; }'
O=$(run "HQ=cat HF=1; $Q"'; stop_all >/dev/null; echo 0 > $W/hang; restart_all; echo rc=$?'); rm -f $W/hang
has "$O" "NOT_CHECKED k1.service" && has "$O" "rc=1" && ! has "$O" "LC_RESTORED_AND_VERIFIED" && ok "no answer from systemd during verification: no success" || bad "silent skip" "$O"
O=$(run "HQ=is-enabled; $Q"'; stop_all >/dev/null; echo 0 > $W/hang; restart_all; echo rc=$?; cat $ST | grep "^k1" | cut -d" " -f1,2'); rm -f $W/hang
has "$O" "LC_STATUS_UNKNOWN k1.service" && has "$O" "rc=1" && has "$O" "k1.service inactive" && ok "unknown enablement: not started, reported, no success" || bad "enablement unknown" "$O"
O=$(run "HQ=show; $Q"'; echo 0 > $W/hang; stop_all; echo rc=$?; cat $ST | grep "^k1" | cut -d" " -f1,2'); rm -f $W/hang
has "$O" "rc=22" && has "$O" "k1.service active" && ok "type not readable at begin: refused, nothing stopped" || bad "type unknown" "$O"
# 19b stdio probe (found live 2027-01-02: a service without any port was asked for its port, the deployment refused before anything was stopped)
SB=$W/stdio; mkdir -p $SB/bin $SB/proc/77; cp $HERE/probes/stdio.probe $SB/z.service.probe; echo "1000.00 1.0" > $SB/proc/uptime; printf 'Name:\tnode\nUid:\t986\t986\t986\t986\n' > $SB/proc/77/status; printf 'node\0dist/index.js\0' > $SB/proc/77/cmdline
st() { echo "77 (no de) x) S 1 77 77 0 -1 4194560 1 0 0 0 1 1 0 0 20 0 11 0 $1 5 6" > $SB/proc/77/stat; }; HZ=$(getconf CLK_TCK); st $((900*HZ))
cat > $SB/bin/systemctl <<'EOS'
#!/bin/bash
[ -n "${F_FAIL:-}" ] && exit 1
case "$*" in *MainPID*) echo "${F_PID-77}";; *SubState*) echo "${F_SUB-running}";; esac
EOS
chmod +x $SB/bin/systemctl; z() { env PATH=$SB/bin:$PATH PROC_ROOT=$SB/proc "$@" 2>&1; echo rc=$?; }; BL=$(z bash $SB/z.service.probe baseline | head -1)
[[ "$BL" =~ ^uid:986:cmd:[0-9a-f]{64}$ ]] && ok "stdio probe: baseline records account and command" || bad "stdio baseline" "$BL"
O=$(z LC_BASELINE=$BL bash $SB/z.service.probe); has "$O" rc=0 && ok "stdio probe: same command, same account, steady => accepted" || bad "stdio positive" "$O"
for c in "F_SUB=auto-restart:NOT_RUNNING" "F_PID=0:OTHER_PROCESS" "F_PID=78:OTHER_PROCESS" "F_FAIL=1:NOT_RUNNING"; do O=$(z LC_BASELINE=$BL ${c%%:*} bash $SB/z.service.probe); has "$O" "${c##*:}" && has "$O" rc=1 && ok "stdio probe refuses ${c%%:*}" || bad "stdio ${c%%:*}" "$O"; done
for c in "$((998*HZ)):NOT_STEADY_YET" "$((99501*HZ/100)):NOT_STEADY_YET" "x:START_TIME_UNKNOWN"; do st "${c%%:*}"; O=$(z LC_BASELINE=$BL bash $SB/z.service.probe); has "$O" "${c##*:}" && has "$O" rc=1 && ok "stdio probe refuses start time '${c%%:*}'" || bad "stdio start ${c%%:*}" "$O"; done
st $((995*HZ)); O=$(z LC_BASELINE=$BL bash $SB/z.service.probe); has "$O" rc=0 && ok "stdio probe: exactly five seconds are enough" || bad "stdio 5s" "$O"; rm $SB/proc/77/stat; O=$(z LC_BASELINE=$BL bash $SB/z.service.probe); has "$O" START_TIME_UNKNOWN && ok "stdio probe: unreadable start time is refused" || bad "stdio no stat" "$O"; st $((900*HZ))
O=$(z bash $SB/z.service.probe); has "$O" NO_BASELINE && has "$O" rc=1 && ok "stdio probe: no baseline => fail closed" || bad "stdio nobaseline" "$O"
for c in F_SUB=auto-restart F_PID=0 F_PID=78 F_FAIL=1; do O=$(z $c bash $SB/z.service.probe baseline); [ "$O" = rc=0 ] && ok "stdio probe: nothing observable => empty baseline ($c)" || bad "stdio empty baseline $c" "$O"; done
printf 'node\0other.js\0' > $SB/proc/77/cmdline; O=$(z LC_BASELINE=$BL bash $SB/z.service.probe); has "$O" OTHER_PROCESS && ok "stdio probe: another command is refused" || bad "stdio other command" "$O"
: > $SB/proc/77/cmdline; O=$(z bash $SB/z.service.probe baseline); [ "$O" = rc=0 ] && ok "stdio probe: an empty command line is no baseline" || bad "stdio empty cmdline" "$O"
# 19c established probe: the harmless start line of the live service, and the same words in lines that are errors
L0='{"time":"2027-01-02T10:36:13.69+01:00","level":"INFO","msg":"tunnel-client startup summary","command":"env NYXA_AUTHORITY_LIFECYCLE_DIR=/x node /y","http":"fail_open disconnect"}'
e() { env $PX FAKE_UNIT=y FAKE_EST=443 LC_BASELINE=1.2.3.4:443 LC_RESTORE_CURSOR=C1 FAKE_LOG_NEW="$1" bash $PB/y.service.probe 2>&1; echo rc=$?; }
O=$(e "$L0"); has "$O" rc=0 && ok "established probe: the start summary with such words is no error" || bad "est info" "$O"
for x in "$(echo "$L0" | sed 's/INFO/WARN/')" '{"time":"t","level":"INFO","msg":"authentication failed"}' "$(echo "$L0" | sed 's/startup summary/x/')" "$(echo "$L0" | sed 's/INFO/ERROR/')" "peer disconnect" "$L0"$'\n''{"time":"t","level":"ERROR","msg":"ECONNREFUSED"}' 'text "level":"INFO", unauthorized'; do O=$(e "$x"); has "$O" ERROR_IN_JOURNAL && has "$O" rc=1 && ok "established probe refuses: ${x: -40}" || bad "est error line" "$O"; done
# 20 production variant of the limit bundle (built without --test-root; only static properties, nothing is executed)
PROD=$W/prod-limit.sh
if python3 -I $HERE/../agent-mailbox/install/build_mailbox_limit_bundle.py $PROD >/dev/null 2>&1; then
  bash -n $PROD && ok "production limit bundle: shell syntax valid" || bad "prod syntax"
  grep -q '^restore() {.*lc_requiesce && restore_file' $PROD && ok "production bundle re-quiesces consumers before an automatic rollback replaces the file" || bad "prod requiesce"
  ! grep -q 'systemctl cat "\$u" >/dev/null 2>&1 && echo "\$u"' $PROD && grep -q '^units() ' $PROD && ok "production bundle does not drop missing units from the consumer list" || bad "prod units filter"
  [ "$(grep -c 'lc_put_probe .*\.probe 700 || exit 7$' $PROD)" = 5 ] && [ "$(grep -n '^LC_PROBE_DIR=.*lc__lock' $PROD | cut -d: -f1)" -lt "$(grep -n 'base64 -d | lc_put_probe' $PROD | head -1 | cut -d: -f1)" ] && grep -q 'LC_REQUIRE_PROBES=' $PROD && grep -q 'lc_requiesce()' $PROD && grep -q 'lc__bundle_ok()' $PROD && ok "production bundle embeds lifecycle.sh (recovery checks), all five probes and requires them" || bad "prod embed"
  grep -q '^rollback_die() ' $PROD && ! grep -q '{ restore; die ' $PROD && ok "production bundle: install/hash failures use rollback_die (never claims 'restored' when the restore failed)" || bad "prod rollback_die"
  grep -q 'lc_verify_active || exit 1' $PROD && ok "production bundle: --verify checks the units that were active before the change" || bad "prod verify_active"
else bad "production limit bundle could not be built"; fi
echo "$N checks passed/evaluated, $SK skipped"; [ $FAIL = 0 ] && echo "LIFECYCLE PASS$([ "$SK" -gt 0 ] && echo " ($SK skipped, see SKIP lines)")" || { echo "LIFECYCLE FAIL"; exit 1; }
