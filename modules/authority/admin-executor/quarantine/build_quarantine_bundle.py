#!/usr/bin/env python3
"""Admin runner quarantine bundle (one passkey, separate from runtime bundles): patched runner (pinned to live 0988aebe), root-owned
0700 quarantine dir, "quarantine" key in /etc/nyxa-admin/config.json, ReadWritePaths drop-in for nyxa-admin-stage.service. Reversible.
usage: build_quarantine_bundle.py <out.sh>"""
import base64, hashlib, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sha = lambda b: hashlib.sha256(b).hexdigest(); b64 = lambda b: base64.b64encode(b).decode()
new = (HERE / "admin_runner.quarantine.py").read_bytes()
s = f"""#!/bin/bash
# Admin runner: quarantine rejected submissions (no more stage loops / start-limit-hit). Reversible.
set -u; R=/opt/nyxa-admin-executor/admin_runner.py; C=/etc/nyxa-admin/config.json; Q=/var/lib/nyxa-admin/quarantine; BK=/var/lib/nyxa-admin/backup-runner-quarantine
DROP=/etc/systemd/system/nyxa-admin-stage.service.d/60-quarantine.conf; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
case "${{1:-}}" in
--apply)
  [ -e "$BK" ] && {{ echo QUARANTINE_ALREADY_APPLIED; exit 3; }}
  [ "$(sha256sum $R | cut -d' ' -f1)" = "0988aebeeec7cd8df2fc86ae43a4a09441d965070955095b17807108b74a2d0b" ] || {{ echo QUARANTINE_RUNNER_DRIFT; exit 4; }}
  printf %s '{b64(new)}' | base64 -d > $W/r.py; [ "$(sha256sum $W/r.py | cut -d' ' -f1)" = "{sha(new)}" ] || exit 10
  python3 -m py_compile $W/r.py || exit 5
  mkdir -m 700 $BK && cp -a $R $C $BK/ || {{ echo QUARANTINE_BACKUP_FAILED; exit 7; }}
  install -d -o root -g root -m 0700 $Q || exit 7
  python3 -I -c 'import json,sys;p=sys.argv[1];c=json.load(open(p));c["quarantine"]=sys.argv[2];open(p+".new","w").write(json.dumps(c,indent=1)+"\\n")' $C $Q && chmod --reference=$C $C.new && chown --reference=$C $C.new && mv $C.new $C || exit 7
  mkdir -p $(dirname $DROP) && printf '[Service]\\nReadWritePaths=%s\\n' "$Q" > $DROP || exit 7
  install -o "$(stat -c %U $R)" -g "$(stat -c %G $R)" -m "$(stat -c %a $R)" $W/r.py $R || exit 7
  systemctl daemon-reload; systemctl reset-failed nyxa-admin-stage.path nyxa-admin-stage.service 2>/dev/null; systemctl restart nyxa-admin-stage.path
  systemctl is-active --quiet nyxa-admin-stage.path || {{ echo QUARANTINE_PATH_DOWN; exit 6; }}
  echo QUARANTINE_APPLIED;;
--verify)
  [ "$(sha256sum $R | cut -d' ' -f1)" = "{sha(new)}" ] && [ "$(stat -c '%U %a' $Q)" = "root 700" ] && python3 -I -c 'import json,sys;assert json.load(open(sys.argv[1]))["quarantine"]==sys.argv[2]' $C $Q && [ -f $DROP ] && systemctl is-active --quiet nyxa-admin-stage.path || exit 1
  echo QUARANTINE_VERIFIED;;
--rollback) [ -d "$BK" ] || exit 1; cp -a $BK/admin_runner.py $R && cp -a $BK/config.json $C && rm -f $DROP && systemctl daemon-reload && systemctl restart nyxa-admin-stage.path && mv $BK $BK.rolled-back-$(date -u +%s) && echo QUARANTINE_ROLLED_BACK_quarantine_kept;;
*) exit 2;;
esac
"""
Path(sys.argv[1]).write_text(s); print("BUNDLE", sha(s.encode()))
