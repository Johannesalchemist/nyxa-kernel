#!/bin/bash
# Codex worker: read-only, commit-pinned repo snapshot for independent review (Human Gate approved by owner 2026-12-03).
# Source: owner-placed git archive of nyxa-kernel@e55189eb3d9e4171293ac6f21614ac009d08556c (tar, prefix repo/), checked by SHA-256.
# Target: /var/lib/nyxa-codex/work/repo, root-owned, no write bits, plus systemd BindReadOnlyPaths for the runner. Reversible.
set -u
C=e55189eb3d9e4171293ac6f21614ac009d08556c; TS=51ac64cbcaeeabb63417f22c490ae934ba05c9a9b01c2761638b3aa3a87d84e1
SRC=/home/jo/codex-snapshot/nyxa-kernel-$C.tar; T=/var/lib/nyxa-codex/work/repo
DROP=/etc/systemd/system/nyxa-codex-runner.service.d/60-repo-snapshot.conf; BK=/var/lib/nyxa-admin/backup-codex-repo-snapshot
case "${1:-}" in
--apply)
  [ -e "$BK" ] && { echo RS_ALREADY_APPLIED; exit 3; }
  [ -f "$SRC" ] && [ ! -L "$SRC" ] || { echo RS_NO_SOURCE; exit 4; }
  W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; cp --no-dereference "$SRC" "$W/s.tar" || exit 4
  [ "$(sha256sum "$W/s.tar" | cut -d' ' -f1)" = "$TS" ] || { echo RS_HASH_MISMATCH; exit 5; }
  tar -tf "$W/s.tar" | grep -vqE '^repo/' && { echo RS_BAD_PATHS; exit 5; }
  tar -tf "$W/s.tar" | grep -qE '(^|/)\.env|\.pem$|\.key$|id_rsa|auth\.json|\.\./' && { echo RS_FORBIDDEN_FILES; exit 5; }
  [ "$(tar --list -vf "$W/s.tar" | grep -cvE '^[-d]')" = 0 ] || { echo RS_SPECIAL_ENTRIES; exit 5; }
  [ -e "$T" ] && { echo RS_TARGET_EXISTS; exit 6; }
  mkdir -m 700 "$BK" || exit 7; [ -e "$DROP" ] && cp -a "$DROP" "$BK/"
  mkdir -p "$W/x" && tar -xf "$W/s.tar" -C "$W/x" --no-same-owner --no-same-permissions || exit 8
  mkdir -m 755 "$T.tmp" && cp -a "$W/x/repo/." "$T.tmp/" && chown -R root:root "$T.tmp" && chmod -R a-w,a+rX,go-s "$T.tmp" && mv "$T.tmp" "$T" || exit 8
  printf '%s\n' "commit=$C" "tar_sha256=$TS" "applied_at=$(date -u +%FT%TZ)" > "$BK/MANIFEST"; chmod 444 "$BK/MANIFEST"
  printf '[Service]\nBindReadOnlyPaths=%s\n' "$T" > "$DROP" && chmod 644 "$DROP" && systemctl daemon-reload || exit 9
  echo RS_APPLIED;;
--verify)
  [ -d "$T" ] && [ "$(stat -c %U "$T")" = root ] || exit 1
  [ -z "$(find "$T" -perm /222 -print -quit)" ] || { echo RS_WRITABLE; exit 1; }
  runuser -u nyxa-codex -- test -r "$T/AGENTS.md" || { echo RS_UNREADABLE; exit 1; }
  runuser -u nyxa-codex -- sh -c "touch '$T/.probe' 2>/dev/null" && { echo RS_WORKER_CAN_WRITE; exit 1; }
  systemd-run --wait --pipe -q -p User=nyxa-codex -p BindReadOnlyPaths="$T" -p TemporaryFileSystem=/var/lib:ro -p BindPaths=/var/lib/nyxa-codex sh -c "test -r '$T/AGENTS.md' && ! touch '$T/.probe2' 2>/dev/null" || { echo RS_SANDBOX_CHECK_FAILED; exit 1; }
  grep -q "BindReadOnlyPaths=$T" "$DROP" || exit 1; echo RS_VERIFIED;;
--rollback)
  [ -d "$BK" ] || exit 1; rm -rf -- "$T" && rm -f "$DROP" && systemctl daemon-reload && mv "$BK" "$BK.rolled-back-$(date -u +%s)" && echo RS_ROLLED_BACK;;
*) exit 2;;
esac
