#!/bin/bash
# Controlled decommissioning of the one-shot Sophia shadow test (consumed 2026-11-20; timer kept failing at the binding read).
# Refuses unless the execution latch for the configured binding exists. Masks timer and service (reversible with --rollback),
# clears the failed state, writes a root-owned RETIRED note. Never deletes or modifies evidence, intake or executor files.
set -u; S=/var/lib/nyxa-sophia-shadow; OUT=/var/lib/nyxa-admin/reports/sophia-shadow-retire.txt; NOTE=$S/RETIRED
case "${1:-}" in
--apply)
  BID=$(node -e 'console.log(JSON.parse(require("fs").readFileSync(process.argv[1])).binding_id)' $S/executor.json) || exit 8
  [[ "$BID" =~ ^[0-9a-f-]{36}$ ]] || { echo RETIRE_BINDING_ID_INVALID; exit 8; }
  L=$S/evidence/execution-$BID.json
  [ -f "$L" ] && [ ! -L "$L" ] && [ "$(stat -c %u "$L")" = 0 ] || { echo RETIRE_REFUSED_NO_LATCH; exit 9; }
  {
    echo "at=$(date -u +%FT%TZ) binding=$BID"
    echo "latch: $(stat -c '%U:%G %a %s bytes %y' "$L") keys=$(node -e 'const j=JSON.parse(require("fs").readFileSync(process.argv[1]));console.log(Object.keys(j).join(",")+" status="+j.status)' "$L")"
    for f in $S/evidence/*.json; do [ "$f" = "$L" ] && continue
      echo "evidence $(basename $f): $(node -e 'const j=JSON.parse(require("fs").readFileSync(process.argv[1]));const pick=["status","ok","exit_code","exitCode","result","verdict","completed_at","finished_at"];console.log(Object.keys(j).join(",")+" | "+JSON.stringify(Object.fromEntries(pick.filter(k=>k in j&&typeof j[k]!=="object").map(k=>[k,j[k]]))))' "$f")"; done
    systemctl stop nyxa-sophia-shadow.timer 2>/dev/null; systemctl mask nyxa-sophia-shadow.timer nyxa-sophia-shadow.service
    systemctl reset-failed nyxa-sophia-shadow.service 2>/dev/null
    printf 'retired %s by admin bundle: one-shot shadow test consumed (latch %s); timer/service masked; evidence kept\n' "$(date -u +%FT%TZ)" "$(basename $L)" > $NOTE.tmp && chmod 0644 $NOTE.tmp && mv $NOTE.tmp $NOTE
    echo "timer=$(systemctl is-enabled nyxa-sophia-shadow.timer 2>&1) service=$(systemctl is-enabled nyxa-sophia-shadow.service 2>&1) failed=$(systemctl is-failed nyxa-sophia-shadow.service 2>&1)"
    echo RETIRED
  } > $OUT.tmp 2>&1; chgrp jo $OUT.tmp; chmod 0640 $OUT.tmp; mv $OUT.tmp $OUT; tail -2 $OUT;;
--verify)
  [ "$(systemctl is-enabled nyxa-sophia-shadow.timer 2>&1)" = masked ] && [ "$(systemctl is-enabled nyxa-sophia-shadow.service 2>&1)" = masked ] && [ -f $NOTE ] && ! systemctl is-failed --quiet nyxa-sophia-shadow.service || exit 1
  echo RETIRE_VERIFIED;;
--rollback) systemctl unmask nyxa-sophia-shadow.timer nyxa-sophia-shadow.service; rm -f $NOTE; echo RETIRE_ROLLED_BACK_timer_left_disabled;;
*) exit 2;;
esac
