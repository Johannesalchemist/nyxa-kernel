#!/usr/bin/env python3
"""Install bundle: at most one effective execution per request (artifact-<sha> reservation) + backfill of all already executed
requests from receipts. Pinned to live admin_executor.py e04334f6. Reversible (markers are kept on rollback: they only block re-runs).
usage: build_once_bundle.py <out.sh>"""
import base64, hashlib, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sha = lambda b: hashlib.sha256(b).hexdigest(); b64 = lambda b: base64.b64encode(b).decode()
PIN = "e04334f6f5f218c29699217420ac0931a20d4b2a3b09f4062c70b3bc00f31f19"
# superseded requests that were never executed (request id -> bundle sha): invalidated at install
REVOKE = {"f99b7587": "de27833b08e88bf4abc2e4737b207903007f02c428164ef94203ae08224a13fa",
          "12121519": "4e60d548e52aa2345791310e75b811939f4222c00f85a071c73b8cdf5322953d",
          "278d5a89": "73606e28f6e629aa46d8d77fda11157a43d0444ba1f82d44d3c93640dc851454",
          "5daaef9f": "c6e3ecfc9f2259ff6171fef895c5c5c2f760aaca707978eb6b1b17b607c8edfa",
          "6885eafd": "a71a947f7539fb26967cb43ed294ae4fac0d9d6f7d351217cc70d78c57972e02",
          "6f60df69": "8473ce32cf534587c89a9f9f69561a7c362500a7144075390a5c3b66049dc564"}
new = (HERE / "admin_executor.once.py").read_bytes(); bf = (HERE / "ledger_backfill.py").read_bytes()
s = f"""#!/bin/bash
# Authority V2: at most one effective execution per request (defense in depth). Renewal 2 (offers of a71a947f and 8473ce32 expired unused). Reversible.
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
  python3 -I $W/bf.py $L $RC --revoke {" ".join(REVOKE.values())} || exit 7   # superseded never-executed requests
  install -o "$(stat -c %U $E)" -g "$(stat -c %G $E)" -m "$(stat -c %a $E)" $W/e.py $E || exit 7
  echo ONCE_APPLIED;;
--verify)
  [ "$(sha256sum $E | cut -d' ' -f1)" = "{sha(new)}" ] && grep -q 'request_already_reserved' $E && [ -f $L/ledger-initialized ] || exit 1
  for s in {" ".join(REVOKE.values())}; do [ -f $L/artifact-$s ] || exit 1; done
  python3 -I -c 'import sys;sys.path.insert(0,"/opt/nyxa-admin-executor");import admin_executor as X;print("executor_import_ok",hasattr(X,"run_snapshot"))' | grep -q "True" || exit 1
  echo ONCE_VERIFIED;;
--rollback) [ -d "$BK" ] || exit 1; cp -a $BK/admin_executor.py $E && mv $BK $BK.rolled-back-$(date -u +%s) && echo ONCE_ROLLED_BACK_markers_kept;;
*) exit 2;;
esac
"""
Path(sys.argv[1]).write_text(s); print("BUNDLE", sha(s.encode()))
