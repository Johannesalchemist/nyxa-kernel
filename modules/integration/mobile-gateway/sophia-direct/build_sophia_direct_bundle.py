#!/usr/bin/env python3
"""Generate the governed admin bundle for the Sophia-direct route (DRAFT, not submitted).
Convention: bundle supports --apply, --verify, --rollback; inputs pinned by SHA-256; no secrets printed.
Usage: build_sophia_direct_bundle.py --module sophia-direct.js --orig-sha <sha256 of live server.js> --out bundle.sh
Defaults are the production paths; tests override them. The route is registered DORMANT:
every caller gets 403 until SOPHIA_DIRECT_SERVICE_USERS is set in the Room process env (separate step).
"""
import argparse, hashlib, json, sys

SNIPPET = r"""// SOPHIA_DIRECT_V1_BEGIN (governed bundle; route is dormant until SOPHIA_DIRECT_SERVICE_USERS is set)
try {
  const { createSophiaDirect } = require('./sophia-direct');
  const _sdUsers = String(process.env.SOPHIA_DIRECT_SERVICE_USERS || '').split(',').map(function(s){return s.trim();}).filter(Boolean);
  app.post('/api/room/sophia', requireAuth, createSophiaDirect({
    persona: ROOM_AGENTS.sophia,
    callModel: function(sys, msgs){ return anthropicCall(sys, msgs, 'claude-sonnet-4-6', 512); },
    readBridge: sophiaReadGateway,
    getMemories: getUserMemories,
    resolveMemoryUser: async function(){ return null; },
    loadAgentContext: loadAgentContext,
  }, { serviceUsers: _sdUsers }));
} catch (e) { console.error('[SOPHIA_DIRECT] not registered:', e && e.message); }
// SOPHIA_DIRECT_V1_END
"""
ANCHOR = "// GET /api/room/history\napp.get('/api/room/history'"

TEMPLATE = r'''#!/bin/bash
# NYXA admin bundle: sophia-direct-v1 (DRAFT). --apply | --verify | --rollback
set -u
API="@API@"; SRC="@SRC@"; SHA="@SHA@"; ORIG="@ORIG@"; BK="@BK@"; TRIGGER="@TRIGGER@"; URL="@URL@"
S="$API/server.js"
sha() { sha256sum "$1" | cut -d' ' -f1; }
case "${1:-}" in
--apply)
  [ -f "$SRC" ] && [ ! -L "$SRC" ] && [ "$(sha "$SRC")" = "$SHA" ] || { echo SD_SOURCE_MISMATCH; exit 5; }
  [ -f "$S" ] && [ ! -L "$S" ] && [ "$(sha "$S")" = "$ORIG" ] || { echo SD_BASE_MISMATCH; exit 5; }
  grep -q "SOPHIA_DIRECT_V1_BEGIN" "$S" && { echo SD_ALREADY_APPLIED; exit 6; }
  command -v node >/dev/null || { echo SD_NO_NODE; exit 7; }
  [ -e "$BK/server.js.orig" ] && { echo SD_BACKUP_EXISTS; exit 6; }
  mkdir -p "$BK" && chmod 700 "$BK" || exit 8
  cp -p "$S" "$BK/server.js.orig" && [ "$(sha "$BK/server.js.orig")" = "$ORIG" ] || { echo SD_BACKUP_FAILED; exit 8; }
  python3 - "$S" "$BK/server.js.new" <<'PY' || { echo SD_PATCH_FAILED; exit 9; }
import sys
src, out = sys.argv[1], sys.argv[2]
anchor = @ANCHOR@
snippet = @SNIPPET@
s = open(src, encoding="utf-8").read()
assert s.count(anchor) == 1, "anchor count != 1"
open(out, "w", encoding="utf-8").write(s.replace(anchor, snippet + "\n" + anchor, 1))
PY
  node --check "$SRC" && cp "$BK/server.js.new" "$BK/check.js" && node --check "$BK/check.js" || { echo SD_SYNTAX_FAILED; exit 9; }
  rm -f "$BK/check.js"
  OWN="$(stat -c %u:%g "$S")"
  cp "$SRC" "$API/sophia-direct.js" && chown "$OWN" "$API/sophia-direct.js" 2>/dev/null; chmod 0644 "$API/sophia-direct.js"
  [ "$(sha "$API/sophia-direct.js")" = "$SHA" ] || { echo SD_COPY_FAILED; rm -f "$API/sophia-direct.js"; exit 8; }
  cat "$BK/server.js.new" > "$S" || { cat "$BK/server.js.orig" > "$S"; rm -f "$API/sophia-direct.js"; echo SD_WRITE_FAILED; exit 8; }
  date +%s > "$TRIGGER" || { echo SD_RESTART_TRIGGER_FAILED; exit 8; }
  echo "SD_APPLIED patched_sha=$(sha "$S") (restart triggered; run --verify)";;
--verify)
  grep -q "SOPHIA_DIRECT_V1_BEGIN" "$S" || { echo SD_NOT_PATCHED; exit 1; }
  [ "$(sha "$API/sophia-direct.js")" = "$SHA" ] || { echo SD_MODULE_MISMATCH; exit 1; }
  code=000
  for i in $(seq 1 20); do
    code="$(curl -s -m 3 -o /dev/null -w '%{http_code}' -X POST -H 'Content-Type: application/json' -d '{}' "$URL")"
    [ "$code" != "000" ] && break; sleep 2
  done
  case "$code" in 401|403) ;; *) echo "SD_ROUTE_PROBE_FAILED http=$code"; exit 1;; esac
  lcode="$(curl -s -m 3 -o /dev/null -w '%{http_code}' -X POST -H 'Content-Type: application/json' -d '{}' "${URL%/sophia}/message")"
  case "$lcode" in 401|403) ;; *) echo "SD_LEGACY_PROBE_FAILED http=$lcode"; exit 1;; esac
  echo "SD_VERIFIED sophia_unauth=$code legacy_unauth=$lcode (route dormant until SOPHIA_DIRECT_SERVICE_USERS is set)";;
--rollback)
  [ -f "$BK/server.js.orig" ] && [ "$(sha "$BK/server.js.orig")" = "$ORIG" ] || { echo SD_NO_VALID_BACKUP; exit 1; }
  cat "$BK/server.js.orig" > "$S" || { echo SD_RESTORE_FAILED; exit 1; }
  rm -f "$API/sophia-direct.js"
  [ "$(sha "$S")" = "$ORIG" ] || { echo SD_RESTORE_HASH_MISMATCH; exit 1; }
  date +%s > "$TRIGGER"
  echo SD_ROLLED_BACK;;
*) echo "usage: --apply|--verify|--rollback"; exit 2;;
esac
'''

def build(a):
    sha = hashlib.sha256(open(a.module, "rb").read()).hexdigest()
    s = TEMPLATE
    for k, v in {"@API@": a.api, "@SRC@": a.src, "@SHA@": sha, "@ORIG@": a.orig_sha,
                 "@BK@": a.bk_root + "/backup-sophia-direct-" + sha[:12], "@TRIGGER@": a.trigger, "@URL@": a.url}.items():
        s = s.replace(k, v)
    s = s.replace("@ANCHOR@", json.dumps(ANCHOR)).replace("@SNIPPET@", json.dumps(SNIPPET))
    open(a.out, "w").write(s)
    disp = "sophia-direct-v1: neue Route /api/room/sophia (dormant bis Service-Nutzer gesetzt), server.js-Patch, Room-Neustart. Rollback vorhanden."
    assert len(disp) <= 300
    open(a.out[:-3] + ".json" if a.out.endswith(".sh") else a.out + ".json", "w").write(json.dumps({"display": disp}))
    print(a.out, hashlib.sha256(s.encode()).hexdigest(), "module_sha", sha)

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--module", required=True); p.add_argument("--orig-sha", required=True); p.add_argument("--out", required=True)
    p.add_argument("--api", default="/opt/thechat/apps/console/api"); p.add_argument("--src", default="/home/jo/nyxa-sophia-direct/sophia-direct.js")
    p.add_argument("--bk-root", default="/var/lib/nyxa-admin"); p.add_argument("--trigger", default="/var/lib/nyxa-room-control/restart.trigger")
    p.add_argument("--url", default="http://127.0.0.1:3000/api/room/sophia")
    build(p.parse_args())
