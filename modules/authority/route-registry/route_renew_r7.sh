#!/bin/bash
# NYXA operational route registry renewal: revision 6 -> 7 (prepared by claude 2026-12-27; passkey; identical logic to the applied r5->r6 bundle).
# Attempt 2 (2026-12-27): first request 06b4a3ef expired unconfirmed; logic unchanged, new SHA because an expired approval is never reused.
# Scope: ONLY /opt/nyxa-governed-memory-mcp-runtime/dist/operational/routes.json (validUntil + revision + provenance).
# Re-observes live Tailscale identity/online state at apply time; refuses on any drift. No new asset, no field changes,
# server-c stays retired. Same owner/mode (root:nyxamcp 0640, ACL copied). Reversible (--rollback).
set -u
F=${NYXA_ROUTES_FILE:-/opt/nyxa-governed-memory-mcp-runtime/dist/operational/routes.json}
B=${NYXA_ROUTES_BACKUPS:-/var/lib/nyxa-route-registry/backups}; ME=$(sha256sum "$0" | cut -d' ' -f1); BK="$B/routes.rev6.$ME.json"
DAYS=7
case "${1:-}" in
--apply)
  install -d -o root -g root -m 0700 "$B"
  [ -f "$BK" ] && { echo RR_ALREADY_APPLIED; exit 3; }
  cp -a "$F" "$BK" || exit 4
  tailscale status --json > "$B/ts.$ME.json" || exit 5
  python3 -I - "$F" "$B/ts.$ME.json" "$DAYS" "$F.new.$ME" <<'PY' || { rm -f "$F.new.$ME"; exit 6; }
import json, sys, datetime as dt
f, ts, days, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
reg = json.load(open(f)); t = json.load(open(ts))
assert reg["version"] == 1 and reg["revision"] == 6, "unexpected_revision"
nodes = {t["Self"]["ID"]: (t["Self"]["HostName"], True)}
nodes.update({p["ID"]: (p["HostName"], bool(p.get("Online"))) for p in t.get("Peer", {}).values()})
now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0); nowz = now.strftime("%Y-%m-%dT%H:%M:%SZ")
until = (now + dt.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
for a in reg["assets"]:
    if a["retired"]: continue
    h, online = nodes.get(a["nodeId"], (None, False))
    assert h == a["hostname"], f"identity_drift:{a['id']}"
    assert online, f"not_online:{a['id']}"
    a["validUntil"] = until
    a["provenance"] = f"Operator-administered live Tailscale ID/online re-observation {nowz}; passkey admin bundle route-renew-r7; identity unchanged"[:240]
reg["revision"] = 7
json.dump(reg, open(out, "w"), indent=2); open(out, "a").write("\n")
print("RR_NEW_VALID_UNTIL", until)
PY
  chown root:nyxamcp "$F.new.$ME" && chmod 0640 "$F.new.$ME" && getfacl -p "$F" | setfacl --set-file=- "$F.new.$ME" && mv -f "$F.new.$ME" "$F" || exit 7
  echo RR_APPLIED;;
--verify)
  python3 -I -c 'import json,sys,datetime as d; r=json.load(open(sys.argv[1])); n=d.datetime.now(d.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"); assert r["revision"]==7; assert all(a["retired"] or a["validUntil"]>n for a in r["assets"]); print("RR_VERIFIED")' "$F" || exit 1
  [ "$(stat -c '%U:%G %a' "$F")" = "root:nyxamcp 640" ] || exit 1;;
--rollback)
  [ -f "$BK" ] && cp -a "$BK" "$F" && echo RR_ROLLED_BACK || echo RR_NOTHING_TO_ROLL_BACK;;
*) exit 2;;
esac
