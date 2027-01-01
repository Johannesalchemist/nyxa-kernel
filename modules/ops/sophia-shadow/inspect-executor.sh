#!/bin/bash
# Read-only, part 2: executor logic and one-shot state of the Sophia shadow test. Prints the executor code (no secrets
# expected; key-like strings redacted), unit/config metadata, file NAMES and metadata in pending/consumed/evidence, and for
# binding.json only its keys and whether binding_id/artifact match the root config. Changes nothing.
set -u; OUT=/var/lib/nyxa-admin/reports/sophia-shadow-inspect2.txt; S=/var/lib/nyxa-sophia-shadow; I=/var/lib/sentinelx/uploads/nyxa-passkey-v1/data/sophia-intake
case "${1:-}" in
--apply)
 {
  echo "at=$(date -u +%FT%TZ)"
  echo "== units"; systemctl cat nyxa-sophia-shadow.service nyxa-sophia-shadow.timer 2>&1 | grep -vE '^\s*$' | cut -c1-200
  echo "== $S tree (metadata)"; find $S -maxdepth 3 -printf '%p %u:%g %m %s %TY-%Tm-%Td\n' 2>/dev/null | head -40
  echo "== intake names (metadata)"; find $I -maxdepth 2 -printf '%p %u:%g %m %s %TY-%Tm-%Td\n' 2>/dev/null | head -20
  echo "== binding keys and match"; node -e '
    const fs=require("fs");const b=JSON.parse(fs.readFileSync(process.argv[1]));console.log("keys",Object.keys(b).join(","));
    for (const c of process.argv.slice(2)) { try { const j=JSON.parse(fs.readFileSync(c)); console.log(c,"binding_id_match",j.binding_id===b.binding_id); } catch(e) {} }' \
    $I/binding.json $(find $S -maxdepth 2 -name '*.json' 2>/dev/null | head -10)
  echo "== executor.mjs"; sed -n '1,200p' $S/executor.mjs | cut -c1-220
  echo INSPECT2_DONE
 } > $OUT.tmp 2>&1
  sed -i -E 's/(sk-|eyJ)[A-Za-z0-9._-]+/<redacted>/g; s/("(token|secret|key|private)[^"]*"\s*:\s*")[^"]+/\1<redacted>/Ig' $OUT.tmp; chgrp jo $OUT.tmp; chmod 0640 $OUT.tmp; mv $OUT.tmp $OUT; tail -2 $OUT;;
--verify) [ -s $OUT ] && echo INSPECT2_WRITTEN || exit 1;;
--rollback) rm -f $OUT; echo REMOVED;;
*) exit 2;;
esac
