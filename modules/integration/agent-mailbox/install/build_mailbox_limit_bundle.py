#!/usr/bin/env python3
"""MAILBOX-LIMIT-500 (Johannes' Uebergangsfreigabe 2026-12-21): raise MAX_OPEN_PER_SENDER 100 -> 500 in the LIVE generation of the mailbox core.
PREPARED, NOT INSTALLED. One passkey decision. Scope: dist/toolbox/agentMailboxV1.js ONLY, and inside it exactly one constant.
The target is the live generation (commit 8621327, sha256 98be5810...) with that single token replaced - NOT the V2 release (which stays HOLD).
Nothing else changes: not the state machine, identity derivation, gates, trio (server.js/registry.js/toolPolicy.js, pinned as preconditions), store or consumers' config.
No mailbox cleanup, no store write by the bundle (a full verified snapshot is taken first). Rollback restores the old file byte-exact.
usage: build_mailbox_limit_bundle.py <out.sh> [--test-root DIR] [--attempt N]   (N only adds a comment line: a renewed approval needs a NEW bundle sha, never a reused one)"""
import base64, hashlib, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]
sha = lambda b: hashlib.sha256(b).hexdigest(); b64 = lambda b: base64.b64encode(b).decode()
LIVE_COMMIT = "8621327"; OLD_TOKEN = b"MAX_OPEN_PER_SENDER = 100;"; NEW_TOKEN = b"MAX_OPEN_PER_SENDER = 500;"
LIVE = {"toolbox/agentMailboxV1.js": "98be58105239d68f30924d5b82ba2f249b70c2ddecd96e8a332414ef3ca5ac1b",
  "server.js": "5ad526179690133ea1f0d460d8471ea7180a808f9f9dc630a556a63e883ea93d", "toolbox/registry.js": "6e27fe86e1002cc8cebef7edfb34fd6c478f7d07e11025c7322cb3b707e3ff8e",
  "policy/toolPolicy.js": "27b43794cb6d4b6ffded97e2f515501f76e6afe929dd8058269db9bbe75cabaf"}
out, *rest = sys.argv[1:]
test_root = rest[rest.index("--test-root") + 1] if "--test-root" in rest else None
attempt = int(rest[rest.index("--attempt") + 1]) if "--attempt" in rest else 1
old = subprocess.run(["git", "-C", str(ROOT.parent), "show", f"{LIVE_COMMIT}:modules/integration/agent-mailbox/agentMailboxV1.mjs"], capture_output=True, check=True).stdout
if sha(old) != LIVE["toolbox/agentMailboxV1.js"]: raise SystemExit("BUNDLE_REFUSED: commit file != documented live hash")
if old.count(OLD_TOKEN) != 1: raise SystemExit("BUNDLE_REFUSED: constant not found exactly once")
new = old.replace(OLD_TOKEN, NEW_TOKEN); assert len(new) == len(old) and new.count(NEW_TOKEN) == 1
import difflib; d = [l for l in difflib.unified_diff(old.decode().splitlines(), new.decode().splitlines(), lineterm="", n=0) if l[:1] in "+-" and l[:3] not in ("+++", "---")]
if len(d) != 2: raise SystemExit("BUNDLE_REFUSED: diff is not exactly one line")
if test_root:
    for k in ("server.js", "toolbox/registry.js", "policy/toolPolicy.js"): LIVE[k] = sha((Path(test_root) / "opt/nyxa-governed-memory-mcp-runtime/dist" / k).read_bytes())
lib = (ROOT / "integration/order-chain/install/lib_runtime_consumers.sh").read_text()
P = (lambda p: f"{test_root}{p}") if test_root else (lambda p: p)
RT, STORE, BK = P("/opt/nyxa-governed-memory-mcp-runtime"), P("/var/lib/nyxa-agent-mailbox"), P("/var/lib/nyxa-admin/backup-mailbox-limit500")
KNOWN = "nyxa-claude-mcp-bridge.service nyxa-claude-mcp-bridge-bound.service nyxa-governed-memory-mcp.service nyxa-tunnel-client.service nyxa-mailbox-worker.timer"
trio = "\n".join(f'  [ "$(sha256sum $D/{k} | cut -d" " -f1)" = "{v}" ] || {{ echo "MBL_INPUT_DRIFT {k}"; exit 4; }}' for k, v in LIVE.items() if k != "toolbox/agentMailboxV1.js")
restart = ('stop_all() { echo "STOP (test variant: skipped)"; }; restart_all() { echo "RESTART (test variant: skipped)"; }; lc_requiesce() { :; }; units() { :; }' if test_root else f"""SELF=$(sed -n 's#^0::.*/\\([^/]*\\.service\\)$#\\1#p' /proc/self/cgroup)
units() {{ {{ printf '%s\\n' {KNOWN}; runtime_consumers; }} | sort -u | grep -vx -- "${{SELF:-none}}"; }}""")   # NO existence filter here: a missing unit must abort at lc_begin (Codex m-7074afd8 CRITICAL: silent drop => "0 units VERIFIED"))
if not test_root: restart += "\nBUNDLE_ID=%s\n" % "mailbox-limit500" + (Path(__file__).resolve().parents[2] / "service-lifecycle" / "lifecycle.sh").read_text()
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
# Behavioural proof of the EFFECTIVE limit on a module file, in a throw-away store (never the live store): 500 open messages succeed, the 501st is refused,
# an existing message is still idempotent, unauthenticated/foreign recipients are still refused. Same test runs before install (payload) and after (installed file).
smoke = r'''
import fs from "node:fs"; import os from "node:os"; import path from "node:path"; import { pathToFileURL } from "node:url";
const M = await import(pathToFileURL(process.argv[2]).href); const d = fs.mkdtempSync(path.join(os.tmpdir(), "mbl-")); fs.chmodSync(d, 0o750);
const MAP = { a: "ari", c: "claude" }; const ctx = { channel: "c", principalMap: MAP, decision: { outcome: "ALLOW" }, now: "2026-12-21T12:00:00Z", proposal: { actor: "claude" } };
const mk = (i) => ({ to: "ari", task_id: "t-" + i, correlation_id: "c-" + i, kind: "notice", body: "x" });
let n = 0; for (; n < 500; n++) await M.sendMessage(d, mk(n), ctx);
let err = null; try { await M.sendMessage(d, mk(500), ctx); } catch (e) { err = String(e && (e.code ?? e.message)); }
const again = await M.sendMessage(d, mk(0), ctx);
let unauth = null; try { await M.sendMessage(d, mk(9000), { ...ctx, channel: "zz" }); } catch (e) { unauth = String(e && (e.code ?? e.message)); }
let foreign = null; try { await M.sendMessage(d, { ...mk(9001), to: "nobody" }, ctx); } catch (e) { foreign = String(e && (e.code ?? e.message)); }
fs.rmSync(d, { recursive: true, force: true });
const ok = n === 500 && /too_many_open_messages/.test(err ?? "") && again.created === false && /sender_unauthenticated/.test(unauth ?? "") && /recipient_invalid/.test(foreign ?? "");
console.log(JSON.stringify({ sent: n, limit_error: err, idempotent: again.created === false, unauth, foreign, ok })); process.exit(ok ? 0 : 1);
'''
head = f"""#!/bin/bash
# approval attempt {attempt}
# MAILBOX-LIMIT-500: MAX_OPEN_PER_SENDER 100 -> 500, live generation {LIVE_COMMIT}, ONE constant in dist/toolbox/agentMailboxV1.js. Reversible (--rollback restores the old file byte-exact).
set -u; RT={RT}; D=$RT/dist; T=$D/toolbox/agentMailboxV1.js; STORE={STORE}; W=$(mktemp -d); QUIET=0; BK={BK}
cleanup() {{ rm -rf "$W"; if [ "$QUIET" = 1 ]; then echo "MBL_RESUME (consumers were stopped by this bundle)"; restart_all; fi; }}; trap cleanup EXIT
NEW={sha(new)}; OLD={LIVE['toolbox/agentMailboxV1.js']}
die() {{ echo "MBL_ABORT $*"; exit 7; }}
{lib}
{restart}
quiesce() {{ stop_all || die "could not stop the consumers"; QUIET=1; }}
resume() {{ if restart_all; then QUIET=0; return 0; fi; return 1; }}
restore_file() {{ install -o "$(stat -c %U $BK/agentMailboxV1.js)" -g "$(stat -c %G $BK/agentMailboxV1.js)" -m "$(stat -c %a $BK/agentMailboxV1.js)" $BK/agentMailboxV1.js $T; }}
restore() {{ lc_requiesce && restore_file && restart_all && QUIET=0; }}   # Codex m-7074afd8 HIGH: consumers started by a failed resume are stopped again BEFORE the file is replaced
rollback_die() {{ if restore; then die "$1 (restored)"; else echo MBL_ROLLBACK_FAILED; exit 8; fi; }}   # never claims "restored" when the restore itself failed (Codex m-c853b3bb)
live_manifest() {{ (cd "$STORE" && find . -type f -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum); }}
snap_ok() {{ [ -f $BK/store.tar ] && [ "$(sha256sum $BK/store.tar | cut -d' ' -f1)" = "$(cat $BK/store.tar.sha256 2>/dev/null)" ]; }}
cat > $W/smoke.mjs <<'EOSMOKE'
{smoke}
EOSMOKE
smoke() {{ node $W/smoke.mjs "$1"; }}
"""
body = f"""case "${{1:-}}" in
--recover-services) lc_recover; exit $?;;
--abandon-tx) lc_abandon; exit $?;;
--apply)
  [ -e "$BK" ] && {{ echo MBL_ALREADY_APPLIED; exit 3; }}
  [ "$(sha256sum $T | cut -d' ' -f1)" = "$OLD" ] || {{ echo "MBL_INPUT_DRIFT toolbox/agentMailboxV1.js"; exit 4; }}
{trio}
  [ -e "$STORE/.v2-states-enabled" ] && {{ echo "MBL_ABORT v2 marker present: this bundle is for the live generation only"; exit 4; }}
  need=$(( $(du -sb "$STORE" | cut -f1) * 3 + 1048576 )); mkdir -p "$(dirname $BK)"; free=$(df -B1 --output=avail "$(dirname $BK)" | tail -1); [ "$free" -gt "$need" ] || die "not enough space for the snapshot ($free < $need)"
  printf %s '{b64(new)}' | base64 -d > $W/new.mjs; [ "$(sha256sum $W/new.mjs | cut -d' ' -f1)" = "$NEW" ] || exit 10
  node --check $W/new.mjs || exit 5
  cp $W/new.mjs $W/new-check.mjs; smoke $W/new-check.mjs || die "payload does not show the limit behaviour (500 ok / 501st refused)"
  quiesce
  mkdir -m 700 $BK || die backup-dir
  cp -a $T $BK/agentMailboxV1.js && printf '%s %s\\n' "$OLD" agentMailboxV1.js > $BK/expected-old-hash || die backup
  [ "$(sha256sum $BK/agentMailboxV1.js | cut -d' ' -f1)" = "$OLD" ] || {{ rm -rf $BK; die "backup hash"; }}
  tar --sort=name --numeric-owner -cf $BK/store.tar -C "$(dirname $STORE)" "$(basename $STORE)" || {{ rm -rf $BK; die tar; }}
  sha256sum $BK/store.tar | cut -d' ' -f1 > $BK/store.tar.sha256
  live_manifest > $BK/store.before.manifest || {{ rm -rf $BK; die "manifest"; }}
  echo "SNAPSHOT_OK files=$(wc -l < $BK/store.before.manifest) tar_sha256=$(cat $BK/store.tar.sha256)"
  install -o "$(stat -c %U $T)" -g "$(stat -c %G $T)" -m "$(stat -c %a $T)" $W/new.mjs $T || {{ rollback_die "install"; }}
  [ "$(sha256sum $T | cut -d' ' -f1)" = "$NEW" ] || {{ rollback_die "installed hash"; }}
  resume || {{ echo MBL_ROLLING_BACK; if restore; then mv $BK $BK.auto-rolled-back-$(date -u +%s); exit 6; else echo MBL_ROLLBACK_FAILED; exit 8; fi; }}
  echo MBL_APPLIED;;
--verify)
  [ "$(sha256sum $T | cut -d' ' -f1)" = "$NEW" ] || {{ echo MBL_MODULE_HASH_BAD; exit 1; }}
{trio.replace('exit 4', 'exit 1').replace('MBL_INPUT_DRIFT', 'MBL_TRIO_CHANGED')}
  [ "$(grep -c 'MAX_OPEN_PER_SENDER = 500;' $T)" = 1 ] && ! grep -q 'MAX_OPEN_PER_SENDER = 100;' $T || {{ echo MBL_CONSTANT_BAD; exit 1; }}
  snap_ok || {{ echo MBL_SNAPSHOT_BROKEN; exit 1; }}
  # messages preserved: every file of the pre-change manifest still exists with the same hash (the store is create-only; new files are allowed)
  live_manifest > $W/now.manifest || exit 1; comm -23 <(LC_ALL=C sort $BK/store.before.manifest) <(LC_ALL=C sort $W/now.manifest) > $W/lost; [ ! -s $W/lost ] || {{ echo "MBL_STORE_LOST_OR_CHANGED $(wc -l < $W/lost)"; exit 1; }}
  cp $T $W/installed-check.mjs; smoke $W/installed-check.mjs || {{ echo MBL_LIMIT_BEHAVIOUR_BAD; exit 1; }}
  {units_check}; echo "MBL_VERIFIED limit=500 store_files_before=$(wc -l < $BK/store.before.manifest) now=$(wc -l < $W/now.manifest)";;
--rollback)
  [ -d "$BK" ] || exit 1
  quiesce
  if restore_file && resume; then [ "$(sha256sum $T | cut -d' ' -f1)" = "$OLD" ] || {{ echo MBL_ROLLBACK_HASH_BAD; exit 8; }}; mv $BK $BK.rolled-back-$(date -u +%s); echo MBL_ROLLED_BACK; else echo MBL_ROLLBACK_FAILED; exit 8; fi;;
*) exit 2;;
esac
"""
Path(out).write_text(head + body); Path(out).chmod(0o755)
print(f"bundle={out} sha256={sha(Path(out).read_bytes())} new_module_sha256={sha(new)} bytes={Path(out).stat().st_size}")
