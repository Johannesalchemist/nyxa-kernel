#!/bin/bash
# Local test of the MAILBOX-LIMIT-500 bundle against a FAKE root (restart steps are no-ops). Proves the file logic, pins, snapshot, verify, byte-exact rollback.
# Does NOT prove the live system (that is --verify on Server B plus a real send beyond 100).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; W="$(mktemp -d)"; trap 'rm -rf "$W"' EXIT; R="$W/root"; fail() { echo "LIMIT-BUNDLE TEST FAIL: $*"; exit 1; }
D="$R/opt/nyxa-governed-memory-mcp-runtime/dist"; mkdir -p "$D/toolbox" "$D/policy" "$R/var/lib/nyxa-agent-mailbox/m-aaa" "$R/var/lib/nyxa-admin"
git -C "$HERE" show 8621327:modules/integration/agent-mailbox/agentMailboxV1.mjs > "$D/toolbox/agentMailboxV1.js"
echo s > "$D/server.js"; echo r > "$D/toolbox/registry.js"; echo p > "$D/policy/toolPolicy.js"; echo '{"x":1}' > "$R/var/lib/nyxa-agent-mailbox/m-aaa/message.json"
OLDSHA=$(sha256sum "$D/toolbox/agentMailboxV1.js" | cut -d' ' -f1); [ "$OLDSHA" = 98be58105239d68f30924d5b82ba2f249b70c2ddecd96e8a332414ef3ca5ac1b ] || fail "live fixture hash"
python3 -I "$HERE/build_mailbox_limit_bundle.py" "$W/b.sh" --test-root "$R" > "$W/build.txt"; B="$W/b.sh"
python3 -I "$HERE/build_mailbox_limit_bundle.py" "$W/b2.sh" --test-root "$R" >/dev/null; cmp "$B" "$W/b2.sh" || fail "bundle not reproducible"
# the behavioural test discriminates: the OLD module (limit 100) must fail it
bash -c "$(sed -n "/^cat > \$W\/smoke.mjs/,/^EOSMOKE/p" "$B" | sed '1d;$d' | sed "1i cat > $W/smoke.mjs <<'EOS'" | sed '$a EOS')"; node "$W/smoke.mjs" "$D/toolbox/agentMailboxV1.js" > "$W/old-smoke.txt" 2>&1 && fail "old module must FAIL the 500-limit behaviour test"
bash "$B" --apply > "$W/apply.log" 2>&1 || { cat "$W/apply.log"; fail apply; }; grep -q MBL_APPLIED "$W/apply.log" || fail "applied marker"
bash "$B" --apply > "$W/again.log" 2>&1 && fail "second apply must be refused"; grep -q MBL_ALREADY_APPLIED "$W/again.log" || fail "idempotence message"
bash "$B" --verify > "$W/verify.log" 2>&1 || { cat "$W/verify.log"; fail verify; }; grep -q "MBL_VERIFIED limit=500" "$W/verify.log" || fail "verified marker"
[ "$(diff <(cat "$D/toolbox/agentMailboxV1.js") <(git -C "$HERE" show 8621327:modules/integration/agent-mailbox/agentMailboxV1.mjs) | grep -c '^[<>]')" = 2 ] || fail "installed module differs by more than one line"
# a lost message makes --verify fail
cp -a "$R/var/lib/nyxa-agent-mailbox" "$W/store.keep"; rm "$R/var/lib/nyxa-agent-mailbox/m-aaa/message.json"; bash "$B" --verify > "$W/lost.log" 2>&1 && fail "lost message not detected"; grep -q MBL_STORE_LOST_OR_CHANGED "$W/lost.log" || fail "lost message text"; cp -a "$W/store.keep/m-aaa/message.json" "$R/var/lib/nyxa-agent-mailbox/m-aaa/message.json"
# a changed trio file makes --verify fail
echo x >> "$D/server.js"; bash "$B" --verify > "$W/trio.log" 2>&1 && fail "trio change not detected"; echo s > "$D/server.js"
bash "$B" --rollback > "$W/rb.log" 2>&1 || { cat "$W/rb.log"; fail rollback; }
[ "$(sha256sum "$D/toolbox/agentMailboxV1.js" | cut -d' ' -f1)" = "$OLDSHA" ] || fail "rollback not byte-exact"
# drift refusals
echo "// drift" >> "$D/toolbox/agentMailboxV1.js"; bash "$B" --apply > "$W/drift.log" 2>&1 && fail "module drift must refuse"; grep -q MBL_INPUT_DRIFT "$W/drift.log" || fail "drift message"
echo "SANDBOX PASS (reproducible bundle, discriminating limit test, apply, idempotence, verify, lost-message and trio-change detection, byte-exact rollback, drift refusal)"
