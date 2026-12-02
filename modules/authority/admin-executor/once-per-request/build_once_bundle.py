#!/usr/bin/env python3
"""Install bundle: at most one effective execution per request (artifact-<sha> reservation) + backfill of all already executed
requests from receipts. Pinned to live admin_executor.py e04334f6. Reversible (markers are kept on rollback: they only block re-runs).
usage: build_once_bundle.py <out.sh>"""
import base64, hashlib, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sha = lambda b: hashlib.sha256(b).hexdigest(); b64 = lambda b: base64.b64encode(b).decode()
PIN = "e04334f6f5f218c29699217420ac0931a20d4b2a3b09f4062c70b3bc00f31f19"
new = (HERE / "admin_executor.once.py").read_bytes(); bf = (HERE / "ledger_backfill.py").read_bytes()
s = f"""#!/bin/bash
# Authority V2: once per request (P0 finding 2026-12-02, request f2403b67 executed by two grants). Reversible.
set -u; E=/opt/nyxa-admin-executor/admin_executor.py; L=/var/lib/nyxa-admin/ledger; RC=/var/lib/nyxa-admin/receipts
BK=/var/lib/nyxa-admin/backup-executor-once; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
case "${{1:-}}" in
--apply)
  [ -e "$BK" ] && {{ echo ONCE_ALREADY_APPLIED; exit 3; }}
  [ "$(sha256sum $E | cut -d' ' -f1)" = "{PIN}" ] || {{ echo ONCE_EXECUTOR_DRIFT; exit 4; }}
  printf %s '{b64(new)}' | base64 -d > $W/e.py; [ "$(sha256sum $W/e.py | cut -d' ' -f1)" = "{sha(new)}" ] || exit 10
  printf %s '{b64(bf)}' | base64 -d > $W/bf.py; [ "$(sha256sum $W/bf.py | cut -d' ' -f1)" = "{sha(bf)}" ] || exit 10
  python3 -m py_compile $W/e.py $W/bf.py || exit 5
  [ "$(stat -c '%u %a' $L)" = "0 700" ] || {{ echo ONCE_LEDGER_UNSAFE; exit 9; }}
  mkdir -m 700 $BK && cp -a $E $BK/ || {{ echo ONCE_BACKUP_FAILED; exit 7; }}
  # runs inside the (single-instance, sequential) apply service: no other grant executes during inventory + backfill
  python3 -I $W/bf.py $L $RC; rc=$?; [ $rc = 3 ] && {{ echo ONCE_UNMAPPED_LEGACY_ORPHANS_RECONCILE_FIRST; rm -rf $BK; exit 3; }}; [ $rc = 0 ] || exit 7   # receipts + legacy orphan markers, then ledger-initialized
  install -o "$(stat -c %U $E)" -g "$(stat -c %G $E)" -m "$(stat -c %a $E)" $W/e.py $E || exit 7
  echo ONCE_APPLIED;;
--verify)
  [ "$(sha256sum $E | cut -d' ' -f1)" = "{sha(new)}" ] && grep -q 'request_already_reserved' $E && [ -n "$(ls $L | grep -m1 '^artifact-')" ] || exit 1
  echo ONCE_VERIFIED;;
--rollback) [ -d "$BK" ] || exit 1; cp -a $BK/admin_executor.py $E && mv $BK $BK.rolled-back-$(date -u +%s) && echo ONCE_ROLLED_BACK_markers_kept;;
*) exit 2;;
esac
"""
Path(sys.argv[1]).write_text(s); print("BUNDLE", sha(s.encode()))
