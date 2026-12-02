#!/bin/bash
# Controlled decommissioning of the one-shot Sophia shadow test (consumed 2026-11-20; timer kept failing at the binding read).
# Refuses unless the execution latch for the configured binding exists. Disables the timer, adds a service drop-in
# ConditionPathExists=!<RETIRED> (any later start is skipped, not failed), clears the failed state, writes the root-owned RETIRED note.
# (systemctl mask is not used: it refuses units whose files live in /etc/systemd/system.) Never deletes or modifies evidence, intake or executor files.
set -u; S=/var/lib/nyxa-sophia-shadow; OUT=/var/lib/nyxa-admin/reports/sophia-shadow-retire.txt; NOTE=$S/RETIRED
DROP=/etc/systemd/system/nyxa-sophia-shadow.service.d/90-retired.conf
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
    printf 'retired %s by admin bundle: one-shot shadow test consumed (latch %s); timer disabled, starts skipped; evidence kept\n' "$(date -u +%FT%TZ)" "$(basename $L)" > $NOTE.tmp && chmod 0644 $NOTE.tmp && mv $NOTE.tmp $NOTE
    mkdir -p $(dirname $DROP) && printf '[Unit]\nConditionPathExists=!%s\n' "$NOTE" > $DROP
    systemctl disable --now nyxa-sophia-shadow.timer 2>&1; systemctl daemon-reload; systemctl reset-failed nyxa-sophia-shadow.service 2>/dev/null
    systemctl start nyxa-sophia-shadow.service; echo "start_probe=$(systemctl show nyxa-sophia-shadow.service -p ConditionResult --value) result=$(systemctl show nyxa-sophia-shadow.service -p Result --value)"
    echo "timer=$(systemctl is-enabled nyxa-sophia-shadow.timer 2>&1)/$(systemctl is-active nyxa-sophia-shadow.timer 2>&1) failed=$(systemctl is-failed nyxa-sophia-shadow.service 2>&1)"
    echo RETIRED
  } > $OUT.tmp 2>&1; chgrp jo $OUT.tmp; chmod 0640 $OUT.tmp; mv $OUT.tmp $OUT; tail -2 $OUT;;
--verify)
  [ "$(systemctl is-enabled nyxa-sophia-shadow.timer 2>&1)" = disabled ] && ! systemctl is-active --quiet nyxa-sophia-shadow.timer && [ -f $NOTE ] && [ -f $DROP ] && \
    [ "$(systemctl show nyxa-sophia-shadow.service -p ConditionResult --value)" = no ] && ! systemctl is-failed --quiet nyxa-sophia-shadow.service || exit 1
  echo RETIRE_VERIFIED;;
--rollback) rm -f $DROP $NOTE; systemctl daemon-reload; echo RETIRE_ROLLED_BACK_timer_left_disabled;;
*) exit 2;;
esac
