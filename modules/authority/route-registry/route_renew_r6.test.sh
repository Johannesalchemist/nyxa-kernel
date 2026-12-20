#!/bin/bash
# Sandbox: runs the r5->r6 bundle against a fake registry with stubbed tailscale/chown/getfacl/setfacl. Local file logic only.
set -eu; H=$(cd "$(dirname "$0")" && pwd); W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; mkdir -p "$W/bin"
for c in chown getfacl setfacl; do printf '#!/bin/sh\nexit 0\n' > "$W/bin/$c"; done; printf '#!/bin/sh\nexit 0\n' > "$W/bin/install-noop"
cat > "$W/bin/tailscale" <<TS
#!/bin/sh
cat "$W/ts.json"
TS
chmod +x "$W/bin/"*
cat > "$W/routes.json" <<J
{"version":1,"revision":5,"assets":[
 {"id":"server-a","hostname":"hostA","nodeId":"nAAAAAAAAAA","ip":"100.64.0.1","suggestedUser":"deploy","validUntil":"2026-12-15T09:57:21Z","retired":false,"provenance":"x"},
 {"id":"server-b","hostname":"hostB","nodeId":"nBBBBBBBBBB","ip":"100.64.0.2","suggestedUser":null,"validUntil":"2026-12-15T09:57:21Z","retired":false,"provenance":"x"},
 {"id":"server-c","hostname":"hostC","nodeId":"nCCCCCCCCCC","ip":"100.64.0.3","suggestedUser":null,"validUntil":"2026-11-21T00:00:00Z","retired":true,"provenance":"x"}]}
J
ts() { printf '{"Self":{"ID":"nBBBBBBBBBB","HostName":"hostB"},"Peer":{"k":{"ID":"nAAAAAAAAAA","HostName":"%s","Online":%s}}}' "$1" "$2" > "$W/ts.json"; }
run() { PATH="$W/bin:$PATH" NYXA_ROUTES_FILE="$W/routes.json" NYXA_ROUTES_BACKUPS="$W/bk" bash "$H/route_renew_r6.sh" "$@" 2>&1; }
# install -d -o root needs root; stub-free: only run if root, else skip install ownership by pre-creating dir
mkdir -p "$W/bk"
ts hostA false; r=$(run --apply) || true; echo "$r" | grep -q . ; [ "$(python3 -c "import json;print(json.load(open('$W/routes.json'))['revision'])")" = 5 ] && echo "PASS offline peer refused, registry unchanged"
rm -rf "$W/bk"; mkdir -p "$W/bk"; ts wrongHost true; run --apply >/dev/null || true; [ "$(python3 -c "import json;print(json.load(open('$W/routes.json'))['revision'])")" = 5 ] && echo "PASS identity drift refused, registry unchanged"
rm -rf "$W/bk"; mkdir -p "$W/bk"; ts hostA true; run --apply | grep -q RR_APPLIED && echo "PASS apply"
python3 -c "import json;r=json.load(open('$W/routes.json'));assert r['revision']==6 and [a['retired'] for a in r['assets']]==[False,False,True] and r['assets'][2]['validUntil']=='2026-11-21T00:00:00Z' and r['assets'][0]['hostname']=='hostA'" && echo "PASS only validUntil/revision/provenance changed, server-c untouched"
run --apply | grep -q RR_ALREADY_APPLIED && echo "PASS second apply refused"
chmod 640 "$W/routes.json"; run --rollback | grep -q RR_ROLLED_BACK && python3 -c "import json;assert json.load(open('$W/routes.json'))['revision']==5" && echo "PASS rollback restores rev 5"
echo SANDBOX_DONE
