#!/bin/bash
# exp-ab-01: READ-ONLY export of the exp-ab-01-raw-v1 records that ChatGPT stored as governed memory candidates in the
# tunnel's data dir (separate from the Claude bridge's store). Writes one report readable by jo; changes nothing else.
set -u; SRC=/opt/nyxa-governed-memory-mcp-runtime/data-tunnel-v2; OUT=/var/lib/nyxa-admin/reports/exp-ab-raw-export.jsonl
case "${1:-}" in
--apply)
  [ -d "$SRC" ] || { echo EXPORT_NO_SRC; exit 3; }
  mkdir -p -m 0750 /var/lib/nyxa-admin/reports; chgrp jo /var/lib/nyxa-admin/reports
  grep -rh --include='*.jsonl' --include='*.json' -E 'exp-ab-0[12]-raw-v1' "$SRC" | head -c 2000000 > "$OUT.tmp"
  chgrp jo "$OUT.tmp"; chmod 0640 "$OUT.tmp"; mv "$OUT.tmp" "$OUT"; echo "EXPORTED $(wc -l < "$OUT") lines sha256 $(sha256sum "$OUT" | cut -c1-16)";;
--verify) [ -f "$OUT" ] && echo EXPORT_VERIFIED || exit 1;;
--rollback) rm -f "$OUT" "$OUT.tmp"; echo EXPORT_REMOVED;;
*) exit 2;;
esac
