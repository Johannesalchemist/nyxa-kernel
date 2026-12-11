#!/usr/bin/env python3
"""MAILBOX-DRIFT-01 deployment bundle (PREPARED, NOT INSTALLED): replace the live mailbox core by the registered release.
Scope of THIS bundle: dist/toolbox/agentMailboxV1.js only. server.js / registry.js / toolPolicy.js stay untouched and are checked as
preconditions (their live hashes must still be the documented ones). Worker components are a separate, later bundle (strictly sequential).
Properties: input-hash pinned (module + trio), embedded payload hash-checked against the release manifest, syntax + behaviour smoke test
before install, backup, install with owner/mode preserved, restart of every runtime consumer (shared lib), post-install hash verification,
checked rollback (refused when v2-only states exist, because the old generation cannot read them).
usage: build_mailbox_v2_bundle.py <release-dir (buildRelease output)> <out.sh> [--test-root DIR]
  --test-root builds a variant whose paths live under DIR and whose restart step is a no-op (local test of apply/verify/rollback only)."""
import base64, hashlib, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]
sha = lambda b: hashlib.sha256(b).hexdigest(); b64 = lambda b: base64.b64encode(b).decode()
LIVE = {  # documented live hashes (toolbox_list registry, epoch d9685c309eb011c8, 2026-12-11T16:57Z)
  "toolbox/agentMailboxV1.js": "98be58105239d68f30924d5b82ba2f249b70c2ddecd96e8a332414ef3ca5ac1b",
  "server.js": "5ad526179690133ea1f0d460d8471ea7180a808f9f9dc630a556a63e883ea93d",
  "toolbox/registry.js": "6e27fe86e1002cc8cebef7edfb34fd6c478f7d07e11025c7322cb3b707e3ff8e",
  "policy/toolPolicy.js": "27b43794cb6d4b6ffded97e2f515501f76e6afe929dd8058269db9bbe75cabaf"}
KNOWN = "nyxa-claude-mcp-bridge-bound.service nyxa-governed-memory-mcp.service nyxa-claude-mcp-bridge.service nyxa-tunnel-client.service"
rel, out, *rest = sys.argv[1:]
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
restart = ('restart_all() { echo "RESTART (test variant: skipped)"; }' if test_root else f"""SELF=$(sed -n 's#^0::.*/\\([^/]*\\.service\\)$#\\1#p' /proc/self/cgroup)
units() {{ {{ printf '%s\\n' {KNOWN}; runtime_consumers; }} | sort -u | grep -vx -- "${{SELF:-none}}" | while read -r u; do systemctl cat "$u" >/dev/null 2>&1 && echo "$u"; done; }}
restart_all() {{ U=$(units | tr '\\n' ' '); echo "RESTART $U"; systemctl restart $U || return 1; sleep 5; for u in $U; do systemctl is-active --quiet $u || {{ echo "DOWN $u"; return 1; }}; done; }}""")
units_check = "true" if test_root else 'for u in $(units); do systemctl is-active --quiet $u || exit 1; done'
s = f"""#!/bin/bash
# MAILBOX-DRIFT-01: mailbox core -> release {man['source_commit'][:12]} (sha256 {f['sha256'][:16]}). Pinned, reversible. Scope: dist/toolbox/agentMailboxV1.js only.
set -u; RT={RT}; D=$RT/dist; T=$D/toolbox/agentMailboxV1.js; STORE={STORE}; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; BK={BK}
NEW={f['sha256']}; OLD={LIVE['toolbox/agentMailboxV1.js']}
die() {{ echo "MBV2_ABORT $*"; exit 7; }}
{lib}
{restart}
restore() {{ install -o "$(stat -c %U $BK/agentMailboxV1.js)" -g "$(stat -c %G $BK/agentMailboxV1.js)" -m "$(stat -c %a $BK/agentMailboxV1.js)" $BK/agentMailboxV1.js $T && restart_all; }}
v2_states() {{ grep -rlE '"state":"(ACKNOWLEDGED|SUPERSEDED)"' "$STORE" --include='e-*.json' 2>/dev/null | wc -l; }}
case "${{1:-}}" in
--apply)
  [ -e "$BK" ] && {{ echo MBV2_ALREADY_APPLIED; exit 3; }}
{precheck}
  printf %s '{b64(payload)}' | base64 -d > $W/new.mjs; [ "$(sha256sum $W/new.mjs | cut -d' ' -f1)" = "$NEW" ] || exit 10
  node --check $W/new.mjs || exit 5
  node --input-type=module -e 'const M = await import(process.argv[1]); const s = await M.inbox("/nonexistent", {{contract:true}}, {{channel:"c", principalMap:{{c:"claude"}}}}); if (!M.STATES.includes("SUPERSEDED") || !M.STATES.includes("ACKNOWLEDGED") || typeof M.radius !== "function" || typeof M.sendMessage !== "function" || typeof M.transition !== "function" || typeof M.planTransition !== "function" || typeof M.loadMessage !== "function" || typeof M.principalOf !== "function" || !/^[0-9a-f]{{64}}$/.test(s.contract_sha256 || "")) process.exit(1);' "file://$W/new.mjs" || exit 5
  mkdir -m 700 $BK && cp -a $T $BK/agentMailboxV1.js && printf '%s %s\\n' "$OLD" "agentMailboxV1.js" > $BK/expected-old-hash || die backup
  [ "$(sha256sum $BK/agentMailboxV1.js | cut -d' ' -f1)" = "$OLD" ] || {{ rm -rf $BK; die "backup hash"; }}
  install -o "$(stat -c %U $T)" -g "$(stat -c %G $T)" -m "$(stat -c %a $T)" $W/new.mjs $T || {{ restore; die "install (restored)"; }}
  [ "$(sha256sum $T | cut -d' ' -f1)" = "$NEW" ] || {{ restore; die "installed hash (restored)"; }}
  restart_all || {{ echo MBV2_ROLLING_BACK; if restore; then mv $BK $BK.auto-rolled-back-$(date -u +%s); exit 6; else echo MBV2_ROLLBACK_FAILED; exit 8; fi; }}
  echo MBV2_APPLIED;;
--verify)
  [ "$(sha256sum $T | cut -d' ' -f1)" = "$NEW" ] || exit 1
{chr(10).join(f'  [ "$(sha256sum $D/{k} | cut -d" " -f1)" = "{v}" ] || exit 1' for k, v in LIVE.items() if k != 'toolbox/agentMailboxV1.js')}
  {units_check}; echo MBV2_VERIFIED;;
--rollback)
  [ -d "$BK" ] || exit 1
  if [ "$(v2_states)" != "0" ] && [ "${{2:-}}" != "--accept-broken-v2-states" ]; then echo "MBV2_ROLLBACK_REFUSED v2_state_events=$(v2_states) (old generation cannot read ACKNOWLEDGED/SUPERSEDED; pass --accept-broken-v2-states to override)"; exit 9; fi
  if restore; then mv $BK $BK.rolled-back-$(date -u +%s); echo MBV2_ROLLED_BACK; else echo MBV2_ROLLBACK_FAILED; exit 8; fi;;
*) exit 2;;
esac
"""
Path(out).write_text(s); print("BUNDLE", sha(s.encode()), "payload", f["sha256"][:16], "commit", man["source_commit"][:12])
