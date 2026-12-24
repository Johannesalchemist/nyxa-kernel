#!/usr/bin/env python3
"""Codex worker listing fix (one passkey): replace /opt/nyxa-mailbox-worker/workerCore.mjs (pinned to live 57a337fb) by the version
that lists QUEUED/ACCEPTED/RUNNING separately with limit 50. The timer starts a fresh process each minute: no restart needed. Reversible.
usage: build_worker_listing_bundle.py <out.sh>"""
import base64, hashlib, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sha = lambda b: hashlib.sha256(b).hexdigest(); b64 = lambda b: base64.b64encode(b).decode()
PIN = "57a337fbd1823bd8f9b32444f8c565e33aec559686d1129ae581849d2401fa7d"
new = (HERE.parent / "workerCore.mjs").read_bytes()
s = f"""#!/bin/bash
# Codex worker: open-state listing (no more invisible requests). Reversible.
set -u; F=/opt/nyxa-mailbox-worker/workerCore.mjs; BK=/var/lib/nyxa-admin/backup-worker-listing; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
case "${{1:-}}" in
--apply)
  [ -e "$BK" ] && {{ echo WL_ALREADY_APPLIED; exit 3; }}
  [ "$(sha256sum $F | cut -d' ' -f1)" = "{PIN}" ] || {{ echo WL_DRIFT; exit 4; }}
  printf %s '{b64(new)}' | base64 -d > $W/w.mjs; [ "$(sha256sum $W/w.mjs | cut -d' ' -f1)" = "{sha(new)}" ] || exit 10
  node --check $W/w.mjs || exit 5
  mkdir -m 700 $BK && cp -a $F $BK/ || {{ echo WL_BACKUP_FAILED; exit 7; }}
  install -o "$(stat -c %U $F)" -g "$(stat -c %G $F)" -m "$(stat -c %a $F)" $W/w.mjs $F || exit 7
  echo WL_APPLIED;;
--verify) [ "$(sha256sum $F | cut -d' ' -f1)" = "{sha(new)}" ] && systemctl is-active --quiet nyxa-mailbox-worker.timer || exit 1; echo WL_VERIFIED;;
--rollback) [ -d "$BK" ] || exit 1; cp -a $BK/workerCore.mjs $F && mv $BK $BK.rolled-back-$(date -u +%s) && echo WL_ROLLED_BACK;;
*) exit 2;;
esac
"""
Path(sys.argv[1]).write_text(s); print("BUNDLE", sha(s.encode()))
