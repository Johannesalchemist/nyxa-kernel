#!/bin/bash
# Mailbox worker activation (passkey): enables the 60 s poller timer and the Codex runner path unit, only if Codex is authenticated
# for nyxa-codex and the installed files are unchanged. --rollback disables both again.
set -u; APP=/opt/nyxa-mailbox-worker; AUTH=/var/lib/nyxa-codex/.codex/auth.json
case "${1:-}" in
--apply)
  [ -f "$AUTH" ] && [ ! -L "$AUTH" ] && [ "$(stat -c '%U %a' $AUTH)" = "nyxa-codex 600" ] || { echo "ACTIVATE_REFUSED codex not authenticated (or auth.json not owned 600 by nyxa-codex)"; exit 4; }
  runuser -u nyxa-codex -- env HOME=/var/lib/nyxa-codex CODEX_HOME=/var/lib/nyxa-codex/.codex /opt/nyxa-codex/node_modules/.bin/codex login status >/dev/null 2>&1 || { echo "ACTIVATE_REFUSED codex login status failed"; exit 4; }
  for f in workerCore.mjs worker.mjs runner.mjs; do [ -f $APP/$f ] && [ "$(stat -c %U $APP/$f)" = root ] || { echo "ACTIVATE_REFUSED $f"; exit 4; }; done
  systemctl enable --now nyxa-codex-runner.path nyxa-mailbox-worker.timer || exit 5
  echo ACTIVATED;;
--verify)
  systemctl is-enabled --quiet nyxa-mailbox-worker.timer && systemctl is-active --quiet nyxa-mailbox-worker.timer && systemctl is-active --quiet nyxa-codex-runner.path || exit 1
  echo "ACTIVATION_VERIFIED next=$(systemctl show -p NextElapseUSecRealtime --value nyxa-mailbox-worker.timer)";;
--rollback) systemctl disable --now nyxa-mailbox-worker.timer nyxa-codex-runner.path; echo DEACTIVATED;;
*) exit 2;;
esac
