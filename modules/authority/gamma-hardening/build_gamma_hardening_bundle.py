#!/usr/bin/env python3
"""GAMMA-HARDENING-01: admin bundle that hardens the live governance/gamma.js. PREPARED, NOT INSTALLED. One passkey decision.
Scope: dist/governance/gamma.js only. The bundle carries harden_gamma.py, not the gate itself: it patches the live file and accepts only the one reviewed result (NEW).
Reversible: --rollback restores the old file byte-exact. The gate's direct dependencies are pinned.
usage: build_gamma_hardening_bundle.py <out.sh> [--test-root DIR] [--attempt N]      (--test-root: paths under DIR, no service is touched)"""
import base64, hashlib, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parents[1] / "integration/service-lifecycle")); from bundle_lib import shell_block
out, *rest = sys.argv[1:]; opt = lambda n, d: rest[rest.index(n) + 1] if n in rest else d
root, attempt = opt("--test-root", ""), int(opt("--attempt", "1"))
patch = (HERE / "harden_gamma.py").read_bytes(); OLD = re.search(rb'^OLD = "([0-9a-f]{64})"', patch, re.M).group(1).decode()
NEW = "4ff62ec34c88957b225aea965230bf8edcd08d2e884b65f222af6c550d4a8c35"
PINS = {"policy/modes.js": "bf6c95bded70cbe0e72e9339fd4e919b8acd0395be302e3777e64c75609647e5", "srm/types.js": "64fef70b81101286d00ee09a99fd649a776d278735849ebc0178303499e35a36",
        "connector/pathGuard.js": "b444f56faa62251967a926a0c1b7683e400b7bf7f5581108cebcea77e720f852", "connector/errors.js": "48f6cde632a45ca7251ae98f311e68890a7605c1235864988fc2c4c92b50fa3e"}
services = 'stop_all() { echo "STOP (test variant: skipped)"; }; gated_stop() { stop_all; }; restart_all() { echo "RESTART (test variant: skipped)"; return ${GH_TEST_RESTART_RC:-0}; }; lc_requiesce() { :; }; lc_verify_active() { :; }' if root else shell_block("gamma-hardening-01")
smoke = r'''
import { pathToFileURL } from "node:url"; const { evaluateProposal: g } = await import(pathToFileURL(process.argv[2]).href);
const now = Date.parse("2026-12-27T11:00:00Z"), p = (o) => ({ target: "root:/README.md", estimatedIrreversibility: "I3", claims: [{ tag: "CLAIM", source: "s" }], ...o });
const c = (pol = {}, o = {}) => ({ mode: "draft", now, toolPolicy: { allowedInV01: true, requiresHumanApproval: false, minimumMode: "draft", capabilityClass: "I0", executionRisk: "none", ...pol }, ...o });
const ev = (asOf) => p({ claims: [{ tag: "EXTERNAL_EVIDENCE", source: "s", asOf }] }), T = "2026-12-27T11:00:00Z";
const want = [[p(), c(), "ALLOW"], [ev(T), c(), "ALLOW"], [p(), c({ capabilityClass: "I2" }, { mandateAuthorized: true }), "ALLOW"], [p(), c({ requiresHumanApproval: true }), "ESCALATE"], [p(), c({ capabilityClass: "I2" }), "ESCALATE"],
  [p({ target: "root:/src/governance/gamma.ts" }), c(), "DENY"], [p(), c({}, { toolPolicy: undefined }), "UNKNOWN"], [p(), c({}, { backendDegraded: true }), "DEGRADE"],
  [p(), c({ capabilityClass: "I4" }), "DENY"], [p(), c({ executionRisk: "critical" }), "DENY"], [p({ claims: [] }), c(), "DENY"], [ev("2026-02-30T12:00Z"), c({}, { now: Date.parse("2026-03-02T12:00Z") }), "DENY"], [ev(T), c({}, { now: String(now) }), "DENY"]];
const bad = want.filter(([a, b, w]) => g(a, b).outcome !== w); console.log(`GH_BEHAVIOUR ${want.length - bad.length}/${want.length}`); process.exit(bad.length ? 1 : 0);
'''
n = len(re.findall(r'"(?:ALLOW|DENY|ESCALATE|DEGRADE|UNKNOWN)"\]', smoke)); smoke_sha = hashlib.sha256(smoke[1:].encode()).hexdigest()
pins = lambda word, rc: "\n".join(f'  [ "$(sha "$D/{k}")" = {v} ] || {{ echo "{word} {k}"; exit {rc}; }}' for k, v in PINS.items())
s = f"""#!/bin/bash
# GAMMA-HARDENING-01, approval attempt {attempt}: values the gate does not know are denied. ONE file: dist/governance/gamma.js. Reversible.
set -u; RT={root}/opt/nyxa-governed-memory-mcp-runtime; D=$RT/dist; T=$D/governance/gamma.js; BK={root}/var/lib/nyxa-admin/backup-gamma-hardening-01; QUIET=0; TRIED=0
W=$(mktemp -d) && [ -n "$W" ] && [ -d "$W" ] || {{ echo "GH_ABORT no work directory"; exit 7; }}
OLD={OLD}; NEW={NEW}
sha() {{ [ -f "$1" ] && [ ! -L "$1" ] && sha256sum "$1" 2>/dev/null | cut -d' ' -f1; }}   # regular files only: a link has no hash here (Codex m-dbaf655e)
cleanup() {{ rm -rf "$W"; if [ "$QUIET" = 1 ]; then if [ "$TRIED" -lt 2 ]; then echo "GH_RESUME (consumers were stopped by this bundle)"; restart_all; else echo "GH_CONSUMERS_NOT_PROVEN (two attempts made; run --recover-services)"; fi; fi; }}; trap cleanup EXIT
die() {{ echo "GH_ABORT $*"; exit 7; }}
{services}
quiesce() {{ gated_stop || die "could not stop the consumers"; QUIET=1; }}
# at most two restores per run: a third would exceed the 300 s of the executor (Codex m-01db2a59 HIGH)
resume() {{ TRIED=$((TRIED+1)); if restart_all; then QUIET=0; return 0; fi; return 1; }}
put() {{ install -o "$(stat -c %u "$BK/gamma.js")" -g "$(stat -c %g "$BK/gamma.js")" -m "$(stat -c %a "$BK/gamma.js")" "$1" "$T.gh-new" && sync "$T.gh-new" && mv -f "$T.gh-new" "$T" && sync "$D/governance"; }}
restore() {{ [ "$(sha "$BK/gamma.js")" = $OLD ] && lc_requiesce && put "$BK/gamma.js" && [ "$(sha "$T")" = $OLD ] && resume; }}
rollback_die() {{ if restore; then mv "$BK" "$BK.auto-rolled-back-$(date -u +%s)" || echo "GH_BACKUP_NOT_ARCHIVED $BK (blocks the next apply)"; echo "GH_ABORT $1 (old gate restored)"; exit 6; fi; echo "GH_ROLLBACK_FAILED $1"; exit 8; }}
cat > "$W/smoke.mjs" <<'EOSMOKE' || die "smoke test not written"{smoke}EOSMOKE
[ "$(sha "$W/smoke.mjs")" = {smoke_sha} ] || die "smoke test incomplete"
smoke() {{ local o; o=$(timeout -s KILL 8 node "$W/smoke.mjs" "$1") || return 1; [ "$o" = "GH_BEHAVIOUR {n}/{n}" ] && echo "$o"; }}   # needs exit 0 AND the marker (Codex m-e8a0c35e)
case "${{1:-}}" in
--recover-services) lc_recover; exit $?;;
--abandon-tx) lc_abandon; exit $?;;
--apply)
  [ -e "$BK" ] && {{ echo GH_ALREADY_APPLIED; exit 3; }}
  [ "$(sha "$T")" = $OLD ] || {{ echo "GH_INPUT_DRIFT governance/gamma.js"; exit 4; }}
{pins("GH_INPUT_DRIFT", 4)}
  mkdir -p "$W/dist/governance" && echo '{{"type":"module"}}' > "$W/package.json" || die workdir
  for d in policy srm connector; do ln -s "$D/$d" "$W/dist/$d" || die workdir; done
  printf %s {base64.b64encode(patch).decode()} | base64 -d > "$W/harden_gamma.py" && timeout -s KILL 8 python3 -I "$W/harden_gamma.py" "$T" "$W/dist/governance/gamma.js" || die patch
  [ "$(sha "$W/dist/governance/gamma.js")" = $NEW ] || die "result is not the reviewed file"
  smoke "$W/dist/governance/gamma.js" || die "behaviour of the new gate"
  quiesce
  mkdir -m 700 "$BK" || die "backup directory (exists or not writable; nothing was changed)"   # only a directory made by THIS run may be removed again
  cp --dereference --preserve=mode,ownership,timestamps "$T" "$BK/gamma.js" && sync "$BK/gamma.js" "$BK" && [ "$(sha "$BK/gamma.js")" = $OLD ] || {{ rm -rf "$BK"; die "backup (nothing was changed)"; }}
  put "$W/dist/governance/gamma.js" || rollback_die install
  [ "$(sha "$T")" = $NEW ] && smoke "$T" || rollback_die "installed file"
  resume || rollback_die "consumers did not come back with the new gate"
  echo GH_APPLIED;;
--verify)
  [ "$(sha "$T")" = $NEW ] || {{ echo GH_HASH_BAD; exit 1; }}
{pins("GH_DEPENDENCY_CHANGED", 1)}
  [ "$(sha "$BK/gamma.js")" = $OLD ] || {{ echo GH_BACKUP_BAD; exit 1; }}
  smoke "$T" && lc_verify_active || exit 1
  echo GH_VERIFIED;;
--rollback)
  [ "$(sha "$BK/gamma.js")" = $OLD ] || {{ echo GH_NO_BACKUP; exit 1; }}
  [ "$(sha "$T")" = $NEW ] || {{ echo "GH_ROLLBACK_REFUSED (gate was changed by something else)"; exit 4; }}
  quiesce
  if put "$BK/gamma.js" && [ "$(sha "$T")" = $OLD ] && resume; then mv "$BK" "$BK.rolled-back-$(date -u +%s)" || {{ echo "GH_ROLLED_BACK_BUT_BACKUP_NOT_ARCHIVED $BK (blocks the next apply)"; exit 9; }}; echo GH_ROLLED_BACK; else echo GH_ROLLBACK_FAILED; exit 8; fi;;
*) exit 2;;
esac
"""
Path(out).write_text(s); Path(out).chmod(0o755); print("BUNDLE", hashlib.sha256(s.encode()).hexdigest(), len(s))
