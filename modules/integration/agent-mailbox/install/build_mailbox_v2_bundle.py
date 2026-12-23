#!/usr/bin/env python3
"""MAILBOX-DRIFT-01 deployment bundles (PREPARED, NOT INSTALLED). Three separate bundles = three separate passkey decisions, strictly sequential:
  deploy   replace the live mailbox core dist/toolbox/agentMailboxV1.js by the registered release. The v2-only states (ACKNOWLEDGED, SUPERSEDED) stay OFF
           (migration gate in the module: they need a root-owned marker). A full, restorability-checked snapshot of the store is taken first.
  enable   create the root-owned marker /var/lib/nyxa-agent-mailbox/.v2-states-enabled. One-way door for rollback: only after the first acceptance
           (verify-first-acceptance clean) and a fresh store snapshot.
  recovery gesondert autorisierter Recovery-Vorgang: restore the old module AFTER v2 state events exist. Never automatic. Switches the marker off, records
           every v2 event file with its hash, deletes nothing; the old generation will show those messages as BROKEN (still visible to their parties).
Scope: dist/toolbox/agentMailboxV1.js only. server.js / registry.js / toolPolicy.js are untouched and checked as preconditions (exit 4 on drift).
usage: build_mailbox_v2_bundle.py <deploy|enable|recovery> <release-dir (buildRelease output)> <out.sh> [--test-root DIR]
  --test-root builds a variant whose paths live under DIR and whose restart step is a no-op (local test of the file logic only)."""
import base64, hashlib, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]
sha = lambda b: hashlib.sha256(b).hexdigest(); b64 = lambda b: base64.b64encode(b).decode()
LIVE = {  # documented live hashes (toolbox_list registry, epoch d9685c309eb011c8, 2026-12-11T16:57Z)
  "toolbox/agentMailboxV1.js": "98be58105239d68f30924d5b82ba2f249b70c2ddecd96e8a332414ef3ca5ac1b",
  "server.js": "5ad526179690133ea1f0d460d8471ea7180a808f9f9dc630a556a63e883ea93d",
  "toolbox/registry.js": "6e27fe86e1002cc8cebef7edfb34fd6c478f7d07e11025c7322cb3b707e3ff8e",
  "policy/toolPolicy.js": "27b43794cb6d4b6ffded97e2f515501f76e6afe929dd8058269db9bbe75cabaf"}
KNOWN = "nyxa-claude-mcp-bridge-bound.service nyxa-governed-memory-mcp.service nyxa-claude-mcp-bridge.service nyxa-tunnel-client.service nyxa-mailbox-worker.timer"
kind, rel, out, *rest = sys.argv[1:]
if kind not in ("deploy", "enable", "recovery"): raise SystemExit("usage: kind must be deploy|enable|recovery")
test_root = rest[rest.index("--test-root") + 1] if "--test-root" in rest else None
man = json.loads((Path(rel) / "release-manifest.json").read_text()); f = man["files"][0]
payload = (Path(rel) / f["path"]).read_bytes()
if sha(payload) != f["sha256"] or len(payload) != f["bytes"]: raise SystemExit("BUNDLE_REFUSED: artifact != manifest")
if f["sha256"] == LIVE["toolbox/agentMailboxV1.js"]: raise SystemExit("BUNDLE_REFUSED: target equals live (nothing to deploy)")
if test_root:  # the trio does not exist locally: the test variant pins whatever dummy files the test placed under the test root
    for k in ("server.js", "toolbox/registry.js", "policy/toolPolicy.js"): LIVE[k] = sha((Path(test_root) / "opt/nyxa-governed-memory-mcp-runtime/dist" / k).read_bytes())
lib = (ROOT / "integration/order-chain/install/lib_runtime_consumers.sh").read_text()
P = (lambda p: f"{test_root}{p}") if test_root else (lambda p: p)
RT, STORE, BK = P("/opt/nyxa-governed-memory-mcp-runtime"), P("/var/lib/nyxa-agent-mailbox"), P("/var/lib/nyxa-admin/backup-mailbox-v2")
precheck = "\n".join(f'  [ "$(sha256sum $D/{k} | cut -d" " -f1)" = "{v}" ] || {{ echo "MBV2_INPUT_DRIFT {k}"; exit 4; }}' for k, v in LIVE.items())
trio_pre = "\n".join(f'  [ "$(sha256sum $D/{k} | cut -d" " -f1)" = "{v}" ] || {{ echo "MBV2_INPUT_DRIFT {k}"; exit 4; }}' for k, v in LIVE.items() if k != 'toolbox/agentMailboxV1.js')
trio_ok = "\n".join(f'  [ "$(sha256sum $D/{k} | cut -d" " -f1)" = "{v}" ] || exit 1' for k, v in LIVE.items() if k != 'toolbox/agentMailboxV1.js')
restart = ('stop_all() { echo "STOP (test variant: skipped)"; }; restart_all() { echo "RESTART (test variant: skipped)"; }; lc_requiesce() { :; }' if test_root else f"""SELF=$(sed -n 's#^0::.*/\\([^/]*\\.service\\)$#\\1#p' /proc/self/cgroup)
units() {{ {{ printf '%s\\n' {KNOWN}; runtime_consumers; }} | sort -u | grep -vx -- "${{SELF:-none}}"; }}""")   # NO existence filter here: a missing unit must abort at lc_begin (Codex m-7074afd8 CRITICAL: silent drop => "0 units VERIFIED"))
if not test_root: restart += "\nBUNDLE_ID=%s\n" % ("mailbox-v2-" + kind) + (Path(__file__).resolve().parents[2] / "service-lifecycle" / "lifecycle.sh").read_text()
PROBES = {"nyxa-claude-mcp-bridge.service": "listen", "nyxa-claude-mcp-bridge-bound.service": "listen", "nyxa-governed-memory-mcp.service": "listen",
          "nyxa-tunnel-client.service": "established", "desktop-commander-remote.service": "established", "nyxa-mailbox-worker.timer": "worker-timer"}
if not test_root:
    import base64 as _b64
    _pd = Path(__file__).resolve().parents[2] / "service-lifecycle" / "probes"
    restart += '\nLC_PROBE_DIR="${LC_DIR:-/var/lib/nyxa-admin/lifecycle}/probes"; install -d -m 0700 "${LC_DIR:-/var/lib/nyxa-admin/lifecycle}" && install -d -m 0700 "$LC_PROBE_DIR" || exit 7\n'
    for _u, _k in PROBES.items():
        restart += 'printf %s ' + _b64.b64encode((_pd / (_k + ".probe")).read_bytes()).decode() + ' | base64 -d > "$LC_PROBE_DIR/' + _u + '.probe" && chmod 700 "$LC_PROBE_DIR/' + _u + '.probe" || exit 7\n'
    restart += 'LC_REQUIRE_PROBES="' + " ".join(PROBES) + '"\n'
units_check = "true" if test_root else 'lc_verify_active || exit 1'
head = f"""#!/bin/bash
# MAILBOX-DRIFT-01 [{kind}]: mailbox core release {man['source_commit'][:12]} (sha256 {f['sha256'][:16]}). Pinned, reversible where stated. Scope: dist/toolbox/agentMailboxV1.js.
set -u; RT={RT}; D=$RT/dist; T=$D/toolbox/agentMailboxV1.js; STORE={STORE}; MARK=$STORE/.v2-states-enabled; W=$(mktemp -d); QUIET=0; BK={BK}
cleanup() {{ rm -rf "$W"; if [ "$QUIET" = 1 ]; then echo "MBV2_RESUME (consumers were stopped by this bundle)"; restart_all; fi; }}; trap cleanup EXIT
NEW={f['sha256']}; OLD={LIVE['toolbox/agentMailboxV1.js']}
die() {{ echo "MBV2_ABORT $*"; exit 7; }}
{lib}
{restart}
quiesce() {{ stop_all || die "could not stop the consumers"; QUIET=1; }}   # Codex HIGH (races): no consumer may write while this bundle inventories, snapshots or swaps
resume() {{ if restart_all; then QUIET=0; return 0; fi; return 1; }}
restore_file() {{ install -o "$(stat -c %U $BK/agentMailboxV1.js)" -g "$(stat -c %G $BK/agentMailboxV1.js)" -m "$(stat -c %a $BK/agentMailboxV1.js)" $BK/agentMailboxV1.js $T; }}
restore() {{ lc_requiesce && restore_file && restart_all && QUIET=0; }}   # Codex m-7074afd8 HIGH: consumers started by a failed resume are stopped again BEFORE the file is replaced
rollback_die() {{ if restore; then die "$1 (restored)"; else echo MBV2_ROLLBACK_FAILED; exit 8; fi; }}   # never claims "restored" when the restore itself failed (Codex m-c853b3bb)
# v2 event scan, fail CLOSED: a read error is not "zero events". Prints a number, or ERR (which no caller accepts as 0). Files listed in $W/v2.list.
v2_list() {{ : > $W/v2.list; find "$STORE" -type f -name 'e-*.json' -print0 > $W/ev.all 2>/dev/null || return 2
  while IFS= read -r -d '' f; do grep -qE '"state":"(ACKNOWLEDGED|SUPERSEDED)"' "$f" 2>/dev/null; r=$?; [ $r = 0 ] && printf '%s\\n' "$f" >> $W/v2.list; [ $r -ge 2 ] && return 2; done < $W/ev.all; return 0; }}
v2_events() {{ if v2_list; then wc -l < $W/v2.list; else echo ERR; fi; }}
marker() {{ [ -e "$MARK" ] && echo present || echo absent; }}
snap_ok() {{ [ -f $BK/store.tar ] && [ "$(sha256sum $BK/store.tar | cut -d' ' -f1)" = "$(cat $BK/store.tar.sha256 2>/dev/null)" ]; }}
live_manifest() {{ (cd "$STORE" && find . -type f -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum); }}
# full store snapshot + proof that it restores and that it is COMPLETE (Codex HIGH): consumers are stopped; the archive is extracted on the backup filesystem, its manifest is compared with the live store
# listed AFTER archiving, in both directions (a file added meanwhile, or missing from the archive, fails). Create-only store: existing files never change.
snapshot_store() {{
  local n=$1 free need R=$BK/.restore-check; need=$(( $(du -sb "$STORE" | cut -f1) * 3 + 1048576 )); free=$(df -B1 --output=avail "$BK" | tail -1)
  [ "$free" -gt "$need" ] || die "not enough space for snapshot on the backup filesystem ($free < $need)"
  tar --sort=name --numeric-owner -cf $BK/store.tar -C "$(dirname $STORE)" "$(basename $STORE)" || die "tar"
  sha256sum $BK/store.tar | cut -d' ' -f1 > $BK/store.tar.sha256
  rm -rf $R; mkdir $R && tar -xf $BK/store.tar -C $R --no-same-owner || die "restore-extract"
  (cd $R/"$(basename $STORE)" && find . -type f -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum) > $BK/store.manifest; rm -rf $R
  live_manifest > $BK/store.live.manifest || die "live manifest"
  cmp -s $BK/store.manifest $BK/store.live.manifest || die "snapshot differs from the live store (incomplete or store changed)"
  echo "SNAPSHOT_OK files=$(wc -l < $BK/store.manifest) tar_sha256=$(cat $BK/store.tar.sha256) label=$n"
}}
"""
if kind == "deploy":
    body = f"""case "${{1:-}}" in
--recover-services) lc_recover; exit $?;;
--abandon-tx) lc_abandon; exit $?;;
--apply)
  [ -e "$BK" ] && {{ echo MBV2_ALREADY_APPLIED; exit 3; }}
{precheck}
  [ -e "$MARK" ] && {{ echo "MBV2_ABORT marker present before first deployment"; exit 4; }}
  [ "$(v2_events)" = 0 ] || {{ echo "MBV2_ABORT v2 state events present before deployment"; exit 4; }}
  printf %s '{b64(payload)}' | base64 -d > $W/new.mjs; [ "$(sha256sum $W/new.mjs | cut -d' ' -f1)" = "$NEW" ] || exit 10
  node --check $W/new.mjs || exit 5
  node --input-type=module -e 'const M = await import(process.argv[1]); const s = await M.inbox("/nonexistent", {{contract:true}}, {{channel:"c", principalMap:{{c:"claude"}}}}); if (!M.STATES.includes("SUPERSEDED") || !M.STATES.includes("ACKNOWLEDGED") || typeof M.v2StatesEnabled !== "function" || typeof M.radius !== "function" || typeof M.sendMessage !== "function" || typeof M.transition !== "function" || typeof M.planTransition !== "function" || typeof M.loadMessage !== "function" || typeof M.principalOf !== "function" || s.runtime?.v2_states_enabled !== false || !/^[0-9a-f]{{64}}$/.test(s.contract_sha256 || "")) process.exit(1);' "file://$W/new.mjs" || exit 5
  quiesce
  [ "$(v2_events)" = 0 ] || die "v2 state events present or event scan failed (quiesced)"
  mkdir -m 700 $BK || die backup-dir
  cp -a $T $BK/agentMailboxV1.js && printf '%s %s\\n' "$OLD" "agentMailboxV1.js" > $BK/expected-old-hash || die backup
  [ "$(sha256sum $BK/agentMailboxV1.js | cut -d' ' -f1)" = "$OLD" ] || {{ rm -rf $BK; die "backup hash"; }}
  snapshot_store before-deploy || {{ rm -rf $BK; exit 7; }}
  install -o "$(stat -c %U $T)" -g "$(stat -c %G $T)" -m "$(stat -c %a $T)" $W/new.mjs $T || {{ rollback_die "install"; }}
  [ "$(sha256sum $T | cut -d' ' -f1)" = "$NEW" ] || {{ rollback_die "installed hash"; }}
  resume || {{ echo MBV2_ROLLING_BACK; if restore; then mv $BK $BK.auto-rolled-back-$(date -u +%s); exit 6; else echo MBV2_ROLLBACK_FAILED; exit 8; fi; }}
  echo MBV2_APPLIED;;
--verify)
  [ "$(sha256sum $T | cut -d' ' -f1)" = "$NEW" ] || exit 1
{trio_ok}
  snap_ok || {{ echo MBV2_SNAPSHOT_BROKEN; exit 1; }}
  {units_check}; echo "MBV2_VERIFIED v2_state_events=$(v2_events) marker=$(marker)";;
--verify-first-acceptance)   # the first acceptance must not create v2 states in the production store
  [ "$(sha256sum $T | cut -d' ' -f1)" = "$NEW" ] && snap_ok || exit 1
  [ "$(v2_events)" = 0 ] && [ "$(marker)" = absent ] || {{ echo "MBV2_FIRST_ACCEPTANCE_NOT_CLEAN v2_state_events=$(v2_events) marker=$(marker)"; exit 1; }}
  echo MBV2_FIRST_ACCEPTANCE_CLEAN;;
--rollback)   # automatic path: only while no v2 state event exists. There is no override here; see the separate recovery bundle.
  [ -d "$BK" ] || exit 1
  quiesce   # Codex HIGH: stop every writer first, THEN scan; a paused transition cannot complete after the scan
  [ "$(marker)" = absent ] || {{ echo "MBV2_ROLLBACK_REFUSED v2 marker present: run the enable bundle's --rollback first"; exit 9; }}
  [ "$(v2_events)" = 0 ] || {{ echo "MBV2_ROLLBACK_REFUSED v2_state_events=$(v2_events) (ERR = scan failed, fail closed): needs the separately authorised recovery bundle"; exit 9; }}
  if restore_file && resume; then mv $BK $BK.rolled-back-$(date -u +%s); echo MBV2_ROLLED_BACK; else echo MBV2_ROLLBACK_FAILED; exit 8; fi;;
*) exit 2;;
esac
"""
elif kind == "enable":
    body = f"""case "${{1:-}}" in
--apply)
  [ "$(sha256sum $T | cut -d' ' -f1)" = "$NEW" ] || {{ echo MBV2_ABORT module is not the release; exit 4; }}
{trio_pre}
  [ -d "$BK" ] && snap_ok || {{ echo MBV2_ABORT no valid deploy snapshot; exit 4; }}
  [ "$(marker)" = absent ] && [ "$(v2_events)" = 0 ] || {{ echo MBV2_ALREADY_ENABLED_OR_DIRTY; exit 3; }}
  mkdir -p $BK && mv -f $BK/store.tar $BK/store.before-enable.tar 2>/dev/null; mv -f $BK/store.tar.sha256 $BK/store.before-enable.tar.sha256; mv -f $BK/store.manifest $BK/store.before-enable.manifest
  quiesce
  [ "$(v2_events)" = 0 ] || die "v2 state events present or event scan failed (quiesced)"
  snapshot_store before-enable || die snapshot
  install -o root -g root -m 644 /dev/null "$MARK" && printf 'enabled by bundle %s\\n' "$(date -u +%FT%TZ)" > "$MARK" || die marker
  resume || die "consumers did not come back"
  echo MBV2_V2_ENABLED;;
--verify)
  [ "$(stat -c '%U:%a' "$MARK" 2>/dev/null)" = "root:644" ] && [ ! -L "$MARK" ] || {{ echo MBV2_MARKER_BAD; exit 1; }}
  echo "MBV2_V2_VERIFIED v2_state_events=$(v2_events)";;
--rollback)   # switching the states off again is always safe (fail closed); existing v2 events stay untouched
  rm -f "$MARK" && echo MBV2_V2_DISABLED;;
*) exit 2;;
esac
"""
else:
    body = f"""case "${{1:-}}" in
--apply)   # RECOVERY: restore the old module although v2 state events exist. Authorisation = the passkey on THIS bundle sha. Deletes nothing. Resumable: a failed restart can be retried.
  [ -e $BK/recovery-done ] && {{ echo MBV2_RECOVERY_ALREADY_RUN; exit 3; }}
  [ -d "$BK" ] && snap_ok || {{ echo MBV2_ABORT no valid snapshot; exit 4; }}
{trio_pre}
  H=$(sha256sum $T | cut -d' ' -f1)
  quiesce   # Codex HIGH: no consumer may write between the inventory and the marker removal
  if [ "$H" = "$NEW" ]; then
    v2_list || die "v2 event scan failed (fail closed)"
    {{ echo "v2_state_event_files=$(wc -l < $W/v2.list)"; LC_ALL=C sort $W/v2.list | xargs -r sha256sum; }} > $BK/recovery-record.tmp || die record
    sync; mv -f $BK/recovery-record.tmp $BK/recovery-record
    rm -f "$MARK"; [ "$(marker)" = absent ] || die "marker not removed"
    restore_file || {{ echo MBV2_RECOVERY_RESTORE_FAILED; exit 8; }}
  elif [ "$H" = "$OLD" ] && [ -f $BK/recovery-record ]; then echo MBV2_RECOVERY_RESUME
  else echo MBV2_ABORT module is neither the release nor the recorded old generation; exit 4; fi
  [ "$(sha256sum $T | cut -d' ' -f1)" = "$OLD" ] || {{ echo MBV2_RECOVERY_HASH_MISMATCH; exit 8; }}
  resume || {{ echo "MBV2_RECOVERY_RESTART_FAILED (record kept; run this bundle again to retry the restart)"; exit 8; }}
  date -u +%FT%TZ > $BK/recovery-done
  echo "MBV2_RECOVERED v2_event_files=$(head -1 $BK/recovery-record | cut -d= -f2) (kept; old generation shows them as BROKEN)";;
--verify)   # the record is checked by content: every listed file must still hash as recorded, and no v2 event may exist that the record does not list
  [ "$(sha256sum $T | cut -d' ' -f1)" = "$OLD" ] || exit 1
{trio_ok}
  [ "$(marker)" = absent ] && [ -f $BK/recovery-record ] && [ -f $BK/recovery-done ] || exit 1
  tail -n +2 $BK/recovery-record > $W/rec.sums; if [ -s $W/rec.sums ]; then sha256sum -c --quiet $W/rec.sums || {{ echo MBV2_RECORD_HASH_MISMATCH; exit 1; }}; fi
  v2_list || {{ echo MBV2_SCAN_FAILED; exit 1; }}
  [ "$(wc -l < $W/v2.list)" = "$(head -1 $BK/recovery-record | cut -d= -f2)" ] || {{ echo MBV2_RECORD_INCOMPLETE; exit 1; }}
  while IFS= read -r f; do grep -qF "  $f" $BK/recovery-record || {{ echo "MBV2_RECORD_INCOMPLETE $f"; exit 1; }}; done < $W/v2.list
  {units_check}; echo MBV2_RECOVERY_VERIFIED;;
*) exit 2;;
esac
"""
s = head + body
Path(out).write_text(s); print("BUNDLE", kind, sha(s.encode()), "payload", f["sha256"][:16], "commit", man["source_commit"][:12])
