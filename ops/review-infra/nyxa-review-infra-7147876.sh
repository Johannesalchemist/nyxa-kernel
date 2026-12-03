#!/bin/bash
# Review infrastructure (owner order 2026-12-03): (1) refresh Codex snapshot to commit C, (2) separate read-only export
# for jo at /srv/nyxa-review/snapshot with MANIFEST (no access to /var/lib/nyxa-codex), (3) fixed test unit
# nyxa-review-test.service (DynamicUser, private writable /tmp, source read-only, no network, codex state inaccessible).
# The interactive Codex runner is not modified (keeps --sandbox read-only). Fully reversible via --rollback.
set -u
C=714787631cca2060fa7df0133594c4408f336640; TS=56226f9368fe7c810f230cdb566b12e489a60367c850b445083f2b85fc94b63e
SRC=/home/jo/codex-snapshot/nyxa-kernel-$C.tar; T=/var/lib/nyxa-codex/work/repo
DROP=/etc/systemd/system/nyxa-codex-runner.service.d/60-repo-snapshot.conf; BK=/var/lib/nyxa-admin/backup-review-infra-7147876
R=/srv/nyxa-review; E=$R/snapshot; RES=$R/test-results; U=/etc/systemd/system/nyxa-review-test.service
RUNNER=/opt/nyxa-mailbox-worker/runner.mjs
LOOP="modules/cognition/loop/taxonomy.mjs modules/cognition/loop/loop.mjs modules/cognition/loop/selfModel.mjs modules/cognition/loop/prediction.mjs"
pre() {
  [ "$(hostname)" = ubuntu-4gb-nbg1-1 ] || { echo RI_HOST; exit 4; }
  id nyxa-codex >/dev/null 2>&1 && id jo >/dev/null 2>&1 || { echo RI_USERS; exit 4; }
  [ "$(systemctl show nyxa-codex-runner.service -p User --value)" = nyxa-codex ] || { echo RI_RUNNER_USER; exit 4; }
  systemctl show nyxa-codex-runner.service -p ExecStart --value | grep -q "$RUNNER" || { echo RI_RUNNER_EXEC; exit 4; }
  grep -q '"--sandbox", "read-only"' "$RUNNER" || { echo RI_RUNNER_SANDBOX; exit 4; }
  [ "$(stat -c '%U %a' /var/lib/nyxa-codex)" = "nyxa-codex 700" ] || { echo RI_CODEX_STATE_PERMS; exit 4; }
  [ -d "$T" ] && grep -q "BindReadOnlyPaths=$T" "$DROP" || { echo RI_NO_SNAPSHOT; exit 4; }
}
case "${1:-}" in
--apply)
  [ -e "$BK" ] && { echo RI_ALREADY_APPLIED; exit 3; }
  [ -e "$R" ] || [ -e "$U" ] && { echo RI_TARGET_EXISTS; exit 3; }
  pre
  [ -f "$SRC" ] && [ ! -L "$SRC" ] || { echo RI_NO_SOURCE; exit 4; }
  W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; cp --no-dereference "$SRC" "$W/s.tar" || exit 4
  [ "$(sha256sum "$W/s.tar" | cut -d' ' -f1)" = "$TS" ] || { echo RI_HASH_MISMATCH; exit 5; }
  tar -tf "$W/s.tar" | grep -vqE '^repo/' && { echo RI_BAD_PATHS; exit 5; }
  tar -tf "$W/s.tar" | grep -qE '(^|/)\.env|\.pem$|\.key$|id_rsa|auth\.json|\.\./' && { echo RI_FORBIDDEN_FILES; exit 5; }
  [ "$(tar --list -vf "$W/s.tar" | grep -cvE '^[-d]')" = 0 ] || { echo RI_SPECIAL_ENTRIES; exit 5; }
  mkdir -p "$W/x" && tar -xf "$W/s.tar" -C "$W/x" --no-same-owner --no-same-permissions || exit 8
  mkdir -m 700 "$BK" || exit 7
  sha256sum "$RUNNER" > "$BK/runner.sha256"
  # (1) Codex snapshot refresh (old snapshot kept for rollback)
  mkdir -m 755 "$T.new" && cp -a "$W/x/repo/." "$T.new/" && chown -R root:root "$T.new" && chmod -R a-w,a+rX,go-s "$T.new" || { rm -rf "$T.new"; exit 8; }
  chmod u+w "$T" && mv "$T" "$BK/repo.old" && mv "$T.new" "$T" || { [ -d "$BK/repo.old" ] && mv "$BK/repo.old" "$T"; exit 8; }
  # (2) separate read-only export for jo
  mkdir -m 755 "$R" "$RES" && mkdir -m 755 "$E.new" && cp -a "$W/x/repo/." "$E.new/" || exit 8
  { echo "source_commit=$C"; echo "archive_sha256=$TS"; echo "exported_at=$(date -u +%FT%TZ)"; (cd "$E.new" && sha256sum $LOOP); } > "$E.new/MANIFEST"
  chown -R root:root "$E.new" && chmod -R a-w,a+rX,go-s "$E.new" && mv "$E.new" "$E" || exit 8
  # (3) fixed test process
  cat > "$U" <<UNIT
[Unit]
Description=NYXA review: loop test suite on read-only snapshot export (writable private /tmp only)
[Service]
Type=oneshot
DynamicUser=yes
WorkingDirectory=$E
ExecStart=/bin/sh -c 'exec /usr/bin/node --test modules/cognition/loop/*.test.mjs'
Environment=TMPDIR=/tmp
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
ReadOnlyPaths=$E
InaccessiblePaths=-/var/lib/nyxa-codex -/var/lib/nyxa-admin -/etc/nyxa
PrivateNetwork=yes
NoNewPrivileges=yes
CapabilityBoundingSet=
StandardOutput=truncate:$RES/loop-tests.tap
StandardError=journal
TimeoutStartSec=120
UNIT
  chmod 644 "$U" && systemctl daemon-reload || exit 8
  systemctl start nyxa-review-test.service; RC=$?
  { echo "unit_exit=$RC"; echo "tap_sha256=$(sha256sum "$RES/loop-tests.tap" | cut -d' ' -f1)"; echo "ran_at=$(date -u +%FT%TZ)"; } > "$RES/RUN"
  chmod 444 "$RES/RUN" "$RES/loop-tests.tap"
  printf '%s\n' "commit=$C" "tar_sha256=$TS" "applied_at=$(date -u +%FT%TZ)" > "$BK/MANIFEST"; chmod 444 "$BK/MANIFEST"
  grep -E '^# (tests|pass|fail)' "$RES/loop-tests.tap"; echo RI_APPLIED;;
--verify)
  pre
  sha256sum -c --quiet "$BK/runner.sha256" || { echo RI_RUNNER_CHANGED; exit 1; }
  grep -q 'solution_values_invalid' "$T/modules/cognition/loop/taxonomy.mjs" || { echo RI_WRONG_SNAPSHOT; exit 1; }
  [ -z "$(find "$T" "$E" -perm /222 -print -quit)" ] || { echo RI_WRITABLE; exit 1; }
  (cd "$E" && sha256sum -c --quiet <(grep -E '^[0-9a-f]{64}  ' MANIFEST)) || { echo RI_MANIFEST; exit 1; }
  runuser -u jo -- test -r "$E/MANIFEST" && runuser -u jo -- test -r "$E/modules/cognition/loop/taxonomy.mjs" || { echo RI_JO_CANNOT_READ; exit 1; }
  runuser -u jo -- sh -c "touch '$E/.probe' 2>/dev/null" && { echo RI_JO_CAN_WRITE; exit 1; }
  runuser -u jo -- ls /var/lib/nyxa-codex >/dev/null 2>&1 && { echo RI_CODEX_STATE_EXPOSED; exit 1; }
  runuser -u nyxa-codex -- test -r "$T/AGENTS.md" || { echo RI_WORKER_CANNOT_READ; exit 1; }
  grep -q '^unit_exit=0$' "$RES/RUN" && grep -q '^# fail 0$' "$RES/loop-tests.tap" || { echo RI_TESTS_FAILED; exit 1; }
  echo RI_VERIFIED;;
--rollback)
  [ -d "$BK" ] || exit 1
  systemctl stop nyxa-review-test.service 2>/dev/null; rm -f "$U"; systemctl daemon-reload
  rm -rf -- "$R"
  if [ -d "$BK/repo.old" ]; then rm -rf -- "$T" && mv "$BK/repo.old" "$T" || exit 1; fi
  mv "$BK" "$BK.rolled-back-$(date -u +%s)" && echo RI_ROLLED_BACK;;
*) exit 2;;
esac
