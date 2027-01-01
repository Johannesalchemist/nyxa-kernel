#!/usr/bin/env python3
"""Status ledger bundle (a01, phase 2 of build_codex_binding_bundle.py). PREPARED, NOT INSTALLED: creates a system user, so it needs its own passkey.
Creates what the ADR-0006 release gate reads and what is missing on server B:
  user/group nyxa-runrec (no login, no home)             the recorder: the only writer of run and binding records
  /var/lib/nyxa-status-ledger          root 0755          ledger.jsonl is NOT created here (absent = empty ledger = gate says BLOCK)
  /var/lib/nyxa-status-ledger/vectors  root 0755
  /var/lib/nyxa-status-ledger/{runs,bindings}  nyxa-runrec 0755
  /var/lib/nyxa-codex-spool/results/runs  nyxa-codex:nyxa-codex 0750 (otherwise the runner creates it with the group of its parent and the recorder cannot read it)
  /opt/nyxa-mailbox-worker/runRecorder.mjs, nyxa-run-recorder.{service,path}; the path unit is enabled.
Pinned as preconditions: reviewBinding.mjs and workerCore.mjs as installed (the recorder imports them).
Ownership (Codex m-2a35fed0, m-4c7c885c): everything is made inside the private marker directory, recorded there (device:inode:owner:birth) and only then moved to its place, never over something existing.
Attempt: the marker names the calling process (pid, start, boot; the executor runs --apply and --rollback as children of one process). --rollback acts only on the attempt of its own caller;
anyone else has to name the attempt: --rollback-attempt ID (the id is in the marker file "attempt" and in the output of --apply).
Rollback deletes no file and no directory: it moves the object into the marker directory and checks what it really took there; a foreign or changed object is put back and the rollback stops.
Directories with content are evidence and stay in place, the user stays while the ledger directory stays.
usage: build_status_ledger_bundle.py <git-dir> <commit> <out.sh> [--test-root DIR]   (test variant: no systemd, accounts are lines in DIR/etc/passwd)"""
import base64, hashlib, os, re, subprocess, sys
from pathlib import Path
repo, commit, out, *rest = sys.argv[1:]
assert re.fullmatch(r"[0-9a-f]{40}", commit)
T = rest[rest.index("--test-root") + 1] if "--test-root" in rest else None
git = lambda *a: subprocess.run(["git", "--no-replace-objects", "-C", repo, *a], check=True, capture_output=True, env={**os.environ, "GIT_NO_REPLACE_OBJECTS": "1"}).stdout
assert git("rev-parse", "--verify", f"{commit}^{{commit}}").decode().strip() == commit
SRC = "modules/integration/mailbox-worker"
at = lambda p: git("show", f"{commit}:{SRC}/{p}")
sha = lambda b: hashlib.sha256(b).hexdigest()
P = lambda p: f"{T or ''}{p}"
FILES = {"rec": ("runRecorder.mjs", P("/opt/nyxa-mailbox-worker/runRecorder.mjs")), "svc": ("systemd/nyxa-run-recorder.service", P("/etc/systemd/system/nyxa-run-recorder.service")),
         "pth": ("systemd/nyxa-run-recorder.path", P("/etc/systemd/system/nyxa-run-recorder.path"))}
B = {k: at(s) for k, (s, _) in FILES.items()}
assert b"results/bindings" in B["svc"] and b"results/bindings" in B["pth"] and b"missingDirs" in B["rec"], "commit without the binding side of the recorder"
# installed bytes, not repo bytes: workerCore.mjs on server B is older than the repo (0240fd17, same pin as in build_codex_binding_bundle.py)
PIN = {"reviewBinding.mjs": sha(at("reviewBinding.mjs")), "workerCore.mjs": "0240fd174dcb7f596d411b97dfd1b1804be09bd2095b4f3ae9aed145b4d36384"}
if T: PIN = {n: sha((Path(T) / "opt/nyxa-mailbox-worker" / n).read_bytes()) for n in PIN}
get = "\n".join(f"  printf %s '{base64.b64encode(b).decode()}' | base64 -d > $W/{k}.src; [ \"$(h $W/{k}.src)\" = {sha(b)} ] || die payload-{k} 10" for k, b in B.items())
pins = "\n".join(f"  [ \"$(h $D/{n})\" = {v} ] || die \"input-drift {n}\" 4" for n, v in PIN.items())
# Codex m-ce4d5d8d HIGH: --verify checks the same dependencies and the spool, not only our own files
vpins = "\n".join(f"  [ ! -L $D/{n} ] && [ \"$(h $D/{n})\" = {v} ] || {{ echo \"SLG_VERIFY_FAIL dependency {n}\"; exit 1; }}" for n, v in PIN.items())
if T:   # test variant
    acct = f"""PW={T}/etc/passwd
has_user() {{ grep -q "^$RU:" $PW; }}
has_group() {{ has_user; }}
mk_user() {{ echo "$RU:x:$(id -u):$(id -g):$1:/nonexistent:/usr/sbin/nologin" >> $PW; }}
rm_user() {{ sed -i "/^$RU:/d" $PW; }}
ids() {{ grep "^$RU:" $PW | cut -d: -f3-5; }}
sc() {{ ${{SLG_TEST_SC:-:}} "$@"; }}
owner() {{ :; }}
path_on() {{ true; }}
units_off() {{ ! there {T}/busy; }}
analyze() {{ true; }}"""
else:
    acct = """has_user() { getent passwd $RU >/dev/null; }
has_group() { getent group $RU >/dev/null; }
mk_user() { useradd --system --user-group --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin --comment "$1" $RU; }
rm_user() { userdel $RU && { ! has_group || groupdel $RU; }; }
sc() { systemctl "$@"; }
ids() { local u g; u=$(getent passwd $RU | cut -d: -f3-5) && g=$(getent group $RU | cut -d: -f3) && [ -n "$g" ] && [ "$(echo "$u" | cut -d: -f2)" = "$g" ] && echo "$u"; }
owner() { chown -h "$1" "$2"; }
path_on() { [ "$(systemctl is-active nyxa-run-recorder.path 2>/dev/null)" = active ] && [ "$(systemctl is-enabled nyxa-run-recorder.path 2>/dev/null)" = enabled ]; }
units_off() { local u; for u in nyxa-run-recorder.path nyxa-run-recorder.service; do case "$(systemctl show -p ActiveState --value $u 2>/dev/null)" in inactive|failed) ;; *) return 1;; esac; done; }
analyze() { systemd-analyze verify $SVC $PTH >/dev/null 2>&1; }"""
s = f"""#!/bin/bash
# NYXA-DEPLOY-IDENTITY v1
readonly SUBJECT=STATUS-LEDGER COMMIT={commit}
# Status ledger, recorder user and recorder units. See {SRC}/install/build_status_ledger_bundle.py
set -u; export LC_ALL=C; umask 022
RU=nyxa-runrec; D={P("/opt/nyxa-mailbox-worker")}; L={P("/var/lib/nyxa-status-ledger")}; RES={P("/var/lib/nyxa-codex-spool/results")}; M={P("/var/lib/nyxa-admin")}/status-ledger-{commit[:7]}
REC={FILES['rec'][1]}; SVC={FILES['svc'][1]}; PTH={FILES['pth'][1]}
h() {{ sha256sum "$1" 2>/dev/null | cut -d' ' -f1; }}
there() {{ [ -e "$1" ] || [ -L "$1" ]; }}
die() {{ echo "SLG_ABORT $1"; exit $2; }}
no() {{ echo "SLG_ROLLBACK_INCOMPLETE $1"; exit 1; }}
di() {{ stat -c '%d:%i:%u:%w' "$1" 2>/dev/null; }}
# who calls: pid, start time and boot of the parent process. A parent of pid 1 identifies nobody
caller() {{ local t b; [ "$PPID" -gt 1 ] && [ "$(sed 's/.*) //' /proc/$$/stat | cut -d' ' -f2)" = "$PPID" ] && t=$(sed 's/.*) //' /proc/$PPID/stat | cut -d' ' -f20) && [ -n "$t" ] && b=$(cat /proc/sys/kernel/random/boot_id) && echo "$PPID.$t.$b"; }}
got() {{ [ -n "$2" ] && echo "$2" > $M/$1.tmp && sync $M/$1.tmp && mv $M/$1.tmp $M/$1 && sync $M; }}
mine() {{ [ -s $M/$1 ] && [ ! -L "$2" ] && [ "$(cat $M/$1)" = "$(di "$2")" ]; }}
# one rename that never replaces; one file system is a precondition, so mv never copies
move() {{ mv -nT "$1" "$2" 2>/dev/null; ! there "$1" && there "$2"; }}
# place NAME FROM TO: recorded before it becomes visible. A file keeps its second link in the marker directory, so its inode cannot be given to another file
place_file() {{ got $1 "$(di $2)" && ln -T $2 $3 && mine $1 $3; }}
place_dir() {{ got $1 "$(di $2)" && move $2 $3 && mine $1 $3; }}
# empty NAME PATH: the ledger directory holds its three directories and nothing else, any other directory holds nothing at all
empty() {{ if [ $1 = L ]; then [ -z "$(find "$2" -mindepth 1 ! '(' -type d '(' -path "$2/vectors" -o -path "$2/runs" -o -path "$2/bindings" ')' ')' -print -quit 2>&1)" ]; else [ -z "$(find "$2" -mindepth 1 -print -quit 2>&1)" ]; fi; }}
ours() {{ mine $1 "$2" && if [ -d "$2" ]; then empty $1 "$2"; else [ -f "$2" ] && [ "$(h "$2")" = "$(want $3)" ]; fi; }}
# take NAME PATH: move first, then check the object that was really taken; what is not ours goes back
take() {{ if there $2; then there $M/out/$1 && no "not-ours $2"; move $2 $M/out/$1 || no "cannot-move $2"; fi
  there $M/out/$1 || return 0; ours $1 $M/out/$1 $2 && return 0
  move $M/out/$1 $2 && no "not-ours-or-modified, put back: $2"; no "not-ours-or-modified, place taken, kept as $M/out/$1 for $2"; }}
{acct}
A={P("/var/lib/nyxa-admin")}
[ -d $A ] && [ ! -L $A ] && [ "$(stat -c %u $A)" = "$(id -u)" ] && [ -z "$(find $A -maxdepth 0 -perm /022)" ] || die admin-directory-not-private 7
exec 9>>$A/status-ledger.lock && flock -n 9 || die locked 7
# everything systemd could know under the names of our units besides the two unit files: links, drop-ins, other locations
U={P("/etc/systemd/system")}; WANT=$U/paths.target.wants/nyxa-run-recorder.path
extra() {{ local d l=; for d in $U {P("/run/systemd/system")} {P("/usr/lib/systemd/system")} {P("/usr/local/lib/systemd/system")}; do ! there $d || l="$l $d"; done; find $l -name 'nyxa-run-recorder.*' ! -path $SVC ! -path $PTH 2>/dev/null || echo search-failed; }}
want() {{ case "$1" in $REC) echo {sha(B['rec'])};; $SVC) echo {sha(B['svc'])};; $PTH) echo {sha(B['pth'])};; esac; }}
verify() {{
  [ -e $M/complete ] || {{ echo SLG_VERIFY_FAIL not-applied; exit 1; }}
  for f in $REC $SVC $PTH; do [ ! -L $f ] && [ "$(h $f)" = "$(want $f)" ] || {{ echo "SLG_VERIFY_FAIL $f"; exit 1; }}; done
  # Codex m-466c1f50 HIGH: mode and owner alone also fit a plain file; the recorder needs directories
  for x in runs bindings vectors; do [ -d $L/$x ] && [ ! -L $L/$x ] || {{ echo "SLG_VERIFY_FAIL no-directory $L/$x"; exit 1; }}; done
  has_user && [ "$(stat -c %a:%U $L/runs)" = "755:$({'id -un' if T else 'echo $RU'})" ] && [ "$(stat -c %a:%U $L/bindings)" = "755:$({'id -un' if T else 'echo $RU'})" ] && [ "$(stat -c %a:%u $L)" = "755:{'$(id -u)' if T else '0'}" ] && [ "$(stat -c %a:%u $L/vectors)" = "755:{'$(id -u)' if T else '0'}" ] || {{ echo SLG_VERIFY_FAIL ownership; exit 1; }}
{vpins}
  for x in "L $L" "spool $RES/runs"; do set -- $x; [ -d $2 ] && mine $1 $2 || {{ echo "SLG_VERIFY_FAIL directory $2"; exit 1; }}; done
  [ "$(stat -c %a:%U:%G $RES/runs)" = "{'2750:$(id -un):$(id -gn)' if T else '2750:nyxa-codex:nyxa-codex'}" ] || {{ echo SLG_VERIFY_FAIL spool-ownership; exit 1; }}
  [ -d $RES/bindings ] && [ ! -L $RES/bindings ] || {{ echo SLG_VERIFY_FAIL spool-without-bindings; exit 1; }}
  [ -s $M/user ] && [ "$(ids)" = "$(cat $M/user)" ] || {{ echo SLG_VERIFY_FAIL account; exit 1; }}
  path_on || {{ echo SLG_VERIFY_FAIL path-unit; exit 1; }}
  echo "SLG_VERIFIED records runs=$(ls $L/runs | wc -l) bindings=$(ls $L/bindings | wc -l)"
}}
case "${{1:-}}" in
--apply)
  # the executor calls --rollback after any failed --apply: a second apply of a complete installation must therefore not fail
  # but it is checked again: success is only said for what stands now (a failure rolls back nothing, the attempt is another one)
  [ -e $M/complete ] && {{ verify; echo SLG_ALREADY_APPLIED_SAME_COMMIT; exit 0; }}
  there $M && die rollback-pending 3
{pins}
  has_user || has_group && die "account-already-present $RU" 4
  for f in $REC $SVC $PTH $L $RES/runs; do there $f && die "already-present $f" 4; done
  [ -d $RES/bindings ] && [ ! -L $RES/bindings ] || die "spool-without-bindings (a14 not installed)" 4
  [ -z "$(extra)" ] || die "foreign-unit-links $(extra | head -1)" 4
  for f in $REC $SVC $PTH $L $RES/runs; do [ "$(stat -c %d "$(dirname $f)")" = "$(stat -c %d $A)" ] || die "other-file-system $f" 4; done
  ID=$(caller) && [ -n "$ID" ] || die caller-unknown 4
  W=$(mktemp -d $A/.status-ledger-XXXXXXXX) && [ -n "$W" ] && [ -d "$W" ] || die no-work-directory 7; trap 'rm -rf "$W"' EXIT
{get}
  mkdir $W/app && cp $W/rec.src $W/app/runRecorder.mjs && cp $D/reviewBinding.mjs $D/workerCore.mjs $W/app/ || die work-copy 7
  node --input-type=module -e 'const r = await import(process.argv[2]); if (typeof r.missingDirs !== "function" || typeof r.ingestBindings !== "function") process.exit(1);' x "file://$W/app/runRecorder.mjs" || die recorder-does-not-load 5
  chmod 0644 $W/rec.src $W/svc.src $W/pth.src && mkdir $W/out && echo "$ID" > $W/attempt && sync $W/* || die marker 7
  # the marker appears complete, with the attempt in it, before the first change: from here on every abort can be rolled back
  move $W $M && sync $A || die marker 7
  echo "SLG_ATTEMPT $ID"
  : > $M/user.intent && sync $M/user.intent && N=nyxa-slg-$(od -An -N16 -tx1 /dev/urandom | tr -cd 0-9a-f) && [ ${{#N}} = 41 ] && mk_user "$N" && I=$(ids) && [ "${{I##*:}}" = "$N" ] && got user "$I" || die user 7
  mkdir -m 0755 $M/L.d $M/L.d/vectors $M/L.d/runs $M/L.d/bindings && owner $RU:$RU $M/L.d/runs && owner $RU:$RU $M/L.d/bindings && place_dir L $M/L.d $L || die directories 7
  # its parent is writable for a group: finished and recorded in the marker directory, then one rename
  mkdir $M/spool.d && owner nyxa-codex:nyxa-codex $M/spool.d && chmod 2750 $M/spool.d && place_dir spool $M/spool.d $RES/runs || die spool 7
  place_file rec $M/rec.src $REC && place_file svc $M/svc.src $SVC && place_file pth $M/pth.src $PTH || die files 7
  analyze || die unit-check 7
  sc daemon-reload && sc enable --now nyxa-run-recorder.path || die path-unit 7
  sc start nyxa-run-recorder.service || die first-run 7   # takes in records written before; fails if the unit does not see a directory
  : > $M/complete && sync $M/complete && sync $M || die marker-complete 7
  echo SLG_APPLIED;;
--verify)
  verify;;
--rollback|--rollback-attempt)
  [ -d $M ] && [ ! -L $M ] || {{ echo SLG_NOTHING_TO_ROLL_BACK; exit 0; }}
  if [ "$1" = --rollback ]; then ID=$(caller); else ID=${{2:-}}; fi
  [ -n "$ID" ] && [ "$ID" = "$(cat $M/attempt)" ] || {{ echo "SLG_OTHER_ATTEMPT nothing changed, installed by $(cat $M/attempt)"; exit 3; }}
  # an account exists although only the intent was recorded: whose it is cannot be proven, so nothing is changed
  [ ! -e $M/user.intent ] || [ -s $M/user ] || {{ ! has_user && ! has_group; }} || no "account-of-unknown-origin $RU"
  for x in "rec $REC" "svc $SVC" "pth $PTH"; do set -- $x; there $2 || continue; ours $1 $2 $2 || no "not-ours-or-modified $2"; done   # before any unit is stopped
  # Codex m-ce4d5d8d HIGH: whose account it is gets settled before the first unit is stopped or file is taken, otherwise a mismatch leaves half an installation
  [ ! -s $M/user ] || {{ ! has_user && ! has_group; }} || [ "$(ids)" = "$(cat $M/user)" ] || no account-changed
  # disable removes every link: only the one that enable made may exist
  X=$(extra); [ -z "$X" ] || {{ [ "$X" = $WANT ] && [ -L $WANT ] && [ "$(readlink $WANT)" = $PTH ]; }} || no "foreign-unit-links $X"
  rm -f $M/complete   # from here on --apply refuses until the rollback is through
  if there $PTH; then sc disable --now nyxa-run-recorder.path || no path-unit; fi
  if there $SVC; then sc stop nyxa-run-recorder.service || no service; fi
  units_off || no units-still-active
  take pth $PTH; take svc $SVC; take rec $REC
  sc daemon-reload || no daemon-reload
  # a directory with content is evidence and stays; a directory that is not the recorded one is left alone
  KEPT=; for x in "L $L" "spool $RES/runs"; do set -- $x; if there $2 && ! ours $1 $2; then KEPT="$KEPT $2"; else take $1 $2; fi; done
  if [ -s $M/user ] && {{ has_user || has_group; }}; then if there $L; then KEPT="$KEPT user:$RU"
    else [ "$(ids)" = "$(cat $M/user)" ] || no account-changed; rm_user && ! has_user && ! has_group || no user; fi; fi
  mv -T $M $M.rolled-back-$(date -u +%s%N) || no marker
  [ -z "$KEPT" ] || echo "SLG_NOTE kept as evidence:$KEPT (a new --apply refuses until this is settled)"; echo SLG_ROLLED_BACK;;
*) exit 2;;
esac
"""
assert len(re.findall(r"\b(SUBJECT|COMMIT)\s*=", s)) == 2
Path(out).write_text(s); print("BUNDLE", sha(s.encode()))
