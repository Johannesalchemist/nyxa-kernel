#!/bin/bash
# Sandbox test of the installation bundle. usage: bundle.test.sh <live runtime dir>   (read only; all changes happen in a temporary copy, no service is touched)
set -u; HERE=$(cd "$(dirname "$0")" && pwd); LIVE=${1:?live runtime dir}; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; F=0; N=0
R=$W/opt/nyxa-governed-memory-mcp-runtime; T=$R/dist/governance/gamma.js; BK=$W/var/lib/nyxa-admin/backup-gamma-hardening-01
t() { N=$((N+1)); if [ "$3" = "$2" ] && { [ -z "${4:-}" ] || echo "$O" | grep -q -- "$4"; }; then echo "PASS $1"; else F=1; echo "FAIL $1 (rc $3, expected $2)"; echo "$O" | sed 's/^/    /'; fi; }
fresh() { rm -rf "$W/opt" "$W/var"; mkdir -p "$R/dist" "$W/var/lib/nyxa-admin"; for d in governance policy srm connector; do mkdir "$R/dist/$d"; done; for f in governance/gamma.js policy/modes.js srm/types.js connector/pathGuard.js connector/errors.js; do cat "$LIVE/dist/$f" > "$R/dist/$f"; done; chmod 654 "$T"; echo '{"type":"module"}' > "$R/package.json"; ln -s "$LIVE/node_modules" "$R/node_modules"; }
sha() { sha256sum "$1" | cut -c1-8; }; b() { O=$("$W/b.sh" "$@" 2>&1); }
python3 -I "$HERE/build_gamma_hardening_bundle.py" "$W/b.sh" --test-root "$W" >/dev/null || exit 1
fresh; b --apply; t "apply" 0 $? GH_APPLIED; O=$(sha "$T"); t "installed file is the reviewed one" 4ff62ec3 "$O"; O=$(stat -c %a "$T"); t "mode kept" 654 "$O"
b --verify; t "verify" 0 $? GH_VERIFIED; b --apply; t "second apply refused" 3 $? GH_ALREADY_APPLIED
echo "// x" >> "$R/dist/policy/modes.js"; b --verify; t "changed dependency noticed" 1 $? GH_DEPENDENCY_CHANGED; cat "$LIVE/dist/policy/modes.js" > "$R/dist/policy/modes.js"
b --rollback; t "rollback" 0 $? GH_ROLLED_BACK; cmp -s "$T" "$LIVE/dist/governance/gamma.js"; t "old gate byte for byte" 0 $?; b --rollback; t "second rollback refused" 1 $? GH_NO_BACKUP
fresh; echo "// x" >> "$T"; h=$(sha "$T"); b --apply; t "other gate version refused" 4 $? GH_INPUT_DRIFT; O=$(sha "$T"); t "and left alone" "$h" "$O"
fresh; echo "// x" >> "$R/dist/connector/errors.js"; b --apply; t "other dependency refused" 4 $? "GH_INPUT_DRIFT connector/errors.js"
fresh; GH_TEST_RESTART_RC=1 b --apply; t "consumers do not come back: no success claimed" 8 $? GH_ROLLBACK_FAILED; O=$(sha "$T"); t "old gate is back in place" 23cef241 "$O"
fresh; b --apply; echo "// x" >> "$T"; b --rollback; t "rollback refuses a gate changed by something else" 4 $? GH_ROLLBACK_REFUSED
# Codex m-dbaf655e
fresh; mv "$T" "$W/elsewhere.js"; ln -s "$W/elsewhere.js" "$T"; b --apply; t "gate is a link: refused" 4 $? GH_INPUT_DRIFT; [ ! -e "$BK" ]; t "and no backup made" 0 $?
fresh; b --apply; cp -a "$BK/gamma.js" "$W/copy.js"; ln -sf "$W/copy.js" "$BK/gamma.js"; b --rollback; t "backup is a link: rollback refused" 1 $? GH_NO_BACKUP; b --verify; t "and verify reports it" 1 $? GH_BACKUP_BAD
mkdir "$W/fake"; printf '#!/bin/bash\n[ "${1:-}" = -d ] && exit 1\nexec /usr/bin/mktemp "$@"\n' > "$W/fake/mktemp"; printf '#!/bin/bash\nexit 0\n' > "$W/fake/node"; chmod +x "$W/fake/"*
fresh; mkdir "$W/f1" "$W/f2"; cp "$W/fake/mktemp" "$W/f1/"; cp "$W/fake/node" "$W/f2/"; O=$(PATH=$W/f1:$PATH "$W/b.sh" --apply 2>&1); t "no work directory: aborted" 7 $? "no work directory"
O=$(PATH=$W/f2:$PATH "$W/b.sh" --apply 2>&1); t "smoke test without its marker proves nothing" 7 $? "behaviour of the new gate"; O=$(sha "$T"); t "gate untouched" 23cef241 "$O"
printf '#!/bin/bash\n/usr/bin/node "$@"\nexit 1\n' > "$W/f2/node"; O=$(PATH=$W/f2:$PATH "$W/b.sh" --apply 2>&1); t "marker printed but node failed: refused" 7 $? "behaviour of the new gate"   # Codex m-e8a0c35e
fresh; printf '#!/bin/bash\n/usr/bin/node "$@"; r=$?; [ -e "%s" ] || { mkdir "%s"; echo first > "%s/keep"; }; exit $r\n' "$BK" "$BK" "$BK" > "$W/f2/node"
O=$(PATH=$W/f2:$PATH "$W/b.sh" --apply 2>&1); t "backup made meanwhile by another run: aborted" 7 $? "backup directory"; O=$(cat "$BK/keep"); t "and the other run's backup survives" first "$O"
fresh; b --apply; printf '#!/bin/bash\ncase "$*" in *rolled-back*) exit 1;; esac; exec /usr/bin/mv "$@"\n' > "$W/f1/mv"; rm "$W/f1/mktemp"; chmod +x "$W/f1/mv"; O=$(PATH=$W/f1:$PATH "$W/b.sh" --rollback 2>&1); t "backup cannot be archived: no plain success" 9 $? BACKUP_NOT_ARCHIVED; O=$(sha "$T"); t "old gate is back" 23cef241 "$O"
python3 -I "$HERE/build_gamma_hardening_bundle.py" "$W/p.sh" >/dev/null && bash -n "$W/p.sh" && ! grep -q "test variant" "$W/p.sh" && grep -q '^BUNDLE_ID=gamma-hardening-01' "$W/p.sh" && [ "$(grep -n "lc__lock || exit" "$W/p.sh" | head -1 | cut -d: -f1)" -lt "$(grep -n "GH_ALREADY_APPLIED" "$W/p.sh" | cut -d: -f1)" ]; O=; t "production variant: syntax, real service handling, lock before the backup check" 0 $?
python3 -I "$HERE/build_gamma_hardening_bundle.py" "$W/p2.sh" >/dev/null; cmp -s "$W/p.sh" "$W/p2.sh"; t "same input, same bundle" 0 $?
echo "$N checks"; [ $F = 0 ] && echo "BUNDLE PASS" || { echo "BUNDLE FAIL"; exit 1; }
