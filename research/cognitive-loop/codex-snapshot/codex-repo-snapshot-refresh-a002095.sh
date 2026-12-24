#!/bin/bash
# Codex worker: replace the read-only repo snapshot with a newer commit (re-check of fixes). Reversible (old snapshot kept).
# Requires snapshot 1 (e55189eb) applied. Source: owner-placed git archive (tar, prefix repo/) of the commit below.
set -u
C=a002095be0b6fb685cb67dcda44ba6d620c6422d; TS=49ff04444b4ff93b12a0e87c8dc4dff066849730d092471f30b5f5e8260c2538
SRC=/home/jo/codex-snapshot/nyxa-kernel-$C.tar; T=/var/lib/nyxa-codex/work/repo
DROP=/etc/systemd/system/nyxa-codex-runner.service.d/60-repo-snapshot.conf; BK=/var/lib/nyxa-admin/backup-codex-repo-snapshot-refresh-a002095
case "${1:-}" in
--apply)
  [ -e "$BK" ] && { echo RR_ALREADY_APPLIED; exit 3; }
  [ -d "$T" ] && grep -q "BindReadOnlyPaths=$T" "$DROP" || { echo RR_NO_SNAPSHOT_1; exit 4; }
  [ -f "$SRC" ] && [ ! -L "$SRC" ] || { echo RR_NO_SOURCE; exit 4; }
  W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; cp --no-dereference "$SRC" "$W/s.tar" || exit 4
  [ "$(sha256sum "$W/s.tar" | cut -d' ' -f1)" = "$TS" ] || { echo RR_HASH_MISMATCH; exit 5; }
  tar -tf "$W/s.tar" | grep -vqE '^repo/' && { echo RR_BAD_PATHS; exit 5; }
  tar -tf "$W/s.tar" | grep -qE '(^|/)\.env|\.pem$|\.key$|id_rsa|auth\.json|\.\./' && { echo RR_FORBIDDEN_FILES; exit 5; }
  [ "$(tar --list -vf "$W/s.tar" | grep -cvE '^[-d]')" = 0 ] || { echo RR_SPECIAL_ENTRIES; exit 5; }
  mkdir -p "$W/x" && tar -xf "$W/s.tar" -C "$W/x" --no-same-owner --no-same-permissions || exit 8
  mkdir -m 700 "$BK" || exit 7
  mkdir -m 755 "$T.new" && cp -a "$W/x/repo/." "$T.new/" && chown -R root:root "$T.new" && chmod -R a-w,a+rX,go-s "$T.new" || { rm -rf "$T.new"; exit 8; }
  chmod u+w "$T" && mv "$T" "$BK/repo.old" && mv "$T.new" "$T" || { [ -d "$BK/repo.old" ] && mv "$BK/repo.old" "$T"; exit 8; }
  printf '%s\n' "commit=$C" "tar_sha256=$TS" "applied_at=$(date -u +%FT%TZ)" > "$BK/MANIFEST"; chmod 444 "$BK/MANIFEST"
  echo RR_APPLIED;;
--verify)
  [ -d "$T" ] && [ "$(stat -c %U "$T")" = root ] || exit 1
  [ -z "$(find "$T" -perm /222 -print -quit)" ] || { echo RR_WRITABLE; exit 1; }
  grep -q 'weight_underflow' "$T/modules/cognition/loop/taxonomy.mjs" || { echo RR_WRONG_CONTENT; exit 1; }
  runuser -u nyxa-codex -- test -r "$T/AGENTS.md" || { echo RR_UNREADABLE; exit 1; }
  runuser -u nyxa-codex -- sh -c "touch '$T/.probe' 2>/dev/null" && { echo RR_WORKER_CAN_WRITE; exit 1; }
  systemd-run --wait --pipe -q -p User=nyxa-codex -p BindReadOnlyPaths="$T" -p TemporaryFileSystem=/var/lib:ro -p BindPaths=/var/lib/nyxa-codex sh -c "test -r '$T/AGENTS.md' && ! touch '$T/.probe2' 2>/dev/null" || { echo RR_SANDBOX_CHECK_FAILED; exit 1; }
  echo RR_VERIFIED;;
--rollback)
  [ -d "$BK/repo.old" ] || exit 1; rm -rf -- "$T" && mv "$BK/repo.old" "$T" && mv "$BK" "$BK.rolled-back-$(date -u +%s)" && echo RR_ROLLED_BACK;;
*) exit 2;;
esac
