# Consumer lifecycle (stop/restart) for runtime bundles. Needs units() (one unit per line). Embedded verbatim into bundles.
# Principles: restore exactly the services that were ACTIVE before the bundle (never activate originally inactive ones);
# the list is persisted OUTSIDE the bundle backup dir, merged (never overwritten) when a previous run was interrupted, and removed
# only after every recorded unit is verified; oneshot services are judged by their last Result, not by is-active.
# "Units active again" is NOT proof of application function - that needs a separate functional check by the caller.
CL=${CL:-/var/lib/nyxa-admin/consumers.stoplist}
_cl_state() { systemctl is-active "$1" 2>/dev/null || true; }
stop_all() {
  local u st new="$CL.new.$$" prev; mkdir -p "$(dirname "$CL")" || return 1; : > "$new" || return 1
  prev=$( [ -s "$CL" ] && cat "$CL" )
  for u in $(units | sort -u); do
    st=$(_cl_state "$u"); [ "$st" = active ] || { printf '%s\n' "$prev" | grep -qx "$u active" && st=active; }
    echo "$u $st" >> "$new"
  done
  # units only in an interrupted previous list stay recorded
  printf '%s\n' "$prev" | while read -r u st; do [ -n "$u" ] && ! grep -q "^$u " "$new" && echo "$u $st" >> "$new"; done
  mv -f "$new" "$CL" || return 1
  local A; A=$(awk '$2=="active"{print $1}' "$CL" | tr '\n' ' '); echo "STOP $A (recorded in $CL; not stopped: inactive units)"
  [ -z "$A" ] && return 0; systemctl stop $A
}
restart_all() {
  [ -s "$CL" ] || { echo "RESTART nothing recorded"; return 0; }
  local A u rc=0 res; A=$(awk '$2=="active"{print $1}' "$CL" | while read -r u; do systemctl cat "$u" >/dev/null 2>&1 && echo "$u"; done | tr '\n' ' ')
  echo "RESTART $A"; [ -z "$A" ] && { mv -f "$CL" "$CL.done.$(date -u +%s)"; return 0; }
  systemctl daemon-reload 2>/dev/null; systemctl restart $A || rc=1; sleep "${RESTART_SETTLE:-5}"
  for u in $A; do
    if systemctl is-active --quiet "$u"; then continue; fi
    if [ "$(systemctl show -p Type --value "$u" 2>/dev/null)" = oneshot ]; then
      res=$(systemctl show -p Result --value "$u" 2>/dev/null); [ "$res" = success ] && continue
    fi
    echo "DOWN $u"; rc=1
  done
  [ $rc = 0 ] && { mv -f "$CL" "$CL.done.$(date -u +%s)"; echo "UNITS_ACTIVE_AGAIN (application function is verified separately)"; }
  return $rc
}
