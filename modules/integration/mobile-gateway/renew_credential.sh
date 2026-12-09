#!/bin/bash
# Renews the mobile gateway's upstream service identity (Room JWT, name nyxa-mobile, 30 days). Runs as root via
# nyxa-mgw-renew.timer (daily). Renews only when fewer than 20 days remain (or with --force). Atomic replace, the token
# is never printed. The gateway re-reads the file on every upstream call, so no restart is needed.
set -eu
ET=/etc/nyxa-mobile-gateway; CRED=$ET/upstream.credential
left=$(python3 - "$CRED" <<'PY'
import base64, json, sys, time
try:
    t = open(sys.argv[1]).read().strip().split(".")[1]; t += "=" * (-len(t) % 4)
    print(int((json.loads(base64.urlsafe_b64decode(t))["exp"] - time.time()) // 86400))
except Exception: print(-1)
PY
)
if [ "${1:-}" != "--force" ] && [ "$left" -ge 20 ]; then echo "RENEW_NOT_NEEDED days_left=$left"; exit 0; fi
umask 077; tmp=$(mktemp "$ET/.cred.XXXXXX"); trap 'rm -f "$tmp"' EXIT
cd /opt/thechat/apps/console/api
node -e '
  const env={}; const dv=require("dotenv"); const fs=require("fs");
  for (const f of ["/etc/nyxa/openrouter.env","/opt/thechat/.env"]) { try { const p=dv.parse(fs.readFileSync(f)); for (const k in p) if (!(k in env)) env[k]=p[k]; } catch(e) {} }
  const h=require("./auth-hardening.cjs"); const jwt=require("jsonwebtoken");
  fs.writeFileSync(process.argv[1], jwt.sign({name:"nyxa-mobile", role:"device-gateway"}, h.resolveJwtSecret(env), {expiresIn:"30d"}), {mode:0o640});' "$tmp" || { echo RENEW_MINT_FAILED; exit 8; }
chown root:nyxa-mgw "$tmp"; chmod 640 "$tmp"; mv -f "$tmp" "$CRED"; trap - EXIT
echo "RENEW_DONE"
