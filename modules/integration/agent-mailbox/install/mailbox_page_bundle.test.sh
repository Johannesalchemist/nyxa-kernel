#!/bin/bash
# Local test of the MAILBOX-PAGE-01 bundle against a FAKE root (restart steps are no-ops). Proves the file logic, pins, snapshot, verify, byte-exact rollback.
# Does NOT prove the live system (that is --verify on Server B plus a real paged read).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; W="$(mktemp -d)"; trap 'rm -rf "$W"' EXIT; R="$W/root"; fail() { echo "PAGE-BUNDLE TEST FAIL: $*"; exit 1; }
D="$R/opt/nyxa-governed-memory-mcp-runtime/dist"; mkdir -p "$D/toolbox" "$D/policy" "$R/var/lib/nyxa-agent-mailbox/m-aaa" "$R/var/lib/nyxa-admin"
git -C "$HERE" show 8621327:modules/integration/agent-mailbox/agentMailboxV1.mjs | sed "s/MAX_OPEN_PER_SENDER = 100;/MAX_OPEN_PER_SENDER = 500;/" > "$D/toolbox/agentMailboxV1.js"
echo s > "$D/server.js"; echo r > "$D/toolbox/registry.js"; echo p > "$D/policy/toolPolicy.js"; echo '{"x":1}' > "$R/var/lib/nyxa-agent-mailbox/m-aaa/message.json"
OLDSHA=$(sha256sum "$D/toolbox/agentMailboxV1.js" | cut -d' ' -f1); [ "$OLDSHA" = fbfa545ed63be2e6a39b1ce6812da6ab8b436e185501dbcf150145282ae275bc ] || fail "live fixture hash"
python3 -I "$HERE/build_mailbox_page_bundle.py" "$W/b.sh" --test-root "$R" > "$W/build.txt"; B="$W/b.sh"
python3 -I "$HERE/build_mailbox_page_bundle.py" "$W/b2.sh" --test-root "$R" >/dev/null; cmp "$B" "$W/b2.sh" || fail "bundle not reproducible"
# the behavioural test discriminates: the OLD module (no paging) must fail it
bash -c "$(sed -n "/^cat > \$W\/smoke.mjs/,/^EOSMOKE/p" "$B" | sed '1d;$d' | sed "1i cat > $W/smoke.mjs <<'EOS'" | sed '$a EOS')"; node "$W/smoke.mjs" "$D/toolbox/agentMailboxV1.js" > "$W/old-smoke.txt" 2>&1 && fail "old module must FAIL the paging test"
bash "$B" --apply > "$W/apply.log" 2>&1 || { cat "$W/apply.log"; fail apply; }; grep -q MBP_APPLIED "$W/apply.log" || fail "applied marker"
bash "$B" --apply > "$W/again.log" 2>&1 && fail "second apply must be refused"; grep -q MBP_ALREADY_APPLIED "$W/again.log" || fail "idempotence message"
# executor recovery: the installed file is damaged between a successful apply and verify -> verify fails, rollback must still work and is byte-exact
echo "broken(" >> "$D/toolbox/agentMailboxV1.js"; bash "$B" --verify > "$W/v0.log" 2>&1 && fail "damaged file not detected"; grep -q MBP_MODULE_HASH_BAD "$W/v0.log" || fail "damage text"
bash "$B" --rollback > "$W/rb0.log" 2>&1 || { cat "$W/rb0.log"; fail "recovery rollback blocked"; }; [ "$(sha256sum "$D/toolbox/agentMailboxV1.js" | cut -d' ' -f1)" = "$OLDSHA" ] || fail "recovery not byte-exact"
# the acceptance mark cannot be written: verify fails, no mark is left, recovery of a damaged file still works
bash "$B" --apply > "$W/apply1b.log" 2>&1 || { cat "$W/apply1b.log"; fail "apply 1b"; }; mkdir "$R/var/lib/nyxa-admin/backup-mailbox-page01/accepted.tmp"
bash "$B" --verify > "$W/v1b.log" 2>&1 && fail "mark failure must fail verify"; grep -q MBP_ACCEPT_MARK_FAILED "$W/v1b.log" || fail "mark failure text"; [ ! -e "$R/var/lib/nyxa-admin/backup-mailbox-page01/accepted" ] || fail "mark left behind"
echo "broken(" >> "$D/toolbox/agentMailboxV1.js"; bash "$B" --rollback > "$W/rb1b.log" 2>&1 || { cat "$W/rb1b.log"; fail "recovery after mark failure blocked"; }; [ "$(sha256sum "$D/toolbox/agentMailboxV1.js" | cut -d' ' -f1)" = "$OLDSHA" ] || fail "recovery 1b not byte-exact"
sleep 1   # the archived backup name carries the second
bash "$B" --apply > "$W/apply2.log" 2>&1 || { cat "$W/apply2.log"; fail "apply after recovery"; }
bash "$B" --verify > "$W/verify.log" 2>&1 || { cat "$W/verify.log"; fail verify; }; grep -q "MBP_VERIFIED paging=ok limit=500" "$W/verify.log" || fail "verified marker"
# a lost message makes --verify fail
cp -a "$R/var/lib/nyxa-agent-mailbox" "$W/store.keep"; rm "$R/var/lib/nyxa-agent-mailbox/m-aaa/message.json"; bash "$B" --verify > "$W/lost.log" 2>&1 && fail "lost message not detected"; grep -q MBP_STORE_LOST_OR_CHANGED "$W/lost.log" || fail "lost message text"; cp -a "$W/store.keep/m-aaa/message.json" "$R/var/lib/nyxa-agent-mailbox/m-aaa/message.json"
# a changed trio file makes --verify fail
echo x >> "$D/server.js"; bash "$B" --verify > "$W/trio.log" 2>&1 && fail "trio change not detected"; echo s > "$D/server.js"
# rollback refuses a file it did not install, and a damaged backup (nothing is changed in both cases)
cp -p "$D/toolbox/agentMailboxV1.js" "$W/inst.js"; echo "// later change" >> "$D/toolbox/agentMailboxV1.js"; H=$(sha256sum "$D/toolbox/agentMailboxV1.js"); bash "$B" --rollback > "$W/r1.log" 2>&1 && fail "rollback over a later change"; grep -q "MBP_ROLLBACK_REFUSED the live" "$W/r1.log" || fail "refusal text 1"; [ "$H" = "$(sha256sum "$D/toolbox/agentMailboxV1.js")" ] || fail "refused rollback changed the file"; cp -p "$W/inst.js" "$D/toolbox/agentMailboxV1.js"
BKD="$R/var/lib/nyxa-admin/backup-mailbox-page01"; cp -p "$BKD/agentMailboxV1.js" "$W/bk.js"; echo x >> "$BKD/agentMailboxV1.js"; bash "$B" --rollback > "$W/r2.log" 2>&1 && fail "rollback from a damaged backup"; grep -q "MBP_ROLLBACK_REFUSED backup" "$W/r2.log" || fail "refusal text 2"; cmp -s "$W/inst.js" "$D/toolbox/agentMailboxV1.js" || fail "file changed"; cp -p "$W/bk.js" "$BKD/agentMailboxV1.js"
bash "$B" --rollback > "$W/rb.log" 2>&1 || { cat "$W/rb.log"; fail rollback; }
[ "$(sha256sum "$D/toolbox/agentMailboxV1.js" | cut -d' ' -f1)" = "$OLDSHA" ] || fail "rollback not byte-exact"
# drift refusals
echo "// drift" >> "$D/toolbox/agentMailboxV1.js"; bash "$B" --apply > "$W/drift.log" 2>&1 && fail "module drift must refuse"; grep -q MBP_INPUT_DRIFT "$W/drift.log" || fail "drift message"
echo "SANDBOX PASS (reproducible bundle, discriminating paging test, apply, idempotence, verify, lost-message and trio-change detection, byte-exact rollback, drift refusal)"
