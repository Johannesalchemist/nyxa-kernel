#!/usr/bin/env python3
"""Status-guard update bundle: replaces only the guard program (pinned old hash), authorized_keys untouched.
usage: build_update_bundle.py --out FILE"""
import argparse, base64, hashlib
from pathlib import Path
a = argparse.ArgumentParser(); a.add_argument("--out", required=True); n = a.parse_args()
g = (Path(__file__).parent / "nyxa_status_guard.py").read_bytes(); h = hashlib.sha256(g).hexdigest(); OLD = "5fc384335d5b3abcb4e6e534c09fbffbdc59bd9b3994f797028ce0c2a3445092"
s = f'''#!/bin/bash
# R11 status guard update: add the exact read-only disk probe "df -P -B1 /" of the snapshot timer. Reversible.
set -u; G=/usr/local/libexec/nyxa-status-guard; BK=/var/lib/nyxa-admin/backup-status-guard-update; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
case "${{1:-}}" in
--apply)
  [ -e "$BK" ] && {{ echo SGU_ALREADY_APPLIED; exit 3; }}; [ "$(sha256sum $G | cut -d' ' -f1)" = "{OLD}" ] || {{ echo SGU_GUARD_DRIFT; exit 4; }}
  printf %s '{base64.b64encode(g).decode()}' | base64 -d > $W/g; [ "$(sha256sum $W/g | cut -d' ' -f1)" = "{h}" ] || exit 10
  mkdir -m 700 $BK && cp -a $G $BK/guard && install -o root -g root -m 0755 $W/g $G; echo SGU_APPLIED;;
--verify)
  [ "$(sha256sum $G | cut -d' ' -f1)" = "{h}" ] || exit 1
  SSH_ORIGINAL_COMMAND=id runuser -u jo -- $G >/dev/null 2>&1; [ $? -eq 126 ] || exit 1
  SSH_ORIGINAL_COMMAND="df -P -B1 /" runuser -u jo -- $G | tail -1 | grep -q " /$" || exit 1; echo SGU_VERIFIED;;
--rollback) install -o root -g root -m 0755 $BK/guard $G; mv $BK $BK.rolled-back-$(date -u +%s); echo SGU_ROLLED_BACK;;
*) exit 2;;
esac
'''
Path(n.out).write_text(s); print(hashlib.sha256(s.encode()).hexdigest())
