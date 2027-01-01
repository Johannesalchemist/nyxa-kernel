#!/usr/bin/env python3
"""Upgrade bundle quarantine v3.1 -> v3.2 (one passkey). First production check showed that rename from the inbox into
/var/lib/nyxa-admin/quarantine fails with EXDEV: the stage unit's ReadWritePaths are separate bind mounts. v3.2 moves the quarantine
into the inbox mount (<inbox>/.quarantine, root 0700; sticky inbox: submitters can neither enter, rename nor delete it), drops the
now unneeded ReadWritePaths drop-in and also removes the .sh when the trigger cannot be claimed. Pinned to the live v3.1 runner bbca18a7 or, after a v3.1 rollback, the original runner 0988aebe.
usage: build_quarantine_v32_bundle.py <out.sh>"""
import base64, hashlib, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sha = lambda b: hashlib.sha256(b).hexdigest(); b64 = lambda b: base64.b64encode(b).decode()
LIVE_V31 = "bbca18a7265d00d90a6413442b7a17f5f942f7342c372b0378d04e07d98d8012"
LIVE_V30 = "0988aebeeec7cd8df2fc86ae43a4a09441d965070955095b17807108b74a2d0b"   # after a v3.1 rollback
new = (HERE / "admin_runner.quarantine.py").read_bytes()
s = f"""#!/bin/bash
# Admin runner quarantine v3.1 -> v3.2: quarantine inside the inbox mount (EXDEV fix). Reversible.
set -u; R=/opt/nyxa-admin-executor/admin_runner.py; C=/etc/nyxa-admin/config.json; OLDQ=/var/lib/nyxa-admin/quarantine
BK=/var/lib/nyxa-admin/backup-runner-quarantine-v32; DROP=/etc/systemd/system/nyxa-admin-stage.service.d/60-quarantine.conf
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
IN=$(python3 -I -c 'import json,sys;print(json.load(open(sys.argv[1]))["inbox"])' $C) || exit 8; Q="$IN/.quarantine"
case "${{1:-}}" in
--apply)
  [ -e "$BK" ] && {{ echo Q32_ALREADY_APPLIED; exit 3; }}
  case "$(sha256sum $R | cut -d' ' -f1)" in {LIVE_V31}|{LIVE_V30}) ;; *) echo Q32_RUNNER_DRIFT; exit 4;; esac
  printf %s '{b64(new)}' | base64 -d > $W/r.py; [ "$(sha256sum $W/r.py | cut -d' ' -f1)" = "{sha(new)}" ] || exit 10
  python3 -m py_compile $W/r.py || exit 5
  mkdir -m 700 $BK && cp -a $R $C $BK/ && {{ [ ! -f $DROP ] || cp -a $DROP $BK/; }} || {{ echo Q32_BACKUP_FAILED; exit 7; }}
  # atomic create as root (never adopt a pre-created entry); on EEXIST accept only an empty root:root 0700 real directory
  if ! mkdir -m 0700 "$Q" 2>/dev/null; then
    [ ! -L "$Q" ] && [ -d "$Q" ] && [ "$(stat -c '%u %g %a' "$Q")" = "0 0 700" ] && [ -z "$(ls -A "$Q")" ] || {{ echo Q32_QUARANTINE_PREEXISTING_UNSAFE; exit 9; }}
  fi
  chown root:root "$Q" && chmod 0700 "$Q" && [ "$(stat -c '%u %g %a' "$Q")" = "0 0 700" ] || exit 7
  python3 -I -c 'import json,sys;p=sys.argv[1];c=json.load(open(p));c["quarantine"]=sys.argv[2];open(p+".new","w").write(json.dumps(c,indent=1)+"\\n")' $C "$Q" && chmod --reference=$C $C.new && chown --reference=$C $C.new && mv $C.new $C || exit 7
  rm -f $DROP; rmdir $OLDQ 2>/dev/null
  install -o "$(stat -c %U $R)" -g "$(stat -c %G $R)" -m "$(stat -c %a $R)" $W/r.py $R || exit 7
  systemctl daemon-reload; systemctl reset-failed nyxa-admin-stage.path nyxa-admin-stage.service 2>/dev/null; systemctl restart nyxa-admin-stage.path
  systemctl is-active --quiet nyxa-admin-stage.path || {{ echo Q32_PATH_DOWN; exit 6; }}
  echo Q32_APPLIED;;
--verify)
  [ "$(sha256sum $R | cut -d' ' -f1)" = "{sha(new)}" ] && [ ! -L "$Q" ] && [ "$(stat -c '%U %a' "$Q")" = "root 700" ] && python3 -I -c 'import json,sys;assert json.load(open(sys.argv[1]))["quarantine"]==sys.argv[2]' $C "$Q" && systemctl is-active --quiet nyxa-admin-stage.path || exit 1
  echo Q32_VERIFIED;;
--rollback) [ -d "$BK" ] || exit 1; cp -a $BK/admin_runner.py $R && cp -a $BK/config.json $C && {{ [ ! -f $BK/60-quarantine.conf ] || {{ install -d -m 0700 $OLDQ; cp -a $BK/60-quarantine.conf $DROP; }}; }} && systemctl daemon-reload && systemctl restart nyxa-admin-stage.path && mv $BK $BK.rolled-back-$(date -u +%s) && echo Q32_ROLLED_BACK;;
*) exit 2;;
esac
"""
Path(sys.argv[1]).write_text(s); print("BUNDLE", sha(s.encode()))
