#!/bin/bash
# Sandbox run of the Human-Gate bundle against a FAKE root (JR=...) with stubbed systemctl/apachectl/ss/curl. No root, nothing live is touched.
# Proves the mechanics (hash pins, idempotence guard, atomic edits, exact rollback). It does NOT prove the live system - that is --verify on Server B + Codex.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; W="$(mktemp -d)"; trap 'rm -rf "$W"' EXIT
J="$HERE/../client/juno_client.mjs"; JR="$W/root"; S="$W/stub"; mkdir -p "$S" "$JR"/{opt/nyxa-claude-mcp-bridge,etc/nyxa-bridge,etc/systemd/system,etc/apache2/sites-available,etc/tmpfiles.d,var/lib,opt/nyxa-governed-memory-mcp-runtime}
node "$J" keygen --out "$W/k" --key-id juno-read-sandbox > "$W/keygen.json" 2>/dev/null
python3 -I "$HERE/build_juno_access_bundle.py" "$W/keygen.json" "$W/out" --not-before 1797000000 --not-after 1812000000 > "$W/build.json"
B="$W/out/nyxa-juno-access.sh"
mkroot() { rm -rf "$JR" "$W/up"; mkdir -p "$JR"/{opt/nyxa-claude-mcp-bridge,etc/nyxa-bridge,etc/systemd/system,etc/apache2/sites-available,etc/tmpfiles.d,var/lib,opt/nyxa-governed-memory-mcp-runtime}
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
}
mkroot
cat > "$S/systemctl" <<EOM
#!/bin/bash
[ "\${INJECT:-}" = "\$1" ] && exit 1
[ "\${INJECT:-}" = stop_stuck ] && case "\$1" in stop|disable) exit 1;; esac
case "\$1" in is-active) [ "\$2" = nyxa-juno-mcp-bridge ] && { [ -f "$W/up" ] && echo active || { echo inactive; exit 3; }; } || echo active;;
 is-enabled) [ "\${INJECT:-}" = query_fail ] && exit 1; [ -f "$W/up" ] || { echo disabled; exit 1; }; echo enabled;;
 enable) touch "$W/up";; stop|disable) rm -f "$W/up";; reload) if [ "\${INJECT:-}" = reload_apache ] && [ ! -f "$W/rl1" ]; then touch "$W/rl1"; exit 1; fi;; esac; exit 0
EOM
cat > "$S/ss" <<EOM
#!/bin/bash
[ "\${INJECT:-}" = ss_fail ] && exit 1
[ -f "$W/up" ] && [ "\${INJECT:-}" != not_listening ] && echo "LISTEN 0 511 127.0.0.1:39283 0.0.0.0:*"; exit 0
EOM
cat > "$S/curl" <<EOM
#!/bin/bash
# emulates Apache (HTML 403 without attestation header), the bridge (JSON 403) and its rate limit (429 for the test address)
a="\$*"; n=\$(cat "$W/rate" 2>/dev/null || echo 0)
case "\$a" in *192.0.2.1*) n=\$((n+1)); echo \$n > "$W/rate"; if [ \$n -gt 40 ] && [ "\${INJECT:-}" != no_limit ]; then printf 'rate_limited\n429'; exit 0; fi;; esac
[ "\${INJECT:-}" = verify_fail ] && { printf '\n200'; exit 0; }
case "\$a" in *"-w %{http_code}"*) printf 403;; *https://*x-nyxa*|*x-nyxa*https://*) if [ "\${INJECT:-}" = apache_only ]; then printf '<html>Forbidden\n403'; else printf 'transport_identity_denied\n403'; fi;; *https://*) printf '<html>Forbidden\n403';; *) printf 'transport_identity_denied\n403';; esac
EOM
cat > "$S/apachectl" <<EOM
#!/bin/bash
if [ "\${INJECT:-}" = configtest ] && [ ! -f "$W/ct1" ]; then touch "$W/ct1"; exit 1; fi; exit 0
EOM
cat > "$S/node" <<EOM
#!/bin/bash
[ "\${INJECT:-}" = node_check ] && exit 1; exec $(command -v node) "\$@"
EOM
cat > "$S/sha256sum" <<EOM
#!/bin/bash
[ "\${INJECT:-}" = seal_sha ] && case "\${1:-}" in */nyxa-juno-bind/steps) exit 1;; esac; exec $(command -v sha256sum) "\$@"
EOM
chmod +x "$S"/*
export PATH="$S:$PATH" JR
fail() { echo "SANDBOX FAIL: $*"; exit 1; }
bash "$B" --apply > "$W/apply.log" 2>&1 || { cat "$W/apply.log"; fail apply; }
bash "$B" --apply > "$W/again.log" 2>&1 && fail "second apply must be refused"; grep -q "bereits angewendet" "$W/again.log" || fail "idempotence message"
bash "$B" --verify > "$W/verify.log" 2>&1 || { cat "$W/verify.log"; fail verify; }
grep -c '^PASS' "$W/verify.log" | sed 's/^/verify PASS checks: /'
grep -qF 'Include /etc/apache2/nyxa-juno/juno-mcp.conf' "$JR/etc/apache2/sites-available/mcp.future24.eu-le-ssl.conf" || fail include
diff <(grep -vF 'Include /etc/apache2/nyxa-juno' "$JR/etc/apache2/sites-available/mcp.future24.eu-le-ssl.conf") "$W/vhost.orig" || fail "vhost changed beyond the include line"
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
# ---- Q4: gezielte Fehlerinjektion an jedem relevanten Apply-Schritt: jeder Lauf MUSS mit Exit 1 enden und exakt zurueckrollen ----
snapshot_state() { ( cd "$JR" && find . -type f -o -type d | sort; sha256sum etc/nyxa-agent-channels.json etc/apache2/sites-available/mcp.future24.eu-le-ssl.conf ) > "$1"; }
for inj in node_check enable not_listening configtest reload_apache verify_fail ss_fail apache_only no_limit seal_sha; do
  mkroot; rm -f "$W/rate"; snapshot_state "$W/state.before"; rm -f "$W/ct1" "$W/rl1"
  INJECT=$inj bash "$B" --apply > "$W/inj-$inj.log" 2>&1 && fail "inject $inj: apply must fail"
  [ "$inj" = ss_fail ] || grep -q "automatischer Rollback" "$W/inj-$inj.log" || { cat "$W/inj-$inj.log"; fail "inject $inj: no automatic rollback"; }
  [ "$inj" = ss_fail ] || { grep -q "rollback fertig" "$W/inj-$inj.log" && ! grep -q UNVOLLSTAENDIG "$W/inj-$inj.log" && [ ! -e "$JR/var/backups/nyxa-juno-bind/steps" ]; } || { cat "$W/inj-$inj.log"; fail "inject $inj: rollback not complete"; }
  for p in opt/nyxa-claude-mcp-bridge/juno etc/nyxa-bridge/juno-passports.json var/lib/nyxa-juno-nonces etc/systemd/system/nyxa-juno-mcp-bridge.service etc/apache2/nyxa-juno var/lib/nyxa-juno-bind.applied etc/tmpfiles.d/nyxa-juno-nonces.conf; do [ ! -e "$JR/$p" ] || { cat "$W/inj-$inj.log"; fail "inject $inj: left behind $p"; }; done
  [ ! -e "$JR/opt/nyxa-governed-memory-mcp-runtime/data-juno" ] || fail "inject $inj: data-juno left behind"
  diff "$JR/etc/apache2/sites-available/mcp.future24.eu-le-ssl.conf" "$W/vhost.orig" >/dev/null || fail "inject $inj: vhost not byte-exact"
  python3 - "$JR/etc/nyxa-agent-channels.json" "$W/map.orig" <<'EOP' || fail "inject $inj: map not restored"
import json,sys; assert json.load(open(sys.argv[1]))==json.load(open(sys.argv[2]))
EOP
  [ ! -f "$W/up" ] || fail "inject $inj: service still up"
  echo "inject $inj: apply refused/rolled back exactly"
done
# ein bereits vorhandener Zielpfad wird NIE ueberschrieben oder geloescht (Q4: rekursives Loeschen von Vorbestand)
for pre in opt/nyxa-claude-mcp-bridge/juno var/lib/nyxa-juno-nonces opt/nyxa-governed-memory-mcp-runtime/data-juno etc/tmpfiles.d/nyxa-juno-nonces.conf etc/apache2/nyxa-juno/juno-mcp.conf; do
  mkroot; case "$pre" in *.conf) mkdir -p "$JR/$(dirname "$pre")"; echo KEEP > "$JR/$pre";; *) mkdir -p "$JR/$pre"; echo KEEP > "$JR/$pre/keep";; esac
  bash "$B" --apply > "$W/pre-$$.log" 2>&1 && fail "pre-existing $pre must refuse apply"; grep -q "Zielpfad existiert schon" "$W/pre-$$.log" || fail "pre-existing $pre: message"
  grep -rq KEEP "$JR/$pre" || fail "pre-existing $pre was destroyed"
  bash "$B" --rollback > "$W/prerb.log" 2>&1; grep -rq KEEP "$JR/$pre" || fail "rollback destroyed pre-existing $pre"
done
# Rollback beruehrt keine fremde Aenderung am vhost nach dem Apply
mkroot; bash "$B" --apply > "$W/a.log" 2>&1 || { cat "$W/a.log"; fail "apply (third-party test)"; }
echo "# third party edit" >> "$JR/etc/apache2/sites-available/mcp.future24.eu-le-ssl.conf"
bash "$B" --rollback > "$W/tp.log" 2>&1 && fail "rollback must not overwrite a third-party vhost edit"; grep -q "anderweitig geaendert" "$W/tp.log" || fail "third-party message"
[ -f "$JR/etc/apache2/nyxa-juno/juno-mcp.conf" ] || fail "include removed although the vhost still references it (Apache would not start)"
grep -q "third party edit" "$JR/etc/apache2/sites-available/mcp.future24.eu-le-ssl.conf" || fail "third-party edit lost"
# Codex m-a80c0283: Include in anderer Schreibweise, fehlendes/ungueltiges Protokoll, ersetztes Verzeichnis beim zweiten Rollback, unklare Antwort von is-enabled
fresh() { mkroot; rm -f "$W/rate"; bash "$B" --apply > "$W/f.log" 2>&1 || { cat "$W/f.log"; fail "apply ($1)"; }; }
VH="$JR/etc/apache2/sites-available/mcp.future24.eu-le-ssl.conf"; PRG="$JR/opt/nyxa-claude-mcp-bridge/juno"; ST="$JR/var/backups/nyxa-juno-bind/steps"; MK="$JR/var/lib/nyxa-juno-bind.applied"
for q in 's#Include \(/etc/apache2/nyxa-juno/juno-mcp.conf\)#Include "\1"#' 's#Include /etc/apache2/nyxa-juno/juno-mcp.conf#IncludeOptional /etc/apache2/nyxa-*/*.conf#'; do
  fresh quoted; sed -i "$q" "$VH"; bash "$B" --rollback > "$W/q.log" 2>&1 && fail "quoted include: rollback must fail"; [ -f "$JR/etc/apache2/nyxa-juno/juno-mcp.conf" ] || fail "quoted include: referenced file deleted"; done
for how in missing garbage truncated middle; do fresh "journal $how"; case $how in missing) rm -f "$ST";; garbage) echo garbage >> "$ST";; truncated) head -n 2 "$ST" > "$W/st"; cat "$W/st" > "$ST";; middle) sed -i "/^unit$/d" "$ST";; esac
  bash "$B" --rollback > "$W/j.log" 2>&1 && fail "journal $how: rollback must fail"; [ -e "$MK" ] && [ -d "$PRG" ] || fail "journal $how: marker or program lost"; done
fresh replaced; echo "# third party edit" >> "$VH"; bash "$B" --rollback > /dev/null 2>&1 && fail "replaced: first rollback must be incomplete"; [ ! -e "$PRG" ] || fail "replaced: program should be gone"
mkdir "$PRG"; echo KEEP > "$PRG/keep"; bash "$B" --rollback > "$W/r.log" 2>&1 && fail "replaced: retry must report the foreign directory"; grep -q KEEP "$PRG/keep" || fail "replaced: foreign directory deleted on retry"
fresh swapped; mv "$PRG" "$PRG.orig"; mkdir "$PRG"; echo KEEP > "$PRG/keep"; bash "$B" --rollback > "$W/r2.log" 2>&1 && fail "swapped: rollback must be incomplete"; grep -q KEEP "$PRG/keep" || fail "swapped: foreign directory deleted"
fresh ambiguous; echo drop-br >> "$ST"; bash "$B" --rollback > "$W/am.log" 2>&1 && fail "ambiguous: an unfinished deletion must not be repeated"; [ -d "$PRG" ] && grep -q "Ausgang ist nicht protokolliert" "$W/am.log" || { cat "$W/am.log"; fail "ambiguous: directory deleted"; }
fresh kept; echo KEEP > "$JR/var/lib/nyxa-juno-nonces/n"; bash "$B" --rollback > /dev/null 2>&1 && fail "kept: non-empty directory must block"; rm "$JR/var/lib/nyxa-juno-nonces/n"; bash "$B" --rollback > "$W/k.log" 2>&1 || { cat "$W/k.log"; fail "kept: a refused deletion can be repeated"; }
# Codex m-0c74b307: angehaengte Eintraege duerfen kein fremdes Loeschen erlauben
fresh suffix; mv "$PRG" "$PRG.orig"; mkdir "$PRG"; echo KEEP > "$PRG/keep"; echo "made-br $(stat -c '%d:%i:%W' "$PRG")" >> "$ST"; bash "$B" --rollback > "$W/s.log" 2>&1 && fail "suffix: an appended ownership record must be refused"; grep -q KEEP "$PRG/keep" && [ -e "$MK" ] && [ -f "$W/up" ] || fail "suffix: something was changed"
for l in gone-unit kept-unit "gone-br"; do fresh "suffix $l"; echo "$l" >> "$ST"; bash "$B" --rollback > "$W/s2.log" 2>&1 && fail "suffix $l: record without its drop must be refused"; [ -d "$PRG" ] && [ -f "$W/up" ] && [ -e "$MK" ] || fail "suffix $l: something was changed"; done
# Codex m-d42a4910: kept-* gibt ein begonnenes Loeschen nicht wieder frei; gleiche Inode mit anderer Anlagezeit ist nicht unser Objekt
fresh forgedkept; echo drop-br >> "$ST"; bash "$B" --rollback > /dev/null 2>&1 && fail "forgedkept: first rollback must refuse"; rm -rf "$PRG"; mkdir "$PRG"; echo KEEP > "$PRG/keep"; echo kept-br >> "$ST"; bash "$B" --rollback > "$W/fk.log" 2>&1 && fail "forgedkept: rollback must refuse"; grep -q KEEP "$PRG/keep" || fail "forgedkept: foreign directory deleted"
grep -qE '^made-br [0-9]+:[0-9]+:[0-9]+$' <(fresh birth; cat "$ST") || fail "birth: ownership record without creation time"
if [ "$(stat -c %W "$PRG")" != 0 ]; then sleep 1.1; rm -rf "$PRG"; mkdir "$PRG"; echo KEEP > "$PRG/keep"; ino="$(stat -c %d:%i "$PRG")"; sed -i "s/^made-br [0-9]*:[0-9]*:/made-br $ino:/" "$ST"; h="$(head -n 19 "$ST" | sha256sum | cut -d' ' -f1)"; sed -i "s/^steps_sha256=.*/steps_sha256=$h/" "$MK"   # gleiche Inode erzwungen, nur die Anlagezeit weicht ab
  bash "$B" --rollback > "$W/b.log" 2>&1 && fail "birth: recycled inode must not count as ours"; grep -q KEEP "$PRG/keep" || fail "birth: foreign directory deleted"; else echo "SKIP birth: file system without creation time"; fi
fresh pair; printf 'drop-unit\ngone-unit\n' >> "$ST"; bash "$B" --rollback > "$W/s3.log" 2>&1 && fail "pair: a unit recorded as gone but present must be reported"; [ ! -f "$W/up" ] && [ -f "$JR/etc/systemd/system/nyxa-juno-mcp-bridge.service" ] || fail "pair: service must be stopped, unit must stay"
fresh nounit; rm -f "$JR/etc/systemd/system/nyxa-juno-mcp-bridge.service"; bash "$B" --rollback > "$W/s4.log" 2>&1 && fail "nounit: running service without unit file must be reported"; [ -d "$PRG" ] || fail "nounit: program of a running service deleted"
fresh query; INJECT=query_fail bash "$B" --rollback > "$W/e.log" 2>&1 && fail "query_fail: rollback must fail"; [ -d "$PRG" ] && [ -f "$JR/etc/systemd/system/nyxa-juno-mcp-bridge.service" ] || fail "query_fail: resources must stay"
bash "$B" --rollback > "$W/e2.log" 2>&1 || { cat "$W/e2.log"; fail "query_fail: retry must complete"; }
# Dienst laesst sich nicht stoppen: Rollback darf keinen Erfolg melden und laesst Unit und Programm stehen
mkroot; rm -f "$W/rate"; bash "$B" --apply > "$W/a2.log" 2>&1 || { cat "$W/a2.log"; fail "apply (stuck stop)"; }
INJECT=stop_stuck bash "$B" --rollback > "$W/stuck.log" 2>&1 && fail "rollback must fail while the service still runs"
grep -q "nicht nachweislich beendet" "$W/stuck.log" && [ -f "$JR/etc/systemd/system/nyxa-juno-mcp-bridge.service" ] && [ -d "$JR/opt/nyxa-claude-mcp-bridge/juno" ] || { cat "$W/stuck.log"; fail "stuck stop: unit/program must stay"; }
bash "$B" --rollback > "$W/stuck2.log" 2>&1 || { cat "$W/stuck2.log"; fail "second rollback after the service stopped must complete"; }
[ ! -e "$JR/opt/nyxa-claude-mcp-bridge/juno" ] || fail "second rollback left the program behind"
# vorhersehbarer Name <Karte>.new: weder ueberschrieben noch als Symlink verfolgt
mkroot; rm -f "$W/rate"; echo VICTIM > "$W/victim"; ln -s "$W/victim" "$JR/etc/nyxa-agent-channels.json.new"
bash "$B" --apply > "$W/sym.log" 2>&1 || { cat "$W/sym.log"; fail "apply (symlink)"; }
[ "$(cat "$W/victim")" = VICTIM ] && [ -L "$JR/etc/nyxa-agent-channels.json.new" ] || fail "predictable .new path was followed or replaced"
bash "$B" --rollback > /dev/null 2>&1 || fail "rollback (symlink)"
# Ziel entsteht zwischen Vorpruefung und Anlegen durch jemand anderen: Rollback loescht es nicht
mkroot; rm -f "$W/rate"; printf '#!/bin/bash\nif [ "$*" = "%s" ]; then /bin/mkdir -p "$1"; echo KEEP > "$1/keep"; fi; exec /bin/mkdir "$@"\n' "$JR/opt/nyxa-claude-mcp-bridge/juno" > "$S/mkdir"; chmod +x "$S/mkdir"
bash "$B" --apply > "$W/race.log" 2>&1 && fail "apply must fail when the target appears concurrently"; rm -f "$S/mkdir"
grep -q KEEP "$JR/opt/nyxa-claude-mcp-bridge/juno/keep" && grep -q "nicht nachweislich von diesem Lauf" "$W/race.log" || { cat "$W/race.log"; fail "concurrently created target was deleted"; }
echo "SANDBOX PASS (fault injection x10, include spelling, journal, forged journal suffix, replaced directory, unclear service state, stuck stop, symlink, concurrent target, pre-existing targets, third-party edit, apply, idempotence guard, verify, tamper detection, exact rollback, precondition refusal)"
