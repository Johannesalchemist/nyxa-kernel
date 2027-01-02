#!/usr/bin/env python3
"""H6 v3 upgrade bundle for the Claude mailbox worker (Codex m-c7119c0d HIGH: the earlier installer could not bring up the
runner because the CLI socket, CLI service template, sandbox script, credential proxy and their identities were missing).

INSTALL ONLY, never enables: worker timer stays paused (H4), runner.path / CLI socket / proxy stay disabled.
--apply refuses unless the ADR-0006 release gate PASSES for subject H6 at the embedded commit (gate reads ledger, mailbox and
receipts at fixed system paths; no evidence can be passed in). Installs:
  identities  nyxa-claude-cli (own group + supplementary nyxa-claude-proxy), nyxa-claude-cred (own group), group nyxa-claude-proxy
  dirs        /var/lib/nyxa-claude-cred 0700 nyxa-claude-cred (token placed later by the owner via `claude setup-token`, never here)
  files       cliSandbox.mjs, credProxy.mjs, leakScan.mjs, runner-claude.mjs -> /opt/nyxa-mailbox-worker (the Codex runner.mjs is never touched)
  units       nyxa-claude-proxy.service, nyxa-claude-cli.socket, nyxa-claude-cli@.service, nyxa-claude-runner.service, nyxa-claude-worker.service
              (worker: no longer waits for the legacy credentials file)
--verify: hashes, identities, permissions, `systemd-analyze verify`, nothing enabled, timer still paused.
--rollback: restores the previous runner files/unit from backup, moves the new units/files into the backup directory (nothing is deleted); identities and cred dir kept.
  A file replaced since the installation is not ours: the rollback refuses before its first change (Codex m-ce4d5d8d).
Snapshot binding (Codex m-b8614b8e HIGH): every packaged byte is read with `git show <commit>:<path>` from the given repository,
never from the working tree; the bundle carries SUBJECT=H6, COMMIT=<sha> and TREE=<tree sha>, and the release gate verifies the
review for exactly that subject+commit. Idempotence: --apply on an install of the SAME commit exits 0 (no rollback triggered);
--rollback only touches an install made by THIS commit.
Evidence (2027-01-01): with a review message id, --apply first lets recordEvidence.mjs write the packaged test vector and the ledger events of this commit;
it checks everything at the systems of record itself and writes nothing unless the gate would pass. Without the id the gate says BLOCK as before.
usage: build_claude_worker_h6v3_bundle.py <git-dir> <commit> <out.sh> [review message id]   (prints the vector sha256 the review order has to name)"""
import base64, hashlib, json, re, subprocess, sys, tempfile
from pathlib import Path
MW = "modules/integration/mailbox-worker"
sha = lambda b: hashlib.sha256(b).hexdigest(); b64 = lambda b: base64.b64encode(b).decode()
repo, commit, out = sys.argv[1], sys.argv[2], sys.argv[3]
review = sys.argv[4] if len(sys.argv) > 4 else None
assert review is None or re.fullmatch(r"m-[0-9a-f]{32}", review), "review message id"
assert re.fullmatch(r"[0-9a-f]{40}", commit), "commit must be a full sha"
# m-096f1294 HIGH: replacement refs must never substitute objects (flag AND env, for every invocation)
import os
GENV = {**os.environ, "GIT_NO_REPLACE_OBJECTS": "1"}
git = lambda *a: subprocess.run(["git", "--no-replace-objects", "-C", repo, *a], check=True, capture_output=True, env=GENV).stdout
assert git("rev-parse", "--verify", f"{commit}^{{commit}}").decode().strip() == commit, "commit not in repo"
tree = git("rev-parse", f"{commit}^{{tree}}").decode().strip()
at = lambda p: git("show", f"{commit}:{p}")   # bytes exactly as committed, independent of any working tree
NEWF = ["cliSandbox.mjs", "credProxy.mjs", "leakScan.mjs"]
APPF = NEWF + ["runner-claude.mjs"]
NEWU = ["nyxa-claude-proxy.service", "nyxa-claude-cli.socket", "nyxa-claude-cli@.service"]
OLDU = ["nyxa-claude-runner.service", "nyxa-claude-worker.service"]   # present before, backed up and restored
UNITS = NEWU + OLDU
GATE = ["modules/governance/status-ledger/releaseGate.mjs", "modules/governance/status-ledger/evidenceVerifiers.mjs",
        "modules/governance/status-ledger/statusLedger.mjs", "modules/integration/agent-mailbox/agentMailboxV1.mjs",
        f"{MW}/reviewBinding.mjs", f"{MW}/workerCore.mjs", "modules/governance/status-ledger/recordEvidence.mjs"]
# 2026-12-31: reviewBinding.mjs was missing, so the packaged gate died with ERR_MODULE_NOT_FOUND and no install could ever pass.
# Every relative import of a packaged gate file must be packaged too; otherwise the build stops here, not on the server.
for g in GATE:
    for m in re.findall(r"""(?:\bfrom\s*|\bimport\s*\(?\s*)["'](\.[^"']+)["']""", at(g).decode()):
        dep = os.path.normpath(os.path.join(os.path.dirname(g), m))
        assert dep in GATE, f"release gate incomplete: {g} imports {dep}"
files = {f"app/{n}": at(f"{MW}/{n}") for n in APPF}
files.update({f"unit/{n}": at(f"{MW}/systemd/{n}") for n in UNITS})
files.update({f"gate/{p}": at(p) for p in GATE})
# the canonical vector of this commit, made by the generator of this commit
with tempfile.TemporaryDirectory() as td:
    Path(td, "g.py").write_bytes(at("research/shared-exec/build_test_vector.py"))
    subprocess.run([sys.executable, "-I", f"{td}/g.py", repo, "H6", commit, f"{td}/v.json"], check=True, capture_output=True, env=GENV)
    VECTOR = Path(td, "v.json").read_bytes()
files["gate/vector.json"] = VECTOR
unpack = "\n".join(f"  mkdir -p $W/{Path(n).parent}; printf %s '{b64(b)}' | base64 -d > $W/{n}; [ \"$(sha256sum $W/{n} | cut -d' ' -f1)\" = \"{sha(b)}\" ] || exit 10"
                   for n, b in files.items())
appchk = "\n".join(f'  [ "$(sha256sum $APP/{n} | cut -d" " -f1)" = "{sha(files["app/" + n])}" ] || {{ echo "H6V3_VERIFY_FAIL app {n}"; exit 1; }}' for n in APPF)
# 31d2d85 HIGH (ADR-0006): --verify MEASURES the deployed bytes and reports their manifest; the gate compares it with the
# manifest of the independently tested vector (deployed payload == tested payload of this commit)
DEPLOYED = [(f"opt/nyxa-mailbox-worker/{n}", sha(files["app/" + n])) for n in APPF] + [(f"etc/systemd/system/{n}", sha(files["unit/" + n])) for n in UNITS]
assert sorted(map(list, DEPLOYED)) == json.loads(VECTOR)["deployed"], "the vector has to list exactly the files this bundle installs (vector-specs.json)"
RECORD = "" if review is None else f"""  node $W/gate/modules/governance/status-ledger/recordEvidence.mjs H6 $COMMIT {review} $W/gate/vector.json || {{ echo H6V3_EVIDENCE_REFUSED; exit 6; }}
"""
MANIFEST = sha("".join(f"{h}  {p}\n" for p, h in DEPLOYED).encode())
unitchk = "\n".join(f'  [ "$(sha256sum /etc/systemd/system/{n} | cut -d" " -f1)" = "{sha(files["unit/" + n])}" ] || {{ echo "H6V3_VERIFY_FAIL unit {n}"; exit 1; }}' for n in UNITS)
s = f"""#!/bin/bash
# NYXA-DEPLOY-IDENTITY v1
readonly SUBJECT=H6 COMMIT={commit}
# NYXA admin bundle: Claude worker H6 v3 upgrade, install only (build_claude_worker_h6v3_bundle.py); tree {tree}
TREE={tree}
set -u; export LC_ALL=C; W=$(mktemp -d) && [ -n "$W" ] && [ -d "$W" ] || {{ echo H6V3_NO_WORK_DIRECTORY; exit 7; }}; trap 'rm -rf "$W"' EXIT
UV="/etc/systemd/system/nyxa-claude-proxy.service /etc/systemd/system/nyxa-claude-cli.socket nyxa-claude-cli@verify.service /etc/systemd/system/nyxa-claude-runner.service /etc/systemd/system/nyxa-claude-worker.service"
APP=/opt/nyxa-mailbox-worker; SYS=/etc/systemd/system; BK=/var/lib/nyxa-admin/backup-claude-worker-h6v3; CRED=/var/lib/nyxa-claude-cred
die() {{ echo "H6V3_ABORT $*"; exit 7; }}
# exact expected states only: a failed query (bus error, missing unit) never counts as "paused" or "inactive"
paused() {{ [ "$(systemctl is-active "$1" 2>/dev/null)" = inactive ] && [ "$(systemctl is-enabled "$1" 2>/dev/null)" = disabled ]; }}
# Codex m-ee5b5df0 HIGH: the proxy has no [Install] section, systemd calls it "static": nothing can enable it. Only for this unit that counts as off.
off() {{ paused "$1" && return 0; [ "$1" = nyxa-claude-proxy.service ] && [ "$(systemctl is-active "$1" 2>/dev/null)" = inactive ] && [ "$(systemctl is-enabled "$1" 2>/dev/null)" = static ]; }}
# Codex m-ee5b5df0 HIGH: an account or group that exists already is only accepted when it is exactly what this bundle would create.
# gid_ok GROUP: a system gid that belongs to exactly one group name (Codex m-6904ab36 HIGH: a second group with the same number shares every right)
gid_ok() {{ local a g; a=$(getent group) && [ -n "$a" ] || {{ echo "group list not readable"; return 1; }}; g=$(printf '%s\n' "$a" | awk -F: -v n="$1" '$1==n{{print $3}}')
  [[ "$g" =~ ^[0-9]+$ ]] && [ "$g" -gt 0 ] && [ "$g" -lt 1000 ] || {{ echo "$1 is no system group"; return 1; }}
  [ "$(printf '%s\n' "$a" | awk -F: -v g="$g" '$3==g' | wc -l)" = 1 ] || {{ echo "$1 shares its gid"; return 1; }}; }}
# Codex m-5c0e6bba HIGH: "not there" is a good answer only before creation. identities_ok sets MUST=1, then the lookup by name has to succeed.
# account_ok NAME HOME [EXTRA_GROUP]; getent answers 2 for "not there", anything else but 0 is a failed query
account_ok() {{ local e r n p uid gid g home shell x all
  e=$(getent passwd "$1"); r=$?
  if [ $r = 2 ] && [ -z "${{MUST:-}}" ]; then getent group "$1" >/dev/null; [ $? = 2 ] || {{ echo "group $1 exists without its account"; return 1; }}; return 0; fi
  [ $r = 0 ] && [ -n "$e" ] || {{ echo "account query failed $1"; return 1; }}
  all=$(getent passwd) && [ -n "$all" ] || {{ echo "account list not readable"; return 1; }}
  IFS=: read -r n p uid gid g home shell <<< "$e"
  [ "$uid" -gt 0 ] && [ "$uid" -lt 1000 ] || {{ echo "$1 is no system account (uid $uid)"; return 1; }}
  [ "$(printf '%s\n' "$all" | awk -F: -v u="$uid" '$3==u' | wc -l)" = 1 ] || {{ echo "$1 shares its uid"; return 1; }}
  [ "$home" = "$2" ] && [ "$shell" = /usr/sbin/nologin ] || {{ echo "$1 has another home or a login shell"; return 1; }}
  [ "$(passwd -S "$1" 2>/dev/null | awk '{{print $2}}')" = L ] || {{ echo "$1 has a usable or unknown password state"; return 1; }}
  x=$(getent group "$1") && [ -n "$x" ] || {{ echo "$1 has no group of its own"; return 1; }}; gid_ok "$1" || return 1
  [ "$(printf %s "$x" | cut -d: -f3)" = "$gid" ] && [ -z "$(printf %s "$x" | cut -d: -f4)" ] || {{ echo "group $1 is not private"; return 1; }}
  [ -z "$(printf '%s\n' "$all" | awk -F: -v g="$gid" -v n="$1" '$4==g && $1!=n')" ] || {{ echo "group $1 is the main group of another account"; return 1; }}
  x=$(id -nG "$1") && [ -n "$x" ] || {{ echo "groups of $1 not readable"; return 1; }}
  for x in $x; do [ "$x" = "$1" ] || [ "$x" = "${{3:-$1}}" ] || {{ echo "$1 is in foreign group $x"; return 1; }}; done; return 0; }}
proxy_group_ok() {{ local e r gid m all; e=$(getent group nyxa-claude-proxy); r=$?; [ $r = 2 ] && [ -z "${{MUST:-}}" ] && return 0; [ $r = 0 ] && [ -n "$e" ] || {{ echo "group query failed"; return 1; }}
  gid=$(printf %s "$e" | cut -d: -f3); m=$(printf %s "$e" | cut -d: -f4)
  gid_ok nyxa-claude-proxy || return 1; all=$(getent passwd) && [ -n "$all" ] || {{ echo "account list not readable"; return 1; }}
  [ -z "$m" ] || [ "$m" = nyxa-claude-cli ] || {{ echo "nyxa-claude-proxy has foreign members: $m"; return 1; }}
  [ -z "$(printf '%s\n' "$all" | awk -F: -v g="$gid" '$4==g')" ] || {{ echo "nyxa-claude-proxy is the main group of an account"; return 1; }}; return 0; }}
# Codex m-99a45fde HIGH: after creation everything must exist and pass the same checks again; an empty answer is a failed query
identities_ok() {{ local n x MUST=1; for n in nyxa-claude-cred nyxa-claude-cli; do x=$(getent passwd $n) && [ -n "$x" ] || {{ echo "$n missing"; return 1; }}; done
  gid_ok nyxa-claude-proxy && gid_ok nyxa-claude-cred && gid_ok nyxa-claude-cli && account_ok nyxa-claude-cred $CRED && account_ok nyxa-claude-cli /nonexistent nyxa-claude-proxy && proxy_group_ok || return 1
  x=$(id -nG nyxa-claude-cred) && [ "$x" = nyxa-claude-cred ] || {{ echo "nyxa-claude-cred groups"; return 1; }}
  x=$(id -nG nyxa-claude-cli) && [ "$(printf '%s\\n' $x | sort | tr '\\n' ' ')" = "nyxa-claude-cli nyxa-claude-proxy " ] || {{ echo "nyxa-claude-cli groups"; return 1; }}
  x=$(id -nG nyxa-claude) && [ "$x" = nyxa-claude ] || {{ echo "runner user nyxa-claude must exist and have no extra groups"; return 1; }}; }}
# the backup is usable only with exactly the expected entries, once each, and matching bytes (Codex m-6904ab36 HIGH: sha256sum -c accepts a shortened list)
backup_ok() {{ ( cd "$BK" 2>/dev/null || exit 1; for f in manifest runner-claude.mjs {" ".join(OLDU)}; do [ -f $f ] && [ ! -L $f ] || exit 1; done   # Codex m-99a45fde HIGH: the manifest must be exactly the freshly computed list, compared as a whole
  m=$(sha256sum runner-claude.mjs {" ".join(OLDU)}) && [ -n "$m" ] && printf '%s\\n' "$m" | cmp -s - manifest ); }}
# f523161 HIGH: a unit that is not installed yet (or already removed) is idle when systemd answers not-found + inactive;
# any other answer, or a failed query, is not idle
idle() {{ local o; o=$(systemctl show -p LoadState -p ActiveState "$1" 2>/dev/null) || return 1
  case "$(printf '%s' "$o" | sort | tr '\n' ' ')" in "ActiveState=inactive LoadState=loaded "|"ActiveState=inactive LoadState=not-found ") return 0;; *) return 1;; esac; }}
# 31d2d85 HIGH: quiescence = no trigger can start H6 AND nothing of it is running (triggers paused, services and CLI instances idle).
# A failed query never counts as quiescent.
quiescent() {{
  for u in nyxa-claude-worker.timer nyxa-claude-runner.path; do paused $u || {{ echo "not-paused $u"; return 1; }}; done
  for u in nyxa-claude-worker.service nyxa-claude-runner.service; do idle $u || {{ echo "not-idle $u"; return 1; }}; done
  for u in nyxa-claude-proxy.service nyxa-claude-cli.socket; do idle $u || {{ echo "not-idle $u"; return 1; }}; done
  # f523161 HIGH: a queued start job is a pending execution even while every unit is still inactive
  J=$(systemctl list-jobs --no-legend --plain 2>/dev/null) || {{ echo "jobs-unknown"; return 1; }}
  [ -z "$(printf '%s' "$J" | grep -E 'nyxa-claude')" ] || {{ echo "job-queued"; return 1; }}
  L=$(systemctl list-units --all --plain --no-legend 'nyxa-claude-cli@*' 2>/dev/null) || {{ echo "cli-instances-unknown"; return 1; }}
  [ -z "$(printf '%s' "$L" | awk '$3!="inactive"')" ] || {{ echo "cli-instance-active"; return 1; }}
}}
# Codex m-4d87bc2b MEDIUM: a probe that could not run is no "cannot read": the account itself has to answer
cannot_read() {{ [ "$(runuser -u "$1" -- /bin/sh -c 'if test -r "$1"; then echo readable; else echo denied; fi' x "$2" 2>/dev/null)" = denied ]; }}
there() {{ [ -e "$1" ] || [ -L "$1" ]; }}
want() {{ case "$1" in {" ".join(f"$APP/{n}) echo {sha(files['app/' + n])};;" for n in APPF)} {" ".join(f"$SYS/{n}) echo {sha(files['unit/' + n])};;" for n in UNITS)} esac; }}
# ours PATH [OBJECT]: the object (default: what lies at PATH) is a regular file with exactly the bytes this bundle installs at PATH
ours() {{ local o=${{2:-$1}}; [ -f "$o" ] && [ ! -L "$o" ] && [ "$(sha256sum "$o" | cut -d' ' -f1)" = "$(want "$1")" ]; }}
# only the files that existed before have a backup; a repeated rollback finds them restored already
restored() {{ local n=${{1##*/}}; [ -f "$BK/$n" ] && [ ! -L "$1" ] && cmp -s "$BK/$n" "$1"; }}
# Codex m-466c1f50: files are prepared in our own private directory and placed with one rename that never replaces. One file system
# is a precondition (one_fs), so mv never copies. Nothing of ours ever lies under a guessable name beside the target
one_fs() {{ local d; d=$(stat -c %d $APP $SYS /var/lib/nyxa-admin) && [ "$(printf '%s\n' "$d" | sort -u | wc -l)" = 1 ]; }}   # a failed stat is no answer
# Limit (stated, not hidden): only root can write in these directories and this lock serializes our own runs. Another root process acting in the same
# milliseconds loses nothing (nothing is overwritten or deleted), but may leave a run that needs a person to finish it
move() {{ mv -nT "$1" "$2" 2>/dev/null; ! there "$1" && there "$2"; }}
# put FROM TO: the place must be empty; what somebody else puts there meanwhile stays, and the object that stands there afterwards is checked
put() {{ local t; t=$(mktemp "$BK/stage/${{2##*/}}.XXXXXXXX") && install -o root -g root -m 0644 "$1" "$t" && sync "$t" || return 1
  move "$t" "$2" && [ -f "$2" ] && [ ! -L "$2" ] && cmp -s "$1" "$2" && return 0; echo "H6V3_not_placed $2"; return 1; }}
# back OBJECT PATH: say "put back" only when it is
back() {{ move "$1" "$2" && echo "H6V3_foreign_put_back $2" || echo "H6V3_foreign_kept_at $1 for $2"; return 1; }}
# take PATH: move away without replacing, check what was really taken, put a foreign object back. Also finishes an interrupted take
take() {{ local o=$BK/out/${{1##*/}}
  if there "$1"; then there "$o" && {{ echo "H6V3_ROLLBACK_place_taken $o"; return 1; }}; move "$1" "$o" || {{ echo "H6V3_ROLLBACK_cannot_move $1"; return 1; }}; fi
  there "$o" || return 0; ours "$1" "$o" && return 0; back "$o" "$1"; }}
# swap FROM TO (apply): the file from before is moved away and must be the one in the backup; only then the new one is placed
swap() {{ local n=${{2##*/}}; there "$BK/was/$n" && return 1; move "$2" "$BK/was/$n" || return 1
  [ ! -L "$BK/was/$n" ] && cmp -s "$BK/$n" "$BK/was/$n" || {{ back "$BK/was/$n" "$2"; return 1; }}; put "$1" "$2"; }}
# m-096f1294 HIGH: apply and rollback are serialized; the completion marker is published only after a successful install
case "${{1:-}}" in --apply|--rollback) exec 9>/run/lock/nyxa-claude-h6v3.lock && flock -n 9 || {{ echo H6V3_LOCKED; exit 4; }};; esac
case "${{1:-}}" in
--apply)
  if [ -e "$BK" ]; then
    [ "$(cat $BK/commit 2>/dev/null)" = "$COMMIT" ] && [ -e $BK/complete ] && {{ echo H6V3_ALREADY_APPLIED_SAME_COMMIT; exit 0; }}
    [ "$(cat $BK/commit 2>/dev/null)" = "$COMMIT" ] && {{ echo H6V3_INTERRUPTED_INSTALL_PRESENT_rollback_first; exit 3; }}
    echo H6V3_OTHER_INSTALL_PRESENT; exit 3; fi
  [ -d /var/lib/nyxa-admin/backup-claude-worker ] || die "base claude worker install missing"
  q=$(quiescent) || die "H6 not provably quiescent before writes: $q"
  one_fs || die "targets and backup are not on one file system"
  rm -rf $BK.staging   # an unpublished staging dir is never evidence of anything
{unpack}
  for f in $W/app/*.mjs; do node --check $f || exit 5; done
  # ADR-0006: no deploy without an independently verified commit; the gate reads its sources itself
{RECORD}  node $W/gate/modules/governance/status-ledger/releaseGate.mjs H6 $COMMIT || {{ echo H6V3_RELEASE_GATE_BLOCK; exit 6; }}
  for u in {" ".join(NEWU)}; do [ -e /etc/systemd/system/$u ] && die "$u already exists"; done
  for f in {" ".join(NEWF)}; do [ -e $APP/$f ] && die "$APP/$f already exists"; done
  q=$(account_ok nyxa-claude-cred $CRED) || die "identity: $q"; q=$(account_ok nyxa-claude-cli /nonexistent nyxa-claude-proxy) || die "identity: $q"; q=$(proxy_group_ok) || die "identity: $q"
  if [ -e $CRED ] || [ -L $CRED ]; then [ ! -L $CRED ] && [ -d $CRED ] && [ "$(stat -c '%U %a' $CRED)" = "nyxa-claude-cred 700" ] || die "identity: $CRED is not the expected directory"; fi
  # 31d2d85 HIGH: the backup is staged, checked byte-for-byte against the originals, and only then published with one rename;
  # $BK therefore always holds a complete backup plus its manifest, or does not exist
  mkdir -m 700 $BK.staging && cp -a $APP/runner-claude.mjs {" ".join("/etc/systemd/system/" + u for u in OLDU)} $BK.staging/ || die backup-copy
  ( cd $BK.staging && sha256sum runner-claude.mjs {" ".join(OLDU)} > manifest ) || die backup-manifest
  cmp -s $APP/runner-claude.mjs $BK.staging/runner-claude.mjs || die "backup-mismatch runner-claude.mjs"
  for u in {" ".join(OLDU)}; do cmp -s /etc/systemd/system/$u $BK.staging/$u || die "backup-mismatch $u"; done
  echo "$COMMIT" > $BK.staging/commit && sync -f $BK.staging/manifest && mv -T $BK.staging $BK && sync && backup_ok && mkdir -m 700 $BK/stage $BK/was || die backup-publish
  getent group nyxa-claude-proxy >/dev/null || groupadd --system nyxa-claude-proxy || die group
  id nyxa-claude-cred >/dev/null 2>&1 || useradd --system --no-create-home --home-dir $CRED --shell /usr/sbin/nologin --user-group nyxa-claude-cred || die user-cred
  id nyxa-claude-cli >/dev/null 2>&1 || useradd --system --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin --user-group nyxa-claude-cli || die user-cli
  usermod -a -G nyxa-claude-proxy nyxa-claude-cli || die usermod
  q=$(identities_ok) || die "identity after creation: $q"
  install -d -o nyxa-claude-cred -g nyxa-claude-cred -m 0700 $CRED || die cred-dir
  for f in {" ".join(NEWF)}; do put $W/app/$f $APP/$f || die "app $f"; done
  for u in {" ".join(NEWU)}; do put $W/unit/$u $SYS/$u || die "unit $u"; done
  swap $W/app/runner-claude.mjs $APP/runner-claude.mjs || die "app runner-claude.mjs"
  for u in {" ".join(OLDU)}; do swap $W/unit/$u $SYS/$u || die "unit $u"; done
  systemctl daemon-reload || die daemon-reload
  systemd-analyze verify $UV >/dev/null 2>&1 || die "systemd-analyze verify exit $?"
  for u in nyxa-claude-proxy.service nyxa-claude-cli.socket nyxa-claude-runner.path nyxa-claude-worker.timer; do off $u || die "$u not off"; done
  q=$(quiescent) || die "H6 not quiescent after install: $q"
  touch $BK/complete && sync || die marker
  echo "H6V3_INSTALLED commit=$COMMIT nothing enabled; token present: $([ -s $CRED/oauth-token ] && echo yes || echo no)";;
--verify)
{appchk}
{unitchk}
  [ "$(stat -c '%U:%G %a' $CRED)" = "nyxa-claude-cred:nyxa-claude-cred 700" ] || {{ echo H6V3_VERIFY_FAIL cred-dir; exit 1; }}
  q=$(identities_ok) || {{ echo "H6V3_VERIFY_FAIL identity: $q"; exit 1; }}
  cannot_read nyxa-claude-cli $CRED/oauth-token || {{ echo H6V3_VERIFY_FAIL cli-reads-credential; exit 1; }}
  cannot_read nyxa-claude-cli /var/lib/nyxa-claude-spool/jobs || {{ echo H6V3_VERIFY_FAIL cli-reads-spool; exit 1; }}
  # m-096f1294 HIGH: every unit of the install provably inactive AND disabled; verifier judged by its exit status
  for u in nyxa-claude-proxy.service nyxa-claude-cli.socket nyxa-claude-runner.path nyxa-claude-worker.timer; do off $u || {{ echo "H6V3_VERIFY_FAIL $u not off"; exit 1; }}; done
  q=$(quiescent) || {{ echo "H6V3_VERIFY_FAIL not quiescent: $q"; exit 1; }}
  systemd-analyze verify $UV >/dev/null 2>&1 || {{ echo "H6V3_VERIFY_FAIL systemd-analyze exit $?"; exit 1; }}
  [ "$(cat $BK/commit 2>/dev/null)" = "$COMMIT" ] && [ -e $BK/complete ] || {{ echo H6V3_VERIFY_FAIL install-incomplete-or-other-commit; exit 1; }}
  M=$(cd / && sha256sum {" ".join(p for p, _ in DEPLOYED)} | sha256sum | cut -d' ' -f1)
  [ "$M" = "{MANIFEST}" ] || {{ echo "H6V3_VERIFY_FAIL deployed manifest $M"; exit 1; }}
  echo "H6V3_VERIFIED subject=$SUBJECT commit=$COMMIT tree=$TREE installed, nothing enabled, worker timer paused"
  echo "NYXA-EFFECT v1 subject=$SUBJECT commit=$COMMIT deployed_manifest=$M";;
--rollback)
  [ -d "$BK" ] || {{ echo H6V3_NOTHING_TO_ROLL_BACK; exit 0; }}
  [ "$(cat $BK/commit 2>/dev/null)" = "$COMMIT" ] || {{ echo H6V3_ROLLBACK_REFUSED_install_of_other_commit; exit 0; }}
  # m-096f1294 HIGH: the backup is retired ONLY after every restore step and the reload succeeded; otherwise it stays and we fail
  backup_ok || {{ echo H6V3_ROLLBACK_REFUSED_backup_corrupt_kept; exit 1; }}
  one_fs || {{ echo H6V3_ROLLBACK_REFUSED_not_one_file_system; exit 1; }}
  # an apply aborted between moving a file away and checking it: a foreign one still lies in $BK/was and needs its owner's decision
  for n in runner-claude.mjs {" ".join(OLDU)}; do there $BK/was/$n || continue; [ ! -L $BK/was/$n ] && cmp -s $BK/$n $BK/was/$n || {{ echo "H6V3_ROLLBACK_REFUSED_foreign_kept_at $BK/was/$n"; exit 1; }}; done
  # Codex m-ce4d5d8d HIGH: a file replaced since the installation belongs to somebody else. Checked before anything is stopped or changed
  for p in {" ".join("$SYS/" + u for u in UNITS)} {" ".join("$APP/" + f for f in APPF)}; do there $p || continue; ours $p || restored $p || {{ echo "H6V3_ROLLBACK_REFUSED_foreign_or_modified $p"; exit 1; }}; done
  # Codex m-6904ab36 HIGH: from the first change on (stopping included, m-99a45fde) this is no complete install any more; a later --apply then demands the rollback first
  rm -f $BK/complete && [ ! -e $BK/complete ] && sync -f $BK || {{ echo H6V3_ROLLBACK_REFUSED_marker_not_removed; exit 1; }}
  # 31d2d85 HIGH: stop/disable results are not trusted; quiescence is checked, and without it nothing is touched
  systemctl disable --now nyxa-claude-cli.socket nyxa-claude-proxy.service 2>/dev/null
  systemctl stop 'nyxa-claude-cli@*.service' 2>/dev/null
  q=$(quiescent) || {{ echo "H6V3_ROLLBACK_NOT_QUIESCENT_backup_kept $q"; exit 1; }}
  # Codex m-ce4d5d8d HIGH: nothing is deleted or overwritten that is not ours. Each file is moved away first, then the object really taken is checked
  RB=0; mkdir -p -m 700 $BK/out $BK/stage || {{ echo H6V3_ROLLBACK_INCOMPLETE_backup_kept; exit 1; }}
  for p in {" ".join("$SYS/" + u for u in NEWU)} {" ".join("$APP/" + f for f in NEWF)}; do take $p || RB=1; done
  for p in $APP/runner-claude.mjs {" ".join("$SYS/" + u for u in OLDU)}; do n=${{p##*/}}; cmp -s $BK/$n $p && [ ! -L $p ] && continue; take $p && put $BK/$n $p || RB=1; done
  systemctl daemon-reload || RB=1
  cmp -s $BK/runner-claude.mjs $APP/runner-claude.mjs || RB=1
  for u in {" ".join(OLDU)}; do cmp -s $BK/$u /etc/systemd/system/$u || RB=1; done
  q=$(quiescent) || RB=1
  [ $RB = 0 ] || {{ echo H6V3_ROLLBACK_INCOMPLETE_backup_kept; exit 1; }}
  mv $BK $BK.rolled-back-$(date -u +%s) || {{ echo H6V3_ROLLBACK_RETIRE_FAILED; exit 1; }}; echo H6V3_ROLLED_BACK_identities_and_cred_dir_kept;;
*) exit 2;;
esac
"""
import re as _re
assert len(_re.findall(r"\b(SUBJECT|COMMIT)\s*=", s)) == 2, "identity must be declared exactly once, in the header"
Path(out).write_text(s); print("BUNDLE", sha(s.encode()), "COMMIT", commit, "DEPLOY_MANIFEST", MANIFEST, "VECTOR", sha(VECTOR))
