#!/bin/bash
# Read-only diagnosis for the disabled nyxa-sophia-shadow timer (untrusted_file on sophia-intake/binding.json).
# Prints metadata, code locations and unit wiring only: never the content of binding.json or any grant/key file.
set -u; OUT=/var/lib/nyxa-admin/reports/sophia-shadow-inspect.txt
case "${1:-}" in
--apply)
 {
  echo "at=$(date -u +%FT%TZ)"
  echo "== binding.json candidates (metadata only)"
  find /var/lib /opt /etc -xdev -path '*sophia-intake*' -maxdepth 6 2>/dev/null | head -20 | while read -r f; do stat -c '%n %U:%G %a %s bytes mtime=%y' "$f"; done
  echo "== executor trust check (code lines around the check)"
  E=/var/lib/nyxa-sophia-shadow/executor.mjs; sha256sum $E | cut -c1-16
  grep -n "sophia-intake\|binding\|untrusted_file\|lstat\|stat(" $E | cut -c1-220 | head -30
  echo "== who writes sophia-intake (code references, file names only + matching lines)"
  timeout 20 grep -rn "sophia-intake" /opt /var/lib/nyxa-authority-lifecycle /var/lib/nyxa-sophia-shadow /var/lib/nyxa-sophia-room-pilot /etc/systemd/system /usr/local/bin 2>/dev/null \
    | grep -v node_modules | grep -viE "secret|token|key" | cut -c1-240 | head -30
  echo "== units running as sentinelx or touching the lifecycle dir"
  grep -lE "User=sentinelx|nyxa-authority-lifecycle" /etc/systemd/system/*.service 2>/dev/null | while read -r u; do echo "-- $u"; grep -E "^(User|Group|ExecStart|ReadWritePaths|UMask)=" "$u" | cut -c1-200; done
  echo "== recent shadow failures"
  journalctl -u nyxa-sophia-shadow.service --since "-2d" --no-pager -o cat | grep -E "untrusted|Error" | sort | uniq -c | head -5
  echo INSPECT_DONE
 } > $OUT.tmp 2>&1
  sed -i -E 's/(sk-|eyJ)[A-Za-z0-9._-]+/<redacted>/g' $OUT.tmp; chgrp jo $OUT.tmp; chmod 0640 $OUT.tmp; mv $OUT.tmp $OUT; tail -3 $OUT;;
--verify) [ -s $OUT ] && echo INSPECT_WRITTEN || exit 1;;
--rollback) rm -f $OUT; echo REMOVED;;
*) exit 2;;
esac
