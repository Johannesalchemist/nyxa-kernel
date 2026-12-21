#!/bin/bash
# Regression test for the 2026-12-21 finding: a bundle stopped a process-discovered consumer (Desktop Commander) and never restarted it,
# because restart_all recomputed units() after the stop. Extracts the REAL stop_all/restart_all from the builders and runs them with a fake systemctl.
set -u; HERE=$(cd "$(dirname "$0")" && pwd); W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; FAIL=0
for B in build_mailbox_limit_bundle.py build_mailbox_v2_bundle.py; do
  python3 - "$HERE/$B" "$W/fn.sh" <<'PY'
import sys,re
t=open(sys.argv[1]).read()
out=[]
for l in t.splitlines():
    if l.startswith("stop_all() {{") or l.startswith("restart_all() {{"):
        out.append(l.split(chr(34)*3)[0].replace("{{","{").replace("}}","}").replace("\\\\n","\\n"))
open(sys.argv[2],"w").write("\n".join(out)+"\n")
PY
  [ "$(wc -l < "$W/fn.sh")" = 2 ] || { echo "FAIL $B: functions not found"; FAIL=1; continue; }
  # fake world: KNOWN unit k1 always exists; process-discovered unit dc exists only while "running" (discovery by process)
  cat > "$W/run.sh" <<'EOS'
BK=$W/bk; ST=$W/state; echo "k1 active" > $ST; echo "dc active" >> $ST
systemctl() { case "$1" in
  cat) grep -q "^$2 " $ST ;;
  stop) shift; for u in "$@"; do sed -i "s/^$u .*/$u inactive/" $ST; done ;;
  restart) shift; for u in "$@"; do grep -q "^$u " $ST && sed -i "s/^$u .*/$u active/" $ST; done ;;
  is-active) shift; [ "$1" = --quiet ] && shift; grep -q "^$1 active" $ST ;;
  daemon-reload) : ;; esac; }
sleep() { :; }
# units(): KNOWN + process-discovered; dc is discovered only while active (the defect), k1 is fixed
units() { { echo k1; grep "^dc active" $ST | cut -d" " -f1; } | sort -u; }
. $W/fn.sh
stop_all >/dev/null; grep -q "^dc inactive" $ST || echo NOT_STOPPED
restart_all >/dev/null; echo "rc=$?"; cat $ST
EOS
  OUT=$(W=$W bash -c "$(cat "$W/run.sh")" 2>&1)
  echo "$OUT" | grep -q "^dc active" && echo "$OUT" | grep -q "rc=0" && echo "PASS $B: discovered consumer restarted" || { echo "FAIL $B"; echo "$OUT"; FAIL=1; }
  # old behaviour must be detectable: units() recompute only -> dc not restarted
  OLD=$(W=$W bash -c "$(sed 's#^\. \$W/fn.sh#restart_all() { U=$(units | tr "\\n" " "); systemctl restart $U; }; stop_all() { U=$(units | tr "\\n" " "); systemctl stop $U; }#' "$W/run.sh")" 2>&1)
  echo "$OLD" | grep -q "^dc inactive" && echo "PASS $B: old pattern leaves dc down (test discriminates)" || { echo "FAIL $B: test does not discriminate"; echo "$OLD"; FAIL=1; }
done
# failure of one unit to come back must fail the restart
[ $FAIL = 0 ] && echo "CONSUMER_RESTART PASS" || { echo "CONSUMER_RESTART FAIL"; exit 1; }
