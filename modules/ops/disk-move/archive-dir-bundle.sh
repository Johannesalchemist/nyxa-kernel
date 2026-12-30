#!/bin/bash
# NYXA-DISK-MOVE step 1 (needs ONE passkey): creates one empty directory for jo on the large volume. Nothing is moved, changed or restarted here.
set -u; V=${NYXA_TEST_VOLUME:-/mnt/HC_Volume_107813666}; D=$V/nyxa/archive-jo; OWNER=${NYXA_TEST_OWNER:-jo}
mounted() { [ -n "${NYXA_TEST_VOLUME:-}" ] || mountpoint -q "$V"; }
case "${1:-}" in
--apply) mounted || { echo DM_NOT_MOUNTED; exit 4; }; [ -d "$V/nyxa" ] && [ ! -L "$V/nyxa" ] || { echo DM_PARENT_MISSING; exit 4; }
  { [ ! -e "$D" ] && [ ! -L "$D" ]; } || { echo DM_ALREADY_THERE; exit 3; }
  mkdir -m 700 "$D" && chown "$OWNER:$OWNER" "$D" || { rmdir "$D" 2>/dev/null; echo DM_FAILED; exit 7; }; echo DM_APPLIED;;
--verify) mounted && [ -d "$D" ] && [ ! -L "$D" ] && [ "$(stat -c '%U %a' "$D")" = "$OWNER 700" ] && echo DM_VERIFIED || { echo DM_BAD; exit 1; };;
--rollback) [ -d "$D" ] || { echo DM_NOTHING; exit 0; }; rmdir "$D" 2>/dev/null && echo DM_ROLLED_BACK || { echo DM_NOT_EMPTY_KEPT; exit 9; };;   # never deletes files
*) exit 2;; esac
