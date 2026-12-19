#!/bin/bash
# Sandbox run of the Human-Gate bundle against a FAKE root (JR=...) with stubbed systemctl/apachectl/ss/curl. No root, nothing live is touched.
# Proves the mechanics (hash pins, idempotence guard, atomic edits, exact rollback). It does NOT prove the live system - that is --verify on Server B + Codex.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; W="$(mktemp -d)"; trap 'rm -rf "$W"' EXIT
J="$HERE/../client/juno_client.mjs"; JR="$W/root"; S="$W/stub"; mkdir -p "$S" "$JR"/{opt/nyxa-claude-mcp-bridge,etc/nyxa-bridge,etc/systemd/system,etc/apache2/sites-available,etc/tmpfiles.d,var/lib}
node "$J" keygen --out "$W/k" --key-id juno-read-sandbox > "$W/keygen.json" 2>/dev/null
python3 -I "$HERE/build_juno_access_bundle.py" "$W/keygen.json" "$W/out" --not-before 1797000000 --not-after 1812000000 > "$W/build.json"
B="$W/out/nyxa-juno-access.sh"
cat > "$JR/etc/nyxa-agent-channels.json" <<'EOM'
{
 "data-tunnel-v2": "ari",
 "data-claude-epoch-20261106": "claude",
 "data-claude-bridge-bound": "claude",
 "data-codex-worker": "codex",
 "data-claude-worker": "claude"
}
EOM
cat > "$JR/etc/apache2/sites-available/mcp.future24.eu-le-ssl.conf" <<'EOM'
<VirtualHost *:443>
    ServerName mcp.future24.eu
    ProxyPass /mcp http://100.116.58.45:39281/mcp
    <Location /mcp>
        Require ip 160.79.104.0/21
        Require ip 153.61.208.0/20
    </Location>
    SSLCertificateFile /etc/letsencrypt/live/mcp.future24.eu/fullchain.pem
</VirtualHost>
EOM
cp "$JR/etc/nyxa-agent-channels.json" "$W/map.orig"; cp "$JR/etc/apache2/sites-available/mcp.future24.eu-le-ssl.conf" "$W/vhost.orig"
cat > "$S/systemctl" <<EOM
#!/bin/bash
case "\$1" in is-active) [ "\$2" = nyxa-juno-mcp-bridge ] && { [ -f "$W/up" ] && echo active || { echo inactive; exit 3; }; } || echo active;;
 enable) touch "$W/up";; stop|disable) rm -f "$W/up";; esac; exit 0
EOM
printf '#!/bin/bash\n[ -f "%s/up" ] && echo "LISTEN 0 511 127.0.0.1:39283 0.0.0.0:*"; exit 0\n' "$W" > "$S/ss"
printf '#!/bin/bash\nfor a in "$@"; do :; done; echo 403\n' > "$S/curl"; printf '#!/bin/bash\nexit 0\n' > "$S/apachectl"; chmod +x "$S"/*
export PATH="$S:$PATH" JR
fail() { echo "SANDBOX FAIL: $*"; exit 1; }
bash "$B" --apply > "$W/apply.log" 2>&1 || { cat "$W/apply.log"; fail apply; }
bash "$B" --apply > "$W/again.log" 2>&1 && fail "second apply must be refused"; grep -q "bereits angewendet" "$W/again.log" || fail "idempotence message"
bash "$B" --verify > "$W/verify.log" 2>&1 || { cat "$W/verify.log"; fail verify; }
grep -c '^PASS' "$W/verify.log" | sed 's/^/verify PASS checks: /'
grep -qF 'IncludeOptional /etc/apache2/nyxa-juno/*.conf' "$JR/etc/apache2/sites-available/mcp.future24.eu-le-ssl.conf" || fail include
diff <(grep -vF IncludeOptional "$JR/etc/apache2/sites-available/mcp.future24.eu-le-ssl.conf") "$W/vhost.orig" || fail "vhost changed beyond the include line"
python3 - "$JR" <<'EOP' || fail registry
import json,sys; r=json.load(open(sys.argv[1]+"/etc/nyxa-bridge/juno-passports.json")); assert r["passports"][0]["actions"]==["nyxa_transport_read"] and "PRIVATE" not in json.dumps(r)
EOP
grep -rq "PRIVATE KEY" "$JR" && fail "private key material found under fake root"
# tamper: a changed installed file must make --verify fail
echo "// x" >> "$JR/opt/nyxa-claude-mcp-bridge/juno/tailscaleIdentity.cjs"; bash "$B" --verify > "$W/tamper.log" 2>&1 && fail "tampered file not detected"; grep -q 'FAIL  Hash tailscaleIdentity.cjs' "$W/tamper.log" || fail "tamper message"
bash "$B" --rollback > "$W/rb.log" 2>&1 || fail rollback
diff "$JR/etc/nyxa-agent-channels.json" "$W/map.orig" >/dev/null || python3 - "$JR/etc/nyxa-agent-channels.json" "$W/map.orig" <<'EOP' || fail "map not restored"
import json,sys; assert json.load(open(sys.argv[1]))==json.load(open(sys.argv[2]))
EOP
diff "$JR/etc/apache2/sites-available/mcp.future24.eu-le-ssl.conf" "$W/vhost.orig" >/dev/null || fail "vhost not restored byte-exact"
for p in opt/nyxa-claude-mcp-bridge/juno etc/nyxa-bridge/juno-passports.json var/lib/nyxa-juno-nonces etc/systemd/system/nyxa-juno-mcp-bridge.service etc/apache2/nyxa-juno var/lib/nyxa-juno-bind.applied etc/tmpfiles.d/nyxa-juno-nonces.conf; do [ ! -e "$JR/$p" ] || fail "left behind: $p"; done
# precondition refusals
python3 - "$JR/etc/nyxa-agent-channels.json" <<'EOP'
import json,sys; p=sys.argv[1]; m=json.load(open(p)); m["data-juno"]="juno"; json.dump(m,open(p,"w"))
EOP
bash "$B" --apply > "$W/pre.log" 2>&1 && fail "apply must refuse when juno is already mapped"; grep -q "Kanalkarte unpassend" "$W/pre.log" || fail "precondition message"
echo "SANDBOX PASS (apply, idempotence guard, verify, tamper detection, exact rollback, precondition refusal)"
