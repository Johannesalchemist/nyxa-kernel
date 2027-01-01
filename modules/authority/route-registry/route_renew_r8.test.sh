#!/bin/bash
# Sandbox: runs the r7->r8 bundle against a fake registry with stubbed tailscale/chown/getfacl/setfacl/install/stat.
# Local file logic only. Every check aborts the run on failure (the r6/r7 tests only omitted the PASS line).
set -eu; H=$(cd "$(dirname "$0")" && pwd); W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; mkdir -p "$W/bin"
for c in chown getfacl setfacl; do printf '#!/bin/sh\nexit 0\n' > "$W/bin/$c"; done
printf '#!/bin/sh\nfor d; do :; done\nmkdir -p "$d"\n' > "$W/bin/install"
printf '#!/bin/sh\necho "root:nyxamcp 640"\n' > "$W/bin/stat"
printf '#!/bin/sh\ncat "%s/ts.json"\n' "$W" > "$W/bin/tailscale"; chmod +x "$W/bin/"*
R="$W/routes.json"; ok() { echo "PASS $1"; }; die() { echo "FAIL $1"; exit 1; }
cat > "$R" <<J
{"version":1,"revision":7,"assets":[
 {"id":"server-a","hostname":"hostA","nodeId":"nAAAAAAAAAA","ip":"100.64.0.1","suggestedUser":"deploy","validUntil":"2027-01-03T11:01:25Z","retired":false,"provenance":"x"},
 {"id":"server-b","hostname":"hostB","nodeId":"nBBBBBBBBBB","ip":"100.64.0.2","suggestedUser":null,"validUntil":"2027-01-03T11:01:25Z","retired":false,"provenance":"x"},
 {"id":"server-c","hostname":"hostC","nodeId":"nCCCCCCCCCC","ip":"100.64.0.3","suggestedUser":null,"validUntil":"2026-11-21T00:00:00Z","retired":true,"provenance":"x"}]}
J
cp "$R" "$W/orig.json"
ts() { printf '{"Self":{"ID":"nBBBBBBBBBB","HostName":"hostB"},"Peer":{"k":{"ID":"nAAAAAAAAAA","HostName":"%s","Online":%s}}}' "$1" "$2" > "$W/ts.json"; }
run() { PATH="$W/bin:$PATH" NYXA_ROUTES_FILE="$R" NYXA_ROUTES_BACKUPS="$W/bk" bash "$H/route_renew_r8.sh" "$@" 2>&1; }
refused() { if run --apply >/dev/null; then die "$1"; fi; cmp -s "$R" "$W/orig.json" || die "$1"; ls "$W"/routes.json.new.* >/dev/null 2>&1 && die "$1 leftover"; rm -rf "$W/bk"; ok "$1 refused, registry unchanged"; }
ts hostA false; refused "offline peer"
ts wrongHost true; refused "identity drift"
ts hostA true; sed -i 's/"revision":7/"revision":6/' "$R"; cp "$R" "$W/orig.json"; refused "wrong revision"
sed -i 's/"revision":6/"revision":7/' "$R"; cp "$R" "$W/orig.json"
run --verify >/dev/null && die "verify before apply"; ok "verify before apply refused"
o=$(run --apply); case "$o" in *RR_APPLIED*) ok apply;; *) die "apply: $o";; esac
python3 - "$W/orig.json" "$R" <<'PY' || die "field diff"
import json, sys, datetime as d
a, b = (json.load(open(p)) for p in sys.argv[1:3]); now = d.datetime.now(d.timezone.utc)
assert b["revision"] == 8 and a["version"] == b["version"] and a["assets"][2] == b["assets"][2]
for x, y in zip(a["assets"][:2], b["assets"][:2]):
    assert {k for k in x if x[k] != y[k]} == {"validUntil", "provenance"} and set(x) == set(y)
    left = d.datetime.fromisoformat(y["validUntil"].replace("Z", "+00:00")) - now
    assert d.timedelta(days=6, hours=23) < left <= d.timedelta(days=7)
PY
ok "only validUntil/revision/provenance changed, 7 days, server-c untouched"
run --verify | grep -q RR_VERIFIED || die verify; ok verify
o=$(run --apply || true); case "$o" in *RR_ALREADY_APPLIED*) ok "second apply refused";; *) die "second apply";; esac
run --rollback | grep -q RR_ROLLED_BACK || die rollback; cmp -s "$R" "$W/orig.json" || die rollback; ok "rollback restores rev 7 byte for byte"
echo SANDBOX_DONE
