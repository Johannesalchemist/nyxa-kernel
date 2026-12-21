#!/bin/bash
# Regression test (2026-12-21 finding: bundle stopped consumers and did not restart them) for lib_consumer_lifecycle.sh with a fake systemctl.
set -u; HERE=$(cd "$(dirname "$0")" && pwd); W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; FAIL=0
ok() { echo "PASS $1"; }; bad() { echo "FAIL $1"; FAIL=1; }
cat > "$W/env.sh" <<'EOS'
ST=$W/state; CL=$W/persist/consumers.stoplist; RESTART_SETTLE=0
reset() { printf '%s\n' "k1 active service success" "dc active service success" "off inactive service success" "ow inactive oneshot success" "tm active timer success" > $ST; rm -rf $W/persist; }
g() { awk -v u="$1" -v f="$2" '$1==u{print $f}' $ST; }
set_() { awk -v u="$1" -v f="$2" -v v="$3" '$1==u{$f=v}1' $ST > $ST.n; mv $ST.n $ST; }
systemctl() { case "$1" in
  cat) grep -q "^$2 " $ST ;;
  stop) shift; for u in "$@"; do set_ $u 2 inactive; done ;;
  restart) shift; for u in "$@"; do if [ "$(g $u 3)" = oneshot ]; then set_ $u 2 inactive; else set_ $u 2 active; fi; done ;;
  is-active) shift; q=0; [ "$1" = --quiet ] && { q=1; shift; }; s=$(g $1 2); [ $q = 0 ] && echo "$s"; [ "$s" = active ] ;;
  show) u=${@: -1}; case "$*" in *Type*) g $u 3 ;; *Result*) g $u 4 ;; esac ;;
  daemon-reload) : ;; esac; }
sleep() { :; }
# units(): fixed k1 + off + ow + tm; dc is discovered from running processes only (defect trigger)
units() { { echo k1; echo off; echo ow; echo tm; [ "$(g dc 2)" = active ] && echo dc; } | sort -u; }
. $HERE/lib_consumer_lifecycle.sh
EOS
run() { W=$W HERE=$HERE bash -c ". $W/env.sh; reset; $1" 2>&1; }
O=$(run 'stop_all >/dev/null; restart_all; echo "rc=$?"; cat $ST')
echo "$O" | grep -q "^dc active" && echo "$O" | grep -q "rc=0" && ok "discovered consumer (dc) restarted" || { bad "dc restart"; echo "$O"; }
echo "$O" | grep -q "^off inactive" && ok "originally inactive unit NOT activated" || bad "inactive unit activated"
echo "$O" | grep -q "^ow inactive" && echo "$O" | grep -q "rc=0" && ok "oneshot with Result=success not judged DOWN" || { bad "oneshot success"; echo "$O"; }
O=$(run 'set_ ow 4 failed; stop_all >/dev/null; restart_all >/dev/null; echo "rc=$?"')
echo "$O" | grep -q "rc=0" && ok "(oneshot recorded inactive is not restarted at all)" || bad "oneshot inactive handling"
O=$(run 'set_ ow 2 active; stop_all >/dev/null; set_ ow 4 failed; restart_all; echo "rc=$?"')
echo "$O" | grep -q "DOWN ow" && echo "$O" | grep -q "rc=1" && ok "failed oneshot detected as DOWN" || { bad "failed oneshot"; echo "$O"; }
O=$(run 'stop_all >/dev/null; stop_all >/dev/null; restart_all >/dev/null; echo "rc=$?"; cat $ST')
echo "$O" | grep -q "^dc active" && ok "interrupted run then second stop_all keeps dc recorded (merge, no overwrite)" || { bad "merge"; echo "$O"; }
O=$(run 'stop_all >/dev/null; [ -s $CL ] && echo LIST_PRESENT; BK=$W/bk; mkdir -p $BK; mv $BK $BK.auto-rolled-back; [ -s $CL ] && echo LIST_SURVIVES_BK_MOVE; restart_all >/dev/null; ls $CL.done.* >/dev/null 2>&1 && echo LIST_RETIRED_AFTER_SUCCESS')
echo "$O" | grep -q LIST_SURVIVES_BK_MOVE && echo "$O" | grep -q LIST_RETIRED_AFTER_SUCCESS && ok "list outside BK survives rollback/mv, retired only after verified success" || { bad "list persistence"; echo "$O"; }
O=$(run 'stop_all >/dev/null; set_ k1 2 inactive; eval "$(declare -f systemctl | sed "1s/systemctl/_sc/")"; systemctl() { [ "$1" = restart ] && return 0; _sc "$@"; }; restart_all >/dev/null; echo "rc=$?"; [ -s $CL ] && echo LIST_KEPT_ON_FAILURE')
echo "$O" | grep -q "rc=1" && echo "$O" | grep -q LIST_KEPT_ON_FAILURE && ok "failed restart returns 1 and keeps the list for recovery" || { bad "failure path"; echo "$O"; }
O=$(run 'stop_all >/dev/null; restart_all | tail -1')
echo "$O" | grep -q "separately" && ok "success message states function is verified separately" || bad "message"
# old pattern still demonstrably broken (discrimination)
O=$(run 'o_stop() { U=$(units | tr "\n" " "); systemctl stop $U; }; o_re() { U=$(units | tr "\n" " "); systemctl restart $U; }; o_stop; o_re; cat $ST')
echo "$O" | grep -q "^dc inactive" && ok "old pattern leaves dc down (test discriminates)" || bad "no discrimination"
grep -q "lib_consumer_lifecycle.sh" "$HERE/build_mailbox_limit_bundle.py" "$HERE/build_mailbox_v2_bundle.py" && ok "both builders embed the lifecycle lib" || bad "builders do not embed lib"
[ $FAIL = 0 ] && echo "CONSUMER_RESTART PASS" || { echo "CONSUMER_RESTART FAIL"; exit 1; }
