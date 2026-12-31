# NYXA service lifecycle transactions (stop consumers -> change -> restore + verify). Sourced by root deployment bundles.
# Replaces the unlocked stop-list helper (Codex review m-b85b0737, 2026-12-21). Design rules:
#  * ONE transaction at a time, unique id, persistent state in $LC_DIR/tx.open; no merging of old and new transactions.
#  * flock held for the whole process lifecycle (begin, stop, restore, recover, rollback). A second process fails closed (LC_LOCK_BUSY).
#  * Atomic replacement + fsync of file and directory. Transaction files root-owned 0600, sealed by sha256 (tampering => refusal).
#  * Admin sovereignty: only units ACTIVE at begin are restored; units masked or disabled SINCE begin are not started and make the result NEEDS_ADMIN.
#  * Executor protection: units equal to $SELF are never stopped/started, regardless of what any file says.
#  * Fail closed: unknown/missing/invalid unit names are errors, never silently dropped; an empty restore set is only OK if the begin set had no active unit.
#  * Persistence is checked: a failing fsync of file or directory aborts the operation BEFORE any consumer is stopped (Codex m-7074afd8 HIGH).
#  * Recovery validates state value and bundle membership (foreign/invalid transactions are refused unless LC_ALLOW_FOREIGN_BUNDLE=<exact bundle id>).
#  * Probes compare against a baseline recorded at begin (listening ports / remote ports), probe files are never judged by size (virtual cgroup files report 0).
#  * Verification = unit active (bounded retries) AND a per-unit functional probe ($LC_PROBE_DIR/<unit>.probe); required units without probe FAIL.
# Needs from the caller: units() (one unit per line), optional SELF, optional BUNDLE_ID. Exit codes: 20 open transaction, 21 lock busy, 22 integrity.
LC_DIR=${LC_DIR:-/var/lib/nyxa-admin/lifecycle}; LC_UID=${LC_UID:-0}; LC_RETRIES=${LC_RETRIES:-10}; LC_SETTLE=${LC_SETTLE:-1}
LC_PROBE_DIR=${LC_PROBE_DIR:-/var/lib/nyxa-admin/lifecycle-probes}; LC_REQUIRE_PROBES=${LC_REQUIRE_PROBES:-}
LC_RE='^[A-Za-z0-9:_.@-]+\.(service|timer)$'
lc__crash() { [ "${LC_CRASH_AT:-}" = "$1" ] && { echo "LC_SIMULATED_CRASH $1"; kill -9 $$; }; return 0; }
lc__put() { # lc__put FILE  (content on stdin) atomic + fsync file + fsync dir, mode 0600; ANY failure => non-zero
  local f=$1 d t; d=$(dirname "$f"); t="$f.tmp.$$"; ( umask 077; cat > "$t" ) || { rm -f "$t"; return 1; }; chmod 600 "$t" || { rm -f "$t"; return 1; }
  sync "$t" || { rm -f "$t"; echo "LC_SYNC_FAILED $t" >&2; return 1; }; mv -f "$t" "$f" || { rm -f "$t"; return 1; }; sync "$d" || { echo "LC_SYNC_FAILED $d" >&2; return 1; }; return 0; }
lc__lock() {
  [ -n "${LC_LOCKED:-}" ] && return 0
  [ -e "$LC_DIR" ] || install -d -m 0700 "$LC_DIR" || return 1; [ "$(stat -c %u:%a "$LC_DIR")" = "$LC_UID:700" ] || { echo "LC_DIR_NOT_PROTECTED $LC_DIR (expected owner $LC_UID mode 700; not changed automatically)"; return 22; }
  exec 9>>"$LC_DIR/lock" || return 1; flock -n 9 || { echo "LC_LOCK_BUSY (another lifecycle operation holds the lock)"; return 21; }
  LC_LOCKED=1; return 0; }
lc__state_get() { awk 'NR==1{print $1}' "$LC_DIR/tx.open/state" 2>/dev/null; }
lc__seal() { cat "$1/units" "$1/baseline" "$1/meta" 2>/dev/null | sha256sum | cut -d' ' -f1; }   # units + baseline + meta (tx id, bundle id): changing the owning bundle breaks the seal (Codex m-c853b3bb #2)
LC_STATES="BEGUN STOPPING STOPPED RESTORING RESTORE_FAILED RESTORED_VERIFIED"
lc__state_valid() { local s=$1 x; for x in $LC_STATES; do [ "$s" = "$x" ] && return 0; done; return 1; }
lc__check_open() { # integrity of an open tx: ownership, mode, seal over units file, bundle id
  local d=$LC_DIR/tx.open f
  for f in "$d" "$d/units" "$d/baseline" "$d/state" "$d/meta"; do [ -e "$f" ] || { echo "LC_TX_INCOMPLETE $f"; return 22; }; [ "$(stat -c %u "$f")" = "$LC_UID" ] || { echo "LC_TX_FOREIGN_OWNER $f"; return 22; }; done
  for f in "$d/units" "$d/baseline" "$d/state" "$d/meta"; do [ "$(stat -c %a "$f")" = 600 ] || { echo "LC_TX_BAD_MODE $f"; return 22; }; done
  [ "$(awk 'NR==1{print $2}' "$d/state")" = "$(lc__seal "$d")" ] || { echo "LC_TX_SEAL_MISMATCH (units/baseline changed after they were written)"; return 22; }
  lc__state_valid "$(lc__state_get)" || { echo "LC_TX_STATE_INVALID $(lc__state_get)"; return 22; }
  return 0; }
lc__bundle_ok() { # recovery only for the bundle that opened the transaction (or an explicit exact override by the administrator)
  local b; b=$(sed -n 's/^bundle=//p' "$LC_DIR/tx.open/meta"); [ "$b" = "${BUNDLE_ID:-none}" ] && return 0
  [ -n "${LC_ALLOW_FOREIGN_BUNDLE:-}" ] && [ "$LC_ALLOW_FOREIGN_BUNDLE" = "$b" ] && return 0
  echo "LC_TX_FOREIGN_BUNDLE (transaction belongs to '$b', caller is '${BUNDLE_ID:-none}'; explicit LC_ALLOW_FOREIGN_BUNDLE=$b required)"; return 22; }
lc__units_valid() { local u kind; while IFS=$'\t' read -r u kind _; do [ -z "$u" ] && continue; [[ "$u" =~ $LC_RE ]] || { echo "LC_UNIT_NAME_INVALID $u"; return 22; }; [ -n "${SELF:-}" ] && [ "$u" = "$SELF" ] && { echo "LC_SELF_IN_LIST $u"; return 22; }; case "$kind" in active|inactive) ;; *) echo "LC_UNIT_STATE_INVALID $u"; return 22;; esac; done < "$LC_DIR/tx.open/units"; return 0; }
lc__setstate() { printf '%s %s\n' "$1" "$(lc__seal "$LC_DIR/tx.open")" | lc__put "$LC_DIR/tx.open/state"; }
lc__is_transient() { [ "$1" = oneshot ] && [ "$2" != yes ]; }   # oneshot without RemainAfterExit: a running instance is a job, never stopped/restarted by us
# The consumer list is only usable when the discovery itself succeeded and named something (Codex m-9afa4e91 HIGH: a failed units() used to read as "no consumers").
lc__consumers() { local o; o=$(units) || { echo "LC_DISCOVERY_FAILED (consumer list not usable)" >&2; return 22; }; [ -n "$o" ] || [ -n "${LC_ALLOW_EMPTY:-}" ] || { echo "LC_NO_UNITS (empty consumer list: refusing to record nothing as a success)" >&2; return 22; }; printf '%s\n' "$o" | sort -u; }
# Time budget per phase (Codex m-3bb3e804, m-01db2a59 HIGH: the admin executor ends a step after 300 s, also in the middle of a rollback). Worst path of an apply:
# begin 20 + stop 20 + restore 90 + stop 20 + restore 90 = 240 s. The budget is hard: when a phase has no time left, no further call is made (rc 124), so an unknown state stays unknown and the phase fails closed.
LC_T_BEGIN=${LC_T_BEGIN:-20}; LC_T_STOP=${LC_T_STOP:-20}; LC_T_RESTORE=${LC_T_RESTORE:-90}; LC_T_QUERY=${LC_T_QUERY:-5}
lc__left() { local r=$1; [ -n "${LC_END:-}" ] && [ $((LC_END-SECONDS)) -lt "$r" ] && r=$((LC_END-SECONDS)); [ "$r" -gt 0 ] || r=0; echo "$r"; }   # seconds this call may still use, 0 = none
lc__cap() { local l; l=$(lc__left "$1"); shift; [ "$l" -gt 0 ] || return 124; timeout -s KILL "$l" "$@"; }   # KILL: no grace period on top of the budget
# every systemctl call goes through here: start/stop 15 s, queries LC_T_QUERY
lc__sc() { local m=$LC_T_QUERY; case "$1" in start|stop) m=15;; esac; if [ "$(type -t systemctl)" = function ]; then [ "$(lc__left "$m")" -gt 0 ] || return 124; systemctl "$@"; else lc__cap "$m" systemctl "$@"; fi; }
# ---- begin: record the exact pre-change state of every consumer, atomically as one transaction
lc_begin() {
  lc__lock || return $?
  if [ -e "$LC_DIR/tx.open" ]; then
    lc__check_open || return $?
    [ "$(sed -n 's/^bundle=//p' "$LC_DIR/tx.open/meta")" = "${BUNDLE_ID:-none}" ] && [ "$(lc__state_get)" != BEGUN ] && { echo "LC_ADOPT_OPEN_TX $(sed -n 's/^id=//p' "$LC_DIR/tx.open/meta") (same bundle; every listed consumer is stopped again)"; lc__set_covered; return $?; }
    echo "LC_OPEN_TX_EXISTS $(sed -n 's/^id=//p' "$LC_DIR/tx.open/meta" 2>/dev/null): resolve explicitly with lc_recover or LC_ABANDON=<id> (no automatic merge)"; return 20
  fi
  local LC_END=$((SECONDS+LC_T_BEGIN)) id new u st ty ra en n=0 p tok list; list=$(lc__consumers) || return 22; id="$(date -u +%Y%m%dT%H%M%SZ)-$$-$RANDOM"; new="$LC_DIR/tx.new.$id"; mkdir -m 0700 "$new" || return 1
  : > "$new/baseline" && chmod 600 "$new/baseline" || { rm -rf "$new"; echo "LC_WRITE_FAILED baseline"; return 1; }
  { for u in $list; do
      [[ "$u" =~ $LC_RE ]] || { rm -rf "$new"; echo "LC_UNIT_NAME_INVALID $u" >&2; return 22; }
      [ -n "${SELF:-}" ] && [ "$u" = "$SELF" ] && continue
      lc__sc cat "$u" >/dev/null 2>&1 || { rm -rf "$new"; echo "LC_UNIT_MISSING $u" >&2; return 22; }
      st=$(lc__sc is-active "$u" 2>/dev/null); case "$st" in active|activating|reloading) st=active;; inactive|failed) st=inactive;; *) rm -rf "$new"; echo "LC_STATUS_UNKNOWN $u ($st)" >&2; return 22;; esac   # activating = a job/start in flight: counts as active (never silently "inactive"); deactivating = possibly half of a restart: refuse, nothing is stopped, try again
      ty=$(lc__sc show -p Type --value "$u" 2>/dev/null) && ra=$(lc__sc show -p RemainAfterExit --value "$u" 2>/dev/null) || { rm -rf "$new"; echo "LC_STATUS_UNKNOWN $u (type not readable, nothing was stopped)" >&2; return 22; }   # Codex m-73a5f097: a lost answer must not turn a oneshot into a service
      en=$(lc__sc is-enabled "$u" 2>/dev/null); [[ "$en" =~ ^[a-z-]+$ ]] || en=unknown   # found live 2026-12-30: a unit can run while its autostart is off; that is its normal state, not an admin decision made during the change
      if [ "$st" = active ]; then case "$en" in masked*|failed|unknown|not-found) rm -rf "$new"; echo "LC_NOT_RESTARTABLE $u is-enabled=$en (it runs now, but could not be started again: nothing was stopped)" >&2; return 22;; esac; fi
      printf '%s\t%s\t%s\t%s\t%s\n' "$u" "$st" "${ty:-?}" "${ra:-no}" "$en" || { rm -rf "$new"; echo "LC_WRITE_FAILED units ($u)" >&2; return 1; }; n=$((n+1))
      if [ "$st" = active ] && lc_probe_required "$u" && ! [ -f "$LC_PROBE_DIR/$u.probe" -a -x "$LC_PROBE_DIR/$u.probe" ]; then rm -rf "$new"; echo "LC_PROBE_MISSING $u (required, nothing was stopped)" >&2; return 22; fi
      if [ "$st" = active ] && [ -x "$LC_PROBE_DIR/$u.probe" ]; then   # baseline of the function BEFORE the change (ports/peers the probe must see again)
        p=$(lc__cap 10 "$LC_PROBE_DIR/$u.probe" baseline 2>/dev/null) || p=; p=$(printf '%s\n' "$p" | sort -u)   # a failing baseline call counts as "nothing observed"
        if [ -z "$p" ]; then
          lc_probe_required "$u" && { rm -rf "$new"; echo "LC_BASELINE_EMPTY $u (required function not observable now: a restore could never be proven, nothing was stopped)" >&2; return 22; }
          echo "LC_BASELINE_EMPTY $u (probe recorded nothing: the function check will fail closed at restore)" >&2; fi
        for tok in $p; do printf '%s\t%s\n' "$u" "$tok" >> "$new/baseline" || { rm -rf "$new"; echo "LC_WRITE_FAILED baseline"; return 1; }; done
        # a check that fails on the running, unchanged service could never prove a restore: find that out before anything is stopped
        if [ -n "$p" ]; then ( unset LC_RESTORE_SINCE LC_RESTORE_CURSOR; export LC_WORKER_WAIT=0 LC_BASELINE="$p"; lc__cap 10 "$LC_PROBE_DIR/$u.probe" ) >/dev/null 2>&1 || { rm -rf "$new"; echo "LC_PROBE_FAILS_BEFORE_CHANGE $u (the check does not accept the running service, nothing was stopped)" >&2; return 22; }; fi
      fi
    done; } > "$new/units" || { local w=$?; rm -rf "$new"; return $w; }
  [ "$(grep -c . "$new/units")" = "$n" ] || { [ "$n" = 0 ] || { rm -rf "$new"; echo "LC_WRITE_FAILED units (inventory incomplete, nothing was stopped)"; return 1; }; }
  [ "$n" -gt 0 ] || [ -n "${LC_ALLOW_EMPTY:-}" ] || { rm -rf "$new"; echo "LC_NO_UNITS (empty consumer list: refusing to record nothing as a success)"; return 22; }
  [ "$(lc__left 1)" -gt 0 ] || { rm -rf "$new"; echo "LC_OUT_OF_TIME (inventory not complete in $LC_T_BEGIN s, nothing was stopped)"; return 22; }
  chmod 600 "$new/units" || { rm -rf "$new"; return 1; }
  { printf 'id=%s\nbundle=%s\nstarted=%s\npid=%s\n' "$id" "${BUNDLE_ID:-none}" "$(date -u +%FT%TZ)" "$$" > "$new/meta" && chmod 600 "$new/meta" && printf 'BEGUN %s\n' "$(lc__seal "$new")" > "$new/state" && chmod 600 "$new/state"; } || { rm -rf "$new"; echo "LC_WRITE_FAILED meta/state (nothing was stopped)"; return 1; }
  sync "$new/units" "$new/baseline" "$new/meta" "$new/state" && sync "$new" || { rm -rf "$new"; echo "LC_SYNC_FAILED (nothing was stopped)"; return 1; }
  mv "$new" "$LC_DIR/tx.open" || { rm -rf "$new"; return 1; }; sync "$LC_DIR" || { echo "LC_SYNC_FAILED $LC_DIR (nothing was stopped; transaction kept, resolve with lc_recover)"; return 1; }
  lc__crash after_begin; echo "LC_BEGIN id=$id"; return 0; }
lc__set_covered() { # retry: a consumer that is not part of the open transaction would neither be stopped nor restored => refuse
  local u list; list=$(lc__consumers) || return 22; for u in $list; do [ -n "${SELF:-}" ] && [ "$u" = "$SELF" ] && continue
    awk -F'\t' -v u="$u" '$1==u{f=1} END{exit !f}' "$LC_DIR/tx.open/units" || { echo "LC_CONSUMER_SET_CHANGED $u (not in the open transaction: finish it with lc_recover first)"; return 22; }; done; return 0; }
lc__live() { local st; st=$(lc__sc is-active "$1" 2>/dev/null); case "$st" in active|activating|reloading|deactivating) return 0;; inactive|failed) return 1;; *) return 2;; esac; }   # 2 = status unknown: never read as "stopped"
# Stops EVERY listed consumer that runs now, also one that was inactive at begin (started since by a path/socket/dependency or a failed resume), and proves each one stopped. First stop, retry and rollback use the same code.
lc_quiesce() {
  lc__lock || return $?; [ -e "$LC_DIR/tx.open" ] || { echo "LC_NO_OPEN_TX"; return 1; }
  lc__check_open || return $?; lc__bundle_ok || return $?; lc__units_valid || return $?
  lc__set_covered || return $?   # Codex m-e8a0c35e HIGH: also the automatic rollback must not work underneath a consumer the transaction does not know
  lc__setstate STOPPING || { echo "LC_STATE_NOT_PERSISTED (nothing was stopped)"; return 1; }; local LC_END=$((SECONDS+LC_T_STOP)) u kind ty ra en r
  while IFS=$'\t' read -r u kind ty ra en; do
    if lc__is_transient "$ty" "$ra"; then [ "$kind" = active ] && echo "LEAVE_RUNNING_ONESHOT $u (a running job is not killed)"; continue; fi
    lc__live "$u"; r=$?; [ $r = 1 ] && continue; [ $r = 0 ] || { echo "LC_STATUS_UNKNOWN $u (cannot prove it is stopped)"; return 1; }
    echo "STOP $u"; lc__sc stop "$u" || { echo "LC_STOP_FAILED $u"; return 1; }; lc__live "$u"; [ $? = 1 ] || { echo "LC_STILL_RUNNING $u"; return 1; }; lc__crash mid_stop
  done < "$LC_DIR/tx.open/units"
  while IFS=$'\t' read -r u kind ty ra en; do lc__is_transient "$ty" "$ra" && continue; lc__live "$u"; [ $? = 1 ] || { echo "LC_STILL_RUNNING $u (started again)"; return 1; }; done < "$LC_DIR/tx.open/units"
  lc__set_covered || return $?   # and none may have appeared while the others were being stopped
  lc__setstate STOPPED || return 1; lc__crash after_stop; return 0; }
lc_stop() { lc_quiesce; }
lc_requiesce() { lc_quiesce; }
# ---- restore: start exactly the units that were active, respecting admin decisions, then verify with retries and functional probes
lc_probe_required() { local u=$1 p; for p in $LC_REQUIRE_PROBES; do [[ "$u" == $p ]] && return 0; done; return 1; }
lc__verify_one() { local u=$1 i bl s up=0; for i in $(seq 1 "$LC_RETRIES"); do lc__sc is-active --quiet "$u" && { up=1; break; }; [ "${rc:-0}" = 0 ] && [ "$(lc__left 2)" -gt 1 ] || break; sleep "$LC_SETTLE"; done   # failed already or no time left: asked once
  [ $up = 1 ] || { [ "$(lc__left 1)" -gt 0 ] && echo "DOWN $u" || echo "NOT_CHECKED $u (no time left in this phase)"; return 1; }
  case "$u" in *.timer) s=${u%.timer}.service; case "$(lc__sc is-active "$s" 2>/dev/null)" in failed) echo "TIMER_TARGET_FAILED $s"; return 1;; "") echo "LC_STATUS_UNKNOWN $s"; return 1;; esac;; esac
  if [ -x "$LC_PROBE_DIR/$u.probe" ]; then
    bl=$(awk -F'\t' -v u="$u" '$1==u{print $2}' "$LC_DIR/tx.open/baseline" 2>/dev/null)
    # a service that was just started needs time until it listens or is connected: ask again until LC_PROBE_WAIT seconds are over (within the time budget of the phase)
    # once the restore has failed anyway the remaining units are asked only once
    local w=${LC_PROBE_WAIT:-40} max=${LC_PROBE_TIMEOUT:-90}; [ "${rc:-0}" = 0 ] || { w=0; max=5; }; local end=$((SECONDS+w)); while :; do ( export LC_BASELINE="$bl" LC_RESTORE_SINCE="${LC_RESTORE_SINCE:-}" LC_RESTORE_CURSOR="${LC_RESTORE_CURSOR:-}"; lc__cap "$max" "$LC_PROBE_DIR/$u.probe" ) >/dev/null 2>&1 && { echo "PROBE_OK $u"; return 0; }; [ $SECONDS -lt $end ] && [ "$(lc__left 2)" -gt 1 ] || break; sleep "$LC_SETTLE"; done
    echo "PROBE_FAILED $u"; return 1
  elif lc_probe_required "$u"; then echo "PROBE_MISSING_FAIL_CLOSED $u"; return 1
  else echo "NO_PROBE_DEFINED $u (active only; function not proven)"; return 0; fi; }
# yes = switched off DURING the change (masked always; disabled only if it was not disabled at begin)
lc__switched_off() { case "$1" in masked*|failed) echo yes;; disabled) [ "$2" = disabled ] && echo no || echo yes;; *) echo no;; esac; }
lc__enabled() { local o i; for i in 1 2; do o=$(lc__sc is-enabled "$1" 2>/dev/null); [ -n "$o" ] && { echo "$o"; return 0; }; done; return 1; }   # systemd always names a state, no text = no answer
lc_restore() {
  lc__lock || return $?; [ -e "$LC_DIR/tx.open" ] || { echo "LC_NO_OPEN_TX (nothing recorded)"; return 0; }
  lc__check_open || return $?; lc__bundle_ok || return $?; lc__units_valid || return $?
  local LC_END=$((SECONDS+LC_T_RESTORE)) u kind ty ra en rc=0 need=0 admin=0 unproven=0 ufs s; export LC_RESTORE_SINCE LC_RESTORE_CURSOR; LC_RESTORE_SINCE=$(date '+%Y-%m-%d %H:%M:%S'); LC_RESTORE_CURSOR=$(lc__cap "$LC_T_QUERY" journalctl -n0 --show-cursor 2>/dev/null | sed -n 's/^-- cursor: //p')   # journal cursor = exact start mark (second-precision --since is only the fallback)
  lc__setstate RESTORING || { echo "LC_STATE_NOT_PERSISTED (nothing was started)"; return 1; }
  while IFS=$'\t' read -r u kind ty ra en; do
    [ "$kind" = active ] || continue; need=$((need+1))
    if lc__is_transient "$ty" "$ra"; then echo "SKIP_ONESHOT $u (not restarted: would re-run work; its timer is restored separately)"; continue; fi
    lc__sc cat "$u" >/dev/null 2>&1 || { echo "LC_UNIT_MISSING $u"; rc=1; continue; }
    ufs=$(lc__enabled "$u") || { echo "LC_STATUS_UNKNOWN $u (is-enabled gave no answer twice: an admin decision could be hidden, not started)"; rc=1; continue; }
    case "$(lc__switched_off "$ufs" "$en")" in yes) echo "ADMIN_DECISION_RESPECTED $u is-enabled=$ufs (not started)"; admin=1; continue;; esac
    if lc__sc is-active --quiet "$u"; then echo "ALREADY_ACTIVE $u"; else echo "START $u"; lc__sc start "$u" || { echo "LC_START_FAILED $u"; rc=1; }; fi
    lc__crash mid_restore
  done < "$LC_DIR/tx.open/units"
  while IFS=$'\t' read -r u kind ty ra en; do [ "$kind" = active ] || continue
    [ "$(lc__left 1)" -gt 0 ] || { echo "NOT_CHECKED $u (no time left in this phase)"; rc=1; continue; }   # an unanswered question is never a skipped one
    if lc__is_transient "$ty" "$ra"; then   # no verdict from a oneshot: it only counts as proven if its trigger timer is active again
      s=${u%.service}.timer; if lc__sc cat "$s" >/dev/null 2>&1 && lc__sc is-active --quiet "$s" && [ "$(lc__sc show -p Unit --value "$s" 2>/dev/null)" = "$u" ]; then echo "ONESHOT_VIA_TIMER $u ($s active)"; else echo "ONESHOT_NOT_PROVEN $u (was running at begin, no active trigger timer)"; unproven=1; fi; continue; fi
    lc__sc cat "$u" >/dev/null 2>&1 && ufs=$(lc__enabled "$u") || { echo "NOT_CHECKED $u (systemd gave no answer)"; rc=1; continue; }   # Codex m-73a5f097 HIGH: no answer is never "nothing to verify"
    case "$(lc__switched_off "$ufs" "$en")" in yes) continue;; esac
    lc__verify_one "$u" || rc=1
  done < "$LC_DIR/tx.open/units"
  [ "$(lc__left 1)" -gt 0 ] || { [ $rc = 0 ] && echo "LC_OUT_OF_TIME (the last answers may be missing)"; rc=1; }
  if [ $rc = 0 ] && [ $admin = 0 ] && [ $unproven = 0 ]; then
    lc__setstate RESTORED_VERIFIED || { echo "LC_STATE_NOT_PERSISTED"; return 1; }; local tid; tid=$(sed -n 's/^id=//p' "$LC_DIR/tx.open/meta"); install -d -m 0700 "$LC_DIR/done"
    mv "$LC_DIR/tx.open" "$LC_DIR/done/${tid:-tx}.verified" || { echo "LC_ARCHIVE_FAILED"; return 1; }; sync "$LC_DIR" && sync "$LC_DIR/done" || { echo "LC_SYNC_FAILED $LC_DIR (restore verified, archive entry not durable)"; return 1; }
    echo "LC_RESTORED_AND_VERIFIED ($need units, functional probes as listed; units without probe are active-only)"; return 0; fi
  lc__setstate RESTORE_FAILED || { echo "LC_STATE_NOT_PERSISTED (RESTORE_FAILED could not be written)"; [ $rc = 0 ] && rc=1; }
  [ $admin = 1 ] && { echo "LC_NEEDS_ADMIN (units deliberately disabled/masked were not started)"; [ $rc = 0 ] && rc=3; }
  [ $unproven = 1 ] && [ $rc = 0 ] && { echo "LC_UNPROVEN (oneshot jobs that were running are not proven restored)"; rc=4; }
  echo "LC_RESTORE_INCOMPLETE: transaction stays open; re-run lc_recover (idempotent) after fixing the cause"; return $rc; }
lc_recover() { lc_restore; }
lc_abandon() { # explicit administrator resolution of an open transaction: LC_ABANDON must equal its id
  lc__lock || return $?; [ -e "$LC_DIR/tx.open" ] || return 0; local id; id=$(sed -n 's/^id=//p' "$LC_DIR/tx.open/meta" 2>/dev/null)
  [ -n "${LC_ABANDON:-}" ] && [ "$LC_ABANDON" = "$id" ] || { echo "LC_ABANDON_ID_MISMATCH (open id: $id)"; return 20; }
  install -d -m 0700 "$LC_DIR/done"; mv "$LC_DIR/tx.open" "$LC_DIR/done/$id.abandoned" && sync "$LC_DIR" && sync "$LC_DIR/done" || { echo "LC_ABANDON_FAILED $id"; return 1; }; echo "LC_ABANDONED $id"; }
# --verify of a bundle: the newest verified transaction OF THIS BUNDLE says which units were active before; exactly those must be active now (units that were inactive before are not demanded, Codex m-c853b3bb)
lc_verify_active() { local d x best= u kind ty ra en n=0
  for x in $(ls -1dt "$LC_DIR"/done/*.verified 2>/dev/null); do [ "$(sed -n 's/^bundle=//p' "$x/meta" 2>/dev/null)" = "${BUNDLE_ID:-none}" ] && { best=$x; break; }; done
  [ -n "$best" ] || { echo "LC_NO_VERIFIED_TX (no verified lifecycle transaction of bundle ${BUNDLE_ID:-none})"; return 1; }
  [ "$(awk 'NR==1{print $2}' "$best/state")" = "$(lc__seal "$best")" ] || { echo "LC_TX_SEAL_MISMATCH $best"; return 1; }
  while IFS=$'\t' read -r u kind ty ra en; do [ "$kind" = active ] || continue; lc__is_transient "$ty" "$ra" && continue; n=$((n+1)); lc__sc is-active --quiet "$u" || { echo "DOWN $u (was active before the change)"; return 1; }; done < "$best/units"
  echo "LC_VERIFY_ACTIVE ok ($n units that were active before)"; return 0; }
lc_put_probe() { # lc_put_probe NAME MODE (content on stdin): only under the lifecycle lock, replaced atomically
  [ -n "${LC_LOCKED:-}" ] || { echo LC_NOT_LOCKED; return 1; }; local f=$LC_PROBE_DIR/$1; cat > "$f.tmp.$$" && chmod "$2" "$f.tmp.$$" && sync "$f.tmp.$$" && mv -f "$f.tmp.$$" "$f" || { rm -f "$f.tmp.$$"; echo "LC_WRITE_FAILED $f"; return 1; }; }
# compatibility names used by the bundles
# A stop that fails half way must not leave the already stopped consumers down: nothing has been changed yet, so they are started again. The stop still counts as failed. rc 9 = consumers may be down.
stop_all() { local rc; lc_begin || return $?; lc_stop && return 0; rc=$?
  echo "LC_STOP_INCOMPLETE (starting the consumers again)"; if lc_restore; then echo "LC_STOP_REVERTED"; else echo "LC_STOP_REVERT_FAILED (transaction kept: lc_recover)"; rc=9; fi; return $rc; }
restart_all() { lc_restore; }
