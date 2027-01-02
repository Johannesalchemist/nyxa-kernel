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
# Codex m-8fd258fd: without the intact list from before nothing is accepted, whatever the store looks like
BKD="$R/var/lib/nyxa-admin/backup-mailbox-page01"; rm "$BKD/accepted"
for how in missing empty changed; do cp "$BKD/store.before.manifest" "$W/m.keep"; case $how in missing) rm "$BKD/store.before.manifest";; empty) : > "$BKD/store.before.manifest";; changed) echo x >> "$BKD/store.before.manifest";; esac
  bash "$B" --verify > "$W/base.log" 2>&1 && fail "verify without baseline ($how)"; grep -q MBP_BASELINE_MISSING_OR_CHANGED "$W/base.log" || fail "baseline text ($how)"; [ ! -e "$BKD/accepted" ] || fail "accepted without baseline ($how)"; cp "$W/m.keep" "$BKD/store.before.manifest"; done
for tool in comm sort; do mkdir -p "$W/bin"; printf '#!/bin/bash\nexit 1\n' > "$W/bin/$tool"; chmod +x "$W/bin/$tool"; PATH="$W/bin:$PATH" bash "$B" --verify > "$W/tool.log" 2>&1 && fail "verify with a failing $tool"; [ ! -e "$BKD/accepted" ] || fail "accepted with a failing $tool"; rm "$W/bin/$tool"; done
bash "$B" --verify > "$W/v3.log" 2>&1 || { cat "$W/v3.log"; fail "verify again"; }
# Codex m-3897eb6e: a hash tool that fails for one file, with an empty or missing checksum file, proves nothing (the other hashes still work)
for f in store.before.manifest store.tar; do for how in newline missing; do cp "$BKD/$f.sha256" "$W/h.keep"; [ $how = newline ] && echo > "$BKD/$f.sha256" || rm "$BKD/$f.sha256"
  printf '#!/bin/bash\n[ "$(readlink /proc/$$/fd/0)" = "%s" ] && exit 1; case "$*" in *%s) exit 1;; esac; exec %s "$@"\n' "$BKD/$f" "$f" "$(command -v sha256sum)" > "$W/bin/sha256sum"; chmod +x "$W/bin/sha256sum"; rm -f "$BKD/accepted"
  PATH="$W/bin:$PATH" bash "$B" --verify > "$W/hf.log" 2>&1 && fail "verify with a failed hash ($f $how)"; grep -q "MBP_BASELINE_MISSING\|MBP_SNAPSHOT_BROKEN" "$W/hf.log" || { cat "$W/hf.log"; fail "failed hash text ($f $how)"; }; rm "$W/bin/sha256sum"; bash "$B" --verify > /dev/null 2>&1 && fail "verify with a $how checksum ($f)"; cp "$W/h.keep" "$BKD/$f.sha256"; done; done
bash "$B" --verify > "$W/v4.log" 2>&1 || { cat "$W/v4.log"; fail "verify 4"; }
# a changed trio file makes --verify fail
echo x >> "$D/server.js"; bash "$B" --verify > "$W/trio.log" 2>&1 && fail "trio change not detected"; echo s > "$D/server.js"
# rollback refuses a file it did not install, and a damaged backup (nothing is changed in both cases)
cp -p "$D/toolbox/agentMailboxV1.js" "$W/inst.js"; echo "// later change" >> "$D/toolbox/agentMailboxV1.js"; H=$(sha256sum "$D/toolbox/agentMailboxV1.js"); bash "$B" --rollback > "$W/r1.log" 2>&1 && fail "rollback over a later change"; grep -q "MBP_ROLLBACK_REFUSED the live" "$W/r1.log" || fail "refusal text 1"; [ "$H" = "$(sha256sum "$D/toolbox/agentMailboxV1.js")" ] || fail "refused rollback changed the file"; cp -p "$W/inst.js" "$D/toolbox/agentMailboxV1.js"
BKD="$R/var/lib/nyxa-admin/backup-mailbox-page01"; cp -p "$BKD/agentMailboxV1.js" "$W/bk.js"; echo x >> "$BKD/agentMailboxV1.js"; bash "$B" --rollback > "$W/r2.log" 2>&1 && fail "rollback from a damaged backup"; grep -q "MBP_ROLLBACK_REFUSED backup" "$W/r2.log" || fail "refusal text 2"; cmp -s "$W/inst.js" "$D/toolbox/agentMailboxV1.js" || fail "file changed"; cp -p "$W/bk.js" "$BKD/agentMailboxV1.js"
bash "$B" --rollback > "$W/rb.log" 2>&1 || { cat "$W/rb.log"; fail rollback; }
[ "$(sha256sum "$D/toolbox/agentMailboxV1.js" | cut -d' ' -f1)" = "$OLDSHA" ] || fail "rollback not byte-exact"
# Codex m-8fd258fd: a replacement that fails or is cut off leaves a complete module; consumers never start on a missing or unknown one
sleep 1; printf '#!/bin/bash\nhead -c 100 "${@: -2:1}" > "${@: -1}"; exit 1\n' > "$W/bin/install"; chmod +x "$W/bin/install"
PATH="$W/bin:$PATH" bash "$B" --apply > "$W/half.log" 2>&1 && fail "failed install must fail apply"; [ "$(sha256sum "$D/toolbox/agentMailboxV1.js" | cut -d' ' -f1)" = "$OLDSHA" ] || fail "module damaged by a failed install"; grep -q MBP_ROLLBACK_FAILED "$W/half.log" || fail "a restore that failed must say so"; grep -q MBP_NOT_RESUMED "$W/half.log" || fail "after a failed restore nothing starts by itself"
rm "$W/bin/install"; bash "$B" --rollback > "$W/rbh.log" 2>&1 || { cat "$W/rbh.log"; fail "rollback after a failed install"; }
sleep 1; bash "$B" --apply > "$W/a4.log" 2>&1 || { cat "$W/a4.log"; fail "apply 4"; }; echo "broken(" > "$D/toolbox/agentMailboxV1.js"; printf '#!/bin/bash\nexit 1\n' > "$W/bin/install"; chmod +x "$W/bin/install"
PATH="$W/bin:$PATH" bash "$B" --rollback > "$W/rbu.log" 2>&1 && fail "failed restore must fail rollback"; grep -q "nothing was stopped" "$W/rbu.log" || fail "failed restore text"; grep -q "MBP_RESUME \|RESTART\|STOP (" "$W/rbu.log" && fail "consumers touched although the module is unknown"
bash "$B" --recover-services > "$W/rec.log" 2>&1 && fail "recover on an unknown module"; grep -q MBP_RECOVER_REFUSED "$W/rec.log" || fail "recover text"
# a stop that fails half way starts consumers by itself: at that moment the original must be back already
sed "s#stop_all() { echo \"STOP (test variant: skipped)\"; }#stop_all() { sha256sum < \"\$T\" > $W/at-stop; return 1; }#" "$B" > "$W/b-halfstop.sh"; cmp -s "$B" "$W/b-halfstop.sh" && fail "mock not in place"
bash "$W/b-halfstop.sh" --rollback > "$W/hs.log" 2>&1 && fail "rollback with a failed stop"; grep -q "^$OLDSHA" "$W/at-stop" || { cat "$W/hs.log"; fail "consumers could start on a damaged module"; }
rm "$W/bin/install"; bash "$B" --rollback > "$W/rbv.log" 2>&1 || { cat "$W/rbv.log"; fail "second rollback"; }; [ "$(sha256sum "$D/toolbox/agentMailboxV1.js" | cut -d' ' -f1)" = "$OLDSHA" ] || fail "second rollback not byte-exact"
# somebody else changes the module while the snapshot is taken: nothing is installed, their file stays, consumers do not start on it, no backup is left
sleep 1; printf '#!/bin/bash\necho "// other" >> "%s"; exec %s "$@"\n' "$D/toolbox/agentMailboxV1.js" "$(command -v tar)" > "$W/bin/tar"; chmod +x "$W/bin/tar"; PATH="$W/bin:$PATH" bash "$B" --apply > "$W/race.log" 2>&1 && fail "apply over a concurrent change"; rm "$W/bin/tar"
grep -q "changed while" "$W/race.log" && grep -q MBP_NOT_RESUMED "$W/race.log" && [ ! -e "$BKD" ] && tail -1 "$D/toolbox/agentMailboxV1.js" | grep -q "// other" || { cat "$W/race.log"; fail "concurrent change"; }; sed -i '$d' "$D/toolbox/agentMailboxV1.js"
# an abort before anything was replaced: consumers start again on the original, the error code stays; a failed start is an error of its own
printf '#!/bin/bash\nexit 1\n' > "$W/bin/tar"; chmod +x "$W/bin/tar"; rc=0; PATH="$W/bin:$PATH" bash "$B" --apply > "$W/tar.log" 2>&1 || rc=$?; [ $rc = 7 ] && grep -q "MBP_RESUME (" "$W/tar.log" || fail "abort before the replacement (rc $rc)"
sed 's/restart_all() { echo "RESTART (test variant: skipped)"; }/restart_all() { false; }/' "$B" > "$W/b-norestart.sh"; rc=0; PATH="$W/bin:$PATH" bash "$W/b-norestart.sh" --apply > "$W/nr.log" 2>&1 || rc=$?; [ $rc = 8 ] && grep -q MBP_RESUME_FAILED "$W/nr.log" || { cat "$W/nr.log"; fail "failed start not reported (rc $rc)"; }; rm "$W/bin/tar"
# consumers cannot be started on the new module: the old one is restored; they still cannot start: nothing is started by the exit trap
bash "$W/b-norestart.sh" --apply > "$W/nr2.log" 2>&1 && fail "apply without a running consumer"; grep -q MBP_NOT_RESUMED "$W/nr2.log" && ! grep -q "MBP_RESUME (" "$W/nr2.log" || { cat "$W/nr2.log"; fail "trap restarted after a failed restore"; }; [ "$(sha256sum "$D/toolbox/agentMailboxV1.js" | cut -d' ' -f1)" = "$OLDSHA" ] || fail "old module not back"
bash "$B" --rollback > "$W/nr3.log" 2>&1 || { cat "$W/nr3.log"; fail "rollback after failed starts"; }
# a cut-off smoke script is no proof
sed 's/^cat > $W\/smoke.mjs <</head -c 0 > $W\/smoke.mjs <</' "$B" > "$W/b-nosmoke.sh"; cmp -s "$B" "$W/b-nosmoke.sh" && fail "mock 2 not in place"; bash "$W/b-nosmoke.sh" --apply > "$W/ns.log" 2>&1 && fail "apply without a behaviour test"; grep -q MBP_SMOKE_DAMAGED "$W/ns.log" && [ ! -e "$BKD" ] || { cat "$W/ns.log"; fail "smoke text"; }
# a failed stat is no "same file system"
printf '#!/bin/bash\ncase "$*" in "-c %%d "*toolbox) exit 1;; esac; exec %s "$@"\n' "$(command -v stat)" > "$W/bin/stat"; chmod +x "$W/bin/stat"; PATH="$W/bin:$PATH" bash "$B" --apply > "$W/st.log" 2>&1 && fail "apply with a failed stat"; grep -q "not on one file system" "$W/st.log" && [ ! -e "$BKD" ] || { cat "$W/st.log"; fail "failed stat text"; }; rm "$W/bin/stat"
# an earlier attempt whose rollback restored the file but could not prove the restart: the next apply takes it up and keeps the old backup; other leftovers are refused
sleep 1; bash "$W/b-norestart.sh" --apply > "$W/u1.log" 2>&1 && fail "apply without restart"; bash "$W/b-norestart.sh" --rollback > "$W/u2.log" 2>&1 && fail "rollback without restart"; [ -d "$BKD" ] || fail "backup must stay"
cp "$BKD/agentMailboxV1.js" "$W/u.keep"; echo x >> "$BKD/agentMailboxV1.js"; bash "$B" --apply > "$W/u3.log" 2>&1 && fail "apply over a damaged earlier backup"; grep -q MBP_ALREADY_APPLIED "$W/u3.log" || fail "damaged leftover text"; cat "$W/u.keep" > "$BKD/agentMailboxV1.js"
touch "$BKD/accepted"; bash "$B" --apply > /dev/null 2>&1 && fail "apply over an accepted installation"; rm "$BKD/accepted"
bash "$B" --apply > "$W/u4.log" 2>&1 || { cat "$W/u4.log"; fail "apply after an unfinished attempt"; }; grep -q MBP_PREVIOUS_ATTEMPT_KEPT "$W/u4.log" && ls -d "$BKD".unfinished-* > /dev/null || fail "earlier backup not kept"
bash "$B" --verify > "$W/u5.log" 2>&1 || { cat "$W/u5.log"; fail "verify after take-up"; }; sleep 1; bash "$B" --rollback > "$W/u6.log" 2>&1 || fail "rollback after take-up"; [ "$(sha256sum "$D/toolbox/agentMailboxV1.js" | cut -d' ' -f1)" = "$OLDSHA" ] || fail "take-up rollback not byte-exact"
# drift refusals
echo "// drift" >> "$D/toolbox/agentMailboxV1.js"; bash "$B" --apply > "$W/drift.log" 2>&1 && fail "module drift must refuse"; grep -q MBP_INPUT_DRIFT "$W/drift.log" || fail "drift message"
echo "SANDBOX PASS (reproducible bundle, discriminating paging test, apply, idempotence, verify, lost-message and trio-change detection, byte-exact rollback, drift refusal)"
