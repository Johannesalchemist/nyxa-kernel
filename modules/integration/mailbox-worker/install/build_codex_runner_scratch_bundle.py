#!/usr/bin/env python3
"""P0 variant A (owner decision 2026-12-09): deploy runner.mjs with the per-job private scratch for the Codex worker.
Only /opt/nyxa-mailbox-worker/runner.mjs changes. The unit (ProtectSystem=strict, PrivateTmp=yes, read-only snapshot bind,
NYXA stores inaccessible) is untouched. Bytes come from `git show <commit>:path` (replace refs disabled).
--apply: runner idle and no queued job, staged backup published by rename, atomic install (temp + rename), node --check.
--verify: installed hash, unit unchanged (PrivateTmp/ProtectSystem), backup present.  --rollback: restore backup, verify hash.
usage: build_codex_runner_scratch_bundle.py <git-dir> <commit> <out.sh>"""
import hashlib, os, re, subprocess, sys, base64
from pathlib import Path
repo, commit, out = sys.argv[1:4]
assert re.fullmatch(r"[0-9a-f]{40}", commit)
git = lambda *a: subprocess.run(["git", "--no-replace-objects", "-C", repo, *a], check=True, capture_output=True, env={**os.environ, "GIT_NO_REPLACE_OBJECTS": "1"}).stdout
assert git("rev-parse", "--verify", f"{commit}^{{commit}}").decode().strip() == commit
b = git("show", f"{commit}:modules/integration/mailbox-worker/runner.mjs"); h = hashlib.sha256(b).hexdigest()
assert b"workspace-write" in b and b"TMPDIR: scratch" in b, "commit does not carry the scratch runner"
s = f"""#!/bin/bash
# NYXA-DEPLOY-IDENTITY v1
readonly SUBJECT=CODEX-SCRATCH COMMIT={commit}
# Codex runner with per-job private scratch (variant A). Changes only /opt/nyxa-mailbox-worker/runner.mjs.
set -u; export LC_ALL=C
F=/opt/nyxa-mailbox-worker/runner.mjs; BK=/var/lib/nyxa-admin/backup-codex-runner-scratch-{commit[:7]}; U=nyxa-codex-runner.service
idle() {{ [ "$(systemctl show -p ActiveState --value $U 2>/dev/null)" = inactive ] || return 1; J=$(systemctl list-jobs --no-legend --plain 2>/dev/null) || return 1; [ -z "$(printf '%s' "$J" | grep nyxa-codex)" ]; }}
unitok() {{ systemctl cat $U 2>/dev/null | grep -qx 'PrivateTmp=yes' && systemctl cat $U | grep -qx 'ProtectSystem=strict'; }}
case "${{1:-}}" in
--apply)
  if [ -e $BK ]; then [ "$(sha256sum $F | cut -d' ' -f1)" = "{h}" ] && {{ echo CXS_ALREADY_APPLIED; exit 0; }}; echo CXS_BACKUP_PRESENT_rollback_first; exit 3; fi
  unitok || {{ echo CXS_ABORT unit-hardening-missing; exit 7; }}
  idle || {{ echo CXS_ABORT runner-not-idle; exit 7; }}
  W=$(mktemp -d) && [ -n "$W" ] && [ -d "$W" ] || {{ echo CXS_ABORT no-work-directory; exit 7; }}; trap 'rm -rf "$W"' EXIT
  printf %s '{base64.b64encode(b).decode()}' | base64 -d > $W/runner.mjs
  [ "$(sha256sum $W/runner.mjs | cut -d' ' -f1)" = "{h}" ] || exit 10
  node --check $W/runner.mjs || exit 5
  rm -rf $BK.staging; mkdir -m 700 $BK.staging && cp -a $F $BK.staging/runner.mjs && cmp -s $F $BK.staging/runner.mjs && (cd $BK.staging && sha256sum runner.mjs > manifest) && mv -T $BK.staging $BK || {{ echo CXS_ABORT backup; exit 7; }}
  install -o root -g root -m 0644 $W/runner.mjs $F.new && mv -f $F.new $F || {{ echo CXS_ABORT install; exit 7; }}
  [ "$(sha256sum $F | cut -d' ' -f1)" = "{h}" ] || {{ echo CXS_ABORT hash; exit 7; }}
  echo CXS_APPLIED;;
--verify)
  [ "$(sha256sum $F | cut -d' ' -f1)" = "{h}" ] || {{ echo CXS_VERIFY_FAIL hash; exit 1; }}
  unitok || {{ echo CXS_VERIFY_FAIL unit; exit 1; }}
  [ -d $BK ] || {{ echo CXS_VERIFY_FAIL no-backup; exit 1; }}
  echo "CXS_VERIFIED runner sha256={h}";;
--rollback)
  [ -d $BK ] || {{ echo CXS_NOTHING_TO_ROLL_BACK; exit 0; }}
  (cd $BK && sha256sum -c --quiet manifest) || {{ echo CXS_ROLLBACK_REFUSED_backup_corrupt; exit 1; }}
  idle || {{ echo CXS_ROLLBACK_NOT_IDLE_backup_kept; exit 1; }}
  install -o root -g root -m 0644 $BK/runner.mjs $F.new && mv -f $F.new $F && cmp -s $BK/runner.mjs $F || {{ echo CXS_ROLLBACK_INCOMPLETE_backup_kept; exit 1; }}
  mv $BK $BK.rolled-back-$(date -u +%s); echo CXS_ROLLED_BACK;;
*) exit 2;;
esac
"""
assert len(re.findall(r"\b(SUBJECT|COMMIT)\s*=", s)) == 2
Path(out).write_text(s); print("BUNDLE", hashlib.sha256(s.encode()).hexdigest(), "RUNNER", h)
