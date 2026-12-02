#!/bin/bash
# Codex runner sandbox repair: Codex' read-only sandbox (bwrap) failed with "Can't read /proc/sys/kernel/overflowuid" because the
# unit sets ProcSubset=pid. Drop-in: ProcSubset=all (bwrap needs /proc/sys readable) + ProtectKernelTunables=yes (/proc/sys and other
# kernel tunables read-only for the service). ProtectProc=invisible and every other hardening line stay unchanged. Reversible.
set -u; DROP=/etc/systemd/system/nyxa-codex-runner.service.d/50-sandbox-proc.conf
case "${1:-}" in
--apply)
  [ -e "$DROP" ] && { echo CSP_ALREADY_APPLIED; exit 3; }
  systemctl cat nyxa-codex-runner.service >/dev/null 2>&1 || { echo CSP_UNIT_MISSING; exit 4; }
  mkdir -p "$(dirname $DROP)" && printf '[Service]\nProcSubset=all\nProtectKernelTunables=yes\n' > $DROP.tmp && mv -f $DROP.tmp $DROP || exit 7
  systemctl daemon-reload || exit 7
  echo CSP_APPLIED;;
--verify)
  [ "$(systemctl show nyxa-codex-runner.service -p ProcSubset --value)" = all ] && [ "$(systemctl show nyxa-codex-runner.service -p ProtectKernelTunables --value)" = yes ] && \
  [ "$(systemctl show nyxa-codex-runner.service -p ProtectProc --value)" = invisible ] && [ "$(systemctl show nyxa-codex-runner.service -p NoNewPrivileges --value)" = yes ] || exit 1
  echo CSP_VERIFIED;;
--rollback) rm -f $DROP; systemctl daemon-reload; echo CSP_ROLLED_BACK;;
*) exit 2;;
esac
