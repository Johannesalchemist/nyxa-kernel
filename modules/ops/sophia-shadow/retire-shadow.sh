#!/bin/bash
# Controlled decommissioning of the CONSUMED one-shot Sophia shadow test only (latch 2026-11-20; afterwards the timer failed every
# few seconds at the binding read). Scope: nyxa-sophia-shadow.timer/.service; no other Sophia unit, no evidence, intake or executor
# file is modified. v2 after Codex REVIEW-RETIRE-1: no start probe (nothing can run the workload); every input is checked on the
# opened file (regular, not a link, root-owned, no group/other write, trusted root parent); the report contains fixed labels and
# normalised values only (no evidence keys or values); effective state is verified from systemd's loaded unit.
set -u; S=/var/lib/nyxa-sophia-shadow; NOTE=$S/RETIRED; R=/var/lib/nyxa-admin/reports; OUT=$R/sophia-shadow-retire.txt
DROP=/etc/systemd/system/nyxa-sophia-shadow.service.d/90-retired.conf
# effective condition: our drop-in must be the LAST file that touches Condition*= (a later drop-in could clear or override it)
effective_ok() {
  local last; last=$(systemctl show nyxa-sophia-shadow.service -p FragmentPath -p DropInPaths --value | tr ' ' '\n' | grep -v '^$' | \
    while read -r f; do grep -qE '^\s*Condition[A-Za-z]*=' "$f" 2>/dev/null && echo "$f"; done | tail -1)
  [ "$last" = "$DROP" ] && [ "$(grep -cE '^\s*Condition[A-Za-z]*=' $DROP)" = 1 ]
}
trusted_dir() { [ ! -L "$1" ] && [ -d "$1" ] && [ "$(stat -c %u "$1")" = 0 ] && [ $(( 0$(stat -c %a "$1") & 022 )) = 0 ]; }
case "${1:-}" in
--apply)
  trusted_dir $S && trusted_dir $S/evidence && trusted_dir $R || { echo RETIRE_UNTRUSTED_DIR; exit 9; }
  # binding id from the root config, checked on the same opened fd (O_NOFOLLOW, regular, root, 0600-ish)
  BID=$(node -e '
    const fs=require("fs"); const fd=fs.openSync(process.argv[1], fs.constants.O_RDONLY|fs.constants.O_NOFOLLOW);
    const st=fs.fstatSync(fd); if(!st.isFile()||st.uid!==0||(st.mode&0o022)||st.size>4096) process.exit(9);
    const id=JSON.parse(fs.readFileSync(fd)).binding_id; if(!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(id)) process.exit(9);
    process.stdout.write(id);' $S/executor.json) || { echo RETIRE_CONFIG_UNTRUSTED; exit 9; }
  L=$S/evidence/execution-$BID.json
  [ -f "$L" ] && [ ! -L "$L" ] && [ "$(stat -c %u "$L")" = 0 ] && [ $(( 0$(stat -c %a "$L") & 022 )) = 0 ] || { echo RETIRE_REFUSED_NO_LATCH; exit 9; }
  NEV=$(find $S/evidence -maxdepth 1 -type f | wc -l)
  # stop first, then pin the condition; nothing below starts the service
  systemctl disable --now nyxa-sophia-shadow.timer >/dev/null 2>&1; systemctl stop nyxa-sophia-shadow.service 2>/dev/null
  printf 'retired by admin bundle %s: one-shot shadow test consumed (latch present); timer disabled; service starts are condition-skipped; evidence kept\n' "$(date -u +%FT%TZ)" > $NOTE.tmp && chmod 0644 $NOTE.tmp && mv -f $NOTE.tmp $NOTE || exit 7
  mkdir -p "$(dirname $DROP)" && printf '[Unit]\nConditionPathExists=!%s\n' "$NOTE" > $DROP.tmp && mv -f $DROP.tmp $DROP || exit 7
  systemctl daemon-reload; systemctl reset-failed nyxa-sophia-shadow.service 2>/dev/null
  T=$(mktemp -p $R .retire.XXXXXX) || exit 7
  {
    echo "at=$(date -u +%FT%TZ)"
    echo "latch=present evidence_files=$NEV"
    echo "timer_enabled=$(systemctl is-enabled nyxa-sophia-shadow.timer 2>&1) timer_active=$(systemctl is-active nyxa-sophia-shadow.timer 2>&1)"
    echo "service_active=$(systemctl is-active nyxa-sophia-shadow.service 2>&1) service_failed=$(systemctl is-failed nyxa-sophia-shadow.service 2>&1)"
    echo "dropin_loaded=$(systemctl show nyxa-sophia-shadow.service -p DropInPaths --value | tr ' ' '\n' | grep -cx "$DROP") condition_effective=$(effective_ok && echo yes || echo no)"
    echo RETIRED
  } > $T; chgrp jo $T; chmod 0640 $T; mv -f $T $OUT; tail -1 $OUT;;
--verify)
  [ "$(systemctl is-enabled nyxa-sophia-shadow.timer 2>&1)" = disabled ] && ! systemctl is-active --quiet nyxa-sophia-shadow.timer && \
  ! systemctl is-active --quiet nyxa-sophia-shadow.service && ! systemctl is-failed --quiet nyxa-sophia-shadow.service && \
  [ -f $NOTE ] && [ ! -L $NOTE ] && [ "$(stat -c '%u %a' $NOTE)" = "0 644" ] && \
  systemctl show nyxa-sophia-shadow.service -p DropInPaths --value | tr ' ' '\n' | grep -qx "$DROP" && \
  grep -qx "ConditionPathExists=!$NOTE" $DROP && [ -z "$(systemctl list-jobs --no-legend 2>/dev/null | grep nyxa-sophia-shadow)" ] && \
  effective_ok || exit 1
  echo RETIRE_VERIFIED;;
--rollback) rm -f $DROP $NOTE; systemctl daemon-reload; echo RETIRE_ROLLED_BACK_timer_left_disabled;;
*) exit 2;;
esac
