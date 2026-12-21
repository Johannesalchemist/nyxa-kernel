# NYXA service lifecycle transactions (stop consumers -> change -> restore + verify). Sourced by root deployment bundles.
# Replaces the unlocked stop-list helper (Codex review m-b85b0737, 2026-12-21). Design rules:
#  * ONE transaction at a time, unique id, persistent state in $LC_DIR/tx.open; no merging of old and new transactions.
#  * flock held for the whole process lifecycle (begin, stop, restore, recover, rollback). A second process fails closed (LC_LOCK_BUSY).
#  * Atomic replacement + fsync of file and directory. Transaction files root-owned 0600, sealed by sha256 (tampering => refusal).
#  * Admin sovereignty: only units ACTIVE at begin are restored; units now masked/disabled-by-admin are not started and make the result NEEDS_ADMIN.
#  * Executor protection: units equal to $SELF are never stopped/started, regardless of what any file says.
#  * Fail closed: unknown/missing/invalid unit names are errors, never silently dropped; an empty restore set is only OK if the begin set had no active unit.
#  * Verification = unit active (bounded retries) AND a per-unit functional probe ($LC_PROBE_DIR/<unit>.probe); required units without probe FAIL.
# Needs from the caller: units() (one unit per line), optional SELF, optional BUNDLE_ID. Exit codes: 20 open transaction, 21 lock busy, 22 integrity.
LC_DIR=${LC_DIR:-/var/lib/nyxa-admin/lifecycle}; LC_UID=${LC_UID:-0}; LC_RETRIES=${LC_RETRIES:-10}; LC_SETTLE=${LC_SETTLE:-1}
LC_PROBE_DIR=${LC_PROBE_DIR:-/var/lib/nyxa-admin/lifecycle-probes}; LC_REQUIRE_PROBES=${LC_REQUIRE_PROBES:-}
LC_RE='^[A-Za-z0-9:_.@-]+\.(service|timer)$'
lc__crash() { [ "${LC_CRASH_AT:-}" = "$1" ] && { echo "LC_SIMULATED_CRASH $1"; kill -9 $$; }; return 0; }
lc__put() { # lc__put FILE  (content on stdin) atomic + fsync file + fsync dir, mode 0600
  local f=$1 d; d=$(dirname "$f"); local t="$f.tmp.$$"; ( umask 077; cat > "$t" ) || return 1; chmod 600 "$t"; sync "$t" 2>/dev/null; mv -f "$t" "$f" || return 1; sync "$d" 2>/dev/null; return 0; }
lc__lock() {
  [ -n "${LC_LOCKED:-}" ] && return 0
  [ -e "$LC_DIR" ] || install -d -m 0700 "$LC_DIR" || return 1; [ "$(stat -c %u:%a "$LC_DIR")" = "$LC_UID:700" ] || { echo "LC_DIR_NOT_PROTECTED $LC_DIR (expected owner $LC_UID mode 700; not changed automatically)"; return 22; }
  exec 9>>"$LC_DIR/lock" || return 1; flock -n 9 || { echo "LC_LOCK_BUSY (another lifecycle operation holds the lock)"; return 21; }
  LC_LOCKED=1; return 0; }
lc__state_get() { awk 'NR==1{print $1}' "$LC_DIR/tx.open/state" 2>/dev/null; }
lc__check_open() { # integrity of an open tx: ownership, mode, seal over units file, bundle id
  local d=$LC_DIR/tx.open f
  for f in "$d" "$d/units" "$d/state" "$d/meta"; do [ -e "$f" ] || { echo "LC_TX_INCOMPLETE $f"; return 22; }; [ "$(stat -c %u "$f")" = "$LC_UID" ] || { echo "LC_TX_FOREIGN_OWNER $f"; return 22; }; done
  for f in "$d/units" "$d/state" "$d/meta"; do [ "$(stat -c %a "$f")" = 600 ] || { echo "LC_TX_BAD_MODE $f"; return 22; }; done
  [ "$(awk 'NR==1{print $2}' "$d/state")" = "$(sha256sum "$d/units" | cut -d' ' -f1)" ] || { echo "LC_TX_SEAL_MISMATCH (units file changed after it was written)"; return 22; }
  return 0; }
lc__units_valid() { local u kind; while IFS=$'\t' read -r u kind _; do [ -z "$u" ] && continue; [[ "$u" =~ $LC_RE ]] || { echo "LC_UNIT_NAME_INVALID $u"; return 22; }; [ -n "${SELF:-}" ] && [ "$u" = "$SELF" ] && { echo "LC_SELF_IN_LIST $u"; return 22; }; case "$kind" in active|inactive) ;; *) echo "LC_UNIT_STATE_INVALID $u"; return 22;; esac; done < "$LC_DIR/tx.open/units"; return 0; }
lc__setstate() { printf '%s %s\n' "$1" "$(sha256sum "$LC_DIR/tx.open/units" | cut -d' ' -f1)" | lc__put "$LC_DIR/tx.open/state"; }
# ---- begin: record the exact pre-change state of every consumer, atomically as one transaction
lc_begin() {
  lc__lock || return $?
  if [ -e "$LC_DIR/tx.open" ]; then
    lc__check_open || return $?
    [ "$(cat "$LC_DIR/tx.open/meta" | sed -n 's/^bundle=//p')" = "${BUNDLE_ID:-none}" ] && [ "$(lc__state_get)" != BEGUN ] && { echo "LC_ADOPT_OPEN_TX $(sed -n 's/^id=//p' "$LC_DIR/tx.open/meta") (same bundle, consumers already stopped)"; return 0; }
    echo "LC_OPEN_TX_EXISTS $(sed -n 's/^id=//p' "$LC_DIR/tx.open/meta" 2>/dev/null): resolve explicitly with lc_recover or LC_ABANDON=<id> (no automatic merge)"; return 20
  fi
  local id new u st ty ra; id="$(date -u +%Y%m%dT%H%M%SZ)-$$-$RANDOM"; new="$LC_DIR/tx.new.$id"; mkdir -m 0700 "$new" || return 1
  { for u in $(units | sort -u); do
      [[ "$u" =~ $LC_RE ]] || { echo "LC_UNIT_NAME_INVALID $u" >&2; rm -rf "$new"; return 22; }
      [ -n "${SELF:-}" ] && [ "$u" = "$SELF" ] && continue
      systemctl cat "$u" >/dev/null 2>&1 || { echo "LC_UNIT_MISSING $u" >&2; rm -rf "$new"; return 22; }
      st=$(systemctl is-active "$u" 2>/dev/null); [ "$st" = active ] || st=inactive
      ty=$(systemctl show -p Type --value "$u" 2>/dev/null); ra=$(systemctl show -p RemainAfterExit --value "$u" 2>/dev/null)
      printf '%s\t%s\t%s\t%s\n' "$u" "$st" "${ty:-?}" "${ra:-no}"
    done; } > "$new/units" || { rm -rf "$new"; return 22; }
  chmod 600 "$new/units"; printf 'id=%s\nbundle=%s\nstarted=%s\npid=%s\n' "$id" "${BUNDLE_ID:-none}" "$(date -u +%FT%TZ)" "$$" > "$new/meta"; chmod 600 "$new/meta"
  printf 'BEGUN %s\n' "$(sha256sum "$new/units" | cut -d' ' -f1)" > "$new/state"; chmod 600 "$new/state"
  sync "$new/units" "$new/meta" "$new/state" 2>/dev/null; sync "$new" 2>/dev/null
  mv "$new" "$LC_DIR/tx.open" || return 1; sync "$LC_DIR" 2>/dev/null; lc__crash after_begin; echo "LC_BEGIN id=$id"; return 0; }
lc_stop() {
  lc__lock || return $?; lc__check_open || return $?; lc__units_valid || return $?
  lc__setstate STOPPING || return 1; local u kind n=0
  while IFS=$'\t' read -r u kind _; do [ "$kind" = active ] || continue; echo "STOP $u"; systemctl stop "$u" || { echo "LC_STOP_FAILED $u"; return 1; }; n=$((n+1)); lc__crash mid_stop; done < "$LC_DIR/tx.open/units"
  lc__setstate STOPPED; lc__crash after_stop; return 0; }
# ---- restore: start exactly the units that were active, respecting admin decisions, then verify with retries and functional probes
lc_probe_required() { local u=$1 p; for p in $LC_REQUIRE_PROBES; do [[ "$u" == $p ]] && return 0; done; return 1; }
lc__verify_one() { local u=$1 i; for i in $(seq 1 "$LC_RETRIES"); do systemctl is-active --quiet "$u" && break; sleep "$LC_SETTLE"; done
  systemctl is-active --quiet "$u" || { echo "DOWN $u"; return 1; }
  case "$u" in *.timer) local s=${u%.timer}.service; [ "$(systemctl is-active "$s" 2>/dev/null)" = failed ] && { echo "TIMER_TARGET_FAILED $s"; return 1; };; esac
  if [ -x "$LC_PROBE_DIR/$u.probe" ]; then
    for i in $(seq 1 "$LC_RETRIES"); do timeout 20 "$LC_PROBE_DIR/$u.probe" >/dev/null 2>&1 && { echo "PROBE_OK $u"; return 0; }; sleep "$LC_SETTLE"; done
    echo "PROBE_FAILED $u"; return 1
  elif lc_probe_required "$u"; then echo "PROBE_MISSING_FAIL_CLOSED $u"; return 1
  else echo "NO_PROBE_DEFINED $u (active only; function not proven)"; return 0; fi; }
lc_restore() {
  lc__lock || return $?; [ -e "$LC_DIR/tx.open" ] || { echo "LC_NO_OPEN_TX (nothing recorded)"; return 0; }
  lc__check_open || return $?; lc__units_valid || return $?
  local u kind ty ra rc=0 need=0 admin=0 ufs; lc__setstate RESTORING
  while IFS=$'\t' read -r u kind ty ra; do
    [ "$kind" = active ] || continue; need=$((need+1))
    if [ "$ty" = oneshot ] && [ "$ra" != yes ]; then echo "SKIP_ONESHOT $u (not restarted: would re-run work; its timer is restored separately)"; continue; fi
    systemctl cat "$u" >/dev/null 2>&1 || { echo "LC_UNIT_MISSING $u"; rc=1; continue; }
    ufs=$(systemctl is-enabled "$u" 2>/dev/null); case "$ufs" in masked*|disabled|failed) echo "ADMIN_DECISION_RESPECTED $u is-enabled=$ufs (not started)"; admin=1; continue;; esac
    if systemctl is-active --quiet "$u"; then echo "ALREADY_ACTIVE $u"; else echo "START $u"; systemctl start "$u" || { echo "LC_START_FAILED $u"; rc=1; }; fi
    lc__crash mid_restore
  done < "$LC_DIR/tx.open/units"
  while IFS=$'\t' read -r u kind ty ra; do [ "$kind" = active ] || continue; { [ "$ty" = oneshot ] && [ "$ra" != yes ]; } && continue
    systemctl cat "$u" >/dev/null 2>&1 || continue; ufs=$(systemctl is-enabled "$u" 2>/dev/null); case "$ufs" in masked*|disabled|failed) continue;; esac
    lc__verify_one "$u" || rc=1
  done < "$LC_DIR/tx.open/units"
  if [ $rc = 0 ] && [ $admin = 0 ]; then
    lc__setstate RESTORED_VERIFIED; local tid; tid=$(sed -n 's/^id=//p' "$LC_DIR/tx.open/meta"); install -d -m 0700 "$LC_DIR/done"
    mv "$LC_DIR/tx.open" "$LC_DIR/done/${tid:-tx}.verified" || { echo "LC_ARCHIVE_FAILED"; return 1; }; sync "$LC_DIR" 2>/dev/null
    echo "LC_RESTORED_AND_VERIFIED ($need units, functional probes as listed; units without probe are active-only)"; return 0; fi
  lc__setstate RESTORE_FAILED; [ $admin = 1 ] && { echo "LC_NEEDS_ADMIN (units deliberately disabled/masked were not started)"; [ $rc = 0 ] && rc=3; }
  echo "LC_RESTORE_INCOMPLETE: transaction stays open; re-run lc_recover (idempotent) after fixing the cause"; return $rc; }
lc_recover() { lc_restore; }
lc_abandon() { # explicit administrator resolution of an open transaction: LC_ABANDON must equal its id
  lc__lock || return $?; [ -e "$LC_DIR/tx.open" ] || return 0; local id; id=$(sed -n 's/^id=//p' "$LC_DIR/tx.open/meta" 2>/dev/null)
  [ -n "${LC_ABANDON:-}" ] && [ "$LC_ABANDON" = "$id" ] || { echo "LC_ABANDON_ID_MISMATCH (open id: $id)"; return 20; }
  install -d -m 0700 "$LC_DIR/done"; mv "$LC_DIR/tx.open" "$LC_DIR/done/$id.abandoned" && sync "$LC_DIR" 2>/dev/null; echo "LC_ABANDONED $id"; }
# compatibility names used by the bundles
stop_all() { lc_begin || return $?; lc_stop; }
restart_all() { lc_restore; }
