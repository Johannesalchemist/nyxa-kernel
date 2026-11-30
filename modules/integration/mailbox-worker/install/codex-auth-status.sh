#!/bin/bash
# READ-ONLY: authentication status of the service account nyxa-codex. Prints presence/owner/mode/size of auth.json and the first line
# of `codex login status` run AS nyxa-codex. Never prints file contents or tokens. Changes nothing (no login, no unit changes).
set -u; H=/var/lib/nyxa-codex; A=$H/.codex/auth.json; OUT=/var/lib/nyxa-admin/reports/codex-auth-status.txt
case "${1:-}" in
--apply)
  {
    echo "at=$(date -u +%FT%TZ)"
    if [ -L "$A" ]; then echo "auth_json=SYMLINK (unexpected)"; elif [ -f "$A" ]; then echo "auth_json=present $(stat -c '%U:%G %a %s bytes, modified %y' $A)"; else echo "auth_json=absent"; fi
    s=$(runuser -u nyxa-codex -- env HOME=$H CODEX_HOME=$H/.codex timeout 20 /opt/nyxa-codex/node_modules/.bin/codex login status 2>&1 | head -1 | tr -cd '[:print:]' | cut -c1-120)
    echo "codex_login_status_as_nyxa_codex=${s:-<no output>}" | sed -E 's/(sk-|eyJ)[A-Za-z0-9._-]+/<redacted>/g'
    echo "runner_path=$(systemctl is-enabled nyxa-codex-runner.path 2>&1)/$(systemctl is-active nyxa-codex-runner.path 2>&1) timer=$(systemctl is-enabled nyxa-mailbox-worker.timer 2>&1)/$(systemctl is-active nyxa-mailbox-worker.timer 2>&1)"
  } > $OUT.tmp 2>&1
  chgrp jo $OUT.tmp; chmod 0640 $OUT.tmp; mv $OUT.tmp $OUT; cat $OUT;;
--verify) [ -s $OUT ] && echo STATUS_WRITTEN || exit 1;;
--rollback) rm -f $OUT; echo REMOVED;;
*) exit 2;;
esac
