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
Ownership (Codex m-2a35fed0): every created thing is recorded in the marker directory after an intent line; rollback touches only what is recorded and still the same (uid/gid, device:inode, hash).
The spool directory lies in a group-writable parent, so it is made and removed as nyxa-codex, never as root.
Rollback removes only what is unchanged and empty; records, vectors and the ledger are evidence and are never deleted, the user stays while it owns records.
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
get = "\n".join(f"  printf %s '{base64.b64encode(b).decode()}' | base64 -d > $W/{k}; [ \"$(h $W/{k})\" = {sha(b)} ] || die payload-{k} 10" for k, b in B.items())
pins = "\n".join(f"  [ \"$(h $D/{n})\" = {v} ] || die \"input-drift {n}\" 4" for n, v in PIN.items())
if T:   # test variant
    acct = f"""PW={T}/etc/passwd
has_user() {{ grep -q "^$RU:" $PW; }}
has_group() {{ has_user; }}
mk_user() {{ echo "$RU:x:$(id -u):$(id -g)::/nonexistent:/usr/sbin/nologin" >> $PW; }}
rm_user() {{ sed -i "/^$RU:/d" $PW; }}
ids() {{ grep "^$RU:" $PW | cut -d: -f3,4; }}
sc() {{ ${{SLG_TEST_SC:-:}} "$@"; }}
owner() {{ :; }}
as_codex() {{ "$@"; }}
CG=$(id -g)
path_on() {{ true; }}
units_off() {{ ! there {T}/busy; }}
analyze() {{ true; }}"""
else:
    acct = """has_user() { getent passwd $RU >/dev/null; }
has_group() { getent group $RU >/dev/null; }
mk_user() { useradd --system --user-group --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin $RU; }
rm_user() { userdel $RU && { ! has_group || groupdel $RU; }; }
sc() { systemctl "$@"; }
ids() { local u g; u=$(getent passwd $RU | cut -d: -f3,4) && g=$(getent group $RU | cut -d: -f3) && [ -n "$u" ] && [ "${u#*:}" = "$g" ] && echo "$u"; }
owner() { chown -h "$1" "$2"; }
as_codex() { runuser -u nyxa-codex -- "$@"; }
CG=nyxa-codex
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
di() {{ stat -c %d:%i "$1" 2>/dev/null; }}
# journal: <name>.intent before, <name> after. mine NAME PATH: recorded by this installation and still the same object
intent() {{ : > $M/$1.intent && sync $M/$1.intent; }}
got() {{ echo "$2" > $M/$1.tmp && sync $M/$1.tmp && mv $M/$1.tmp $M/$1; }}
mine() {{ [ -s $M/$1 ] && [ ! -L "$2" ] && [ "$(cat $M/$1)" = "$(di "$2")" ]; }}
new_dir() {{ intent $1 && mkdir -m 0755 $2 && got $1 "$(di $2)"; }}
new_file() {{ intent $1 && install -m 0644 $3 $2.slg-new && got $1 "$(di $2.slg-new)" && ln $2.slg-new $2 && rm -f $2.slg-new; }}   # ln never replaces an existing file
{acct}
exec 9>{P("/var/lib/nyxa-admin")}/status-ledger.lock && flock -n 9 || die locked 7
want() {{ case "$1" in $REC) echo {sha(B['rec'])};; $SVC) echo {sha(B['svc'])};; $PTH) echo {sha(B['pth'])};; esac; }}
case "${{1:-}}" in
--apply)
  # the executor calls --rollback after any failed --apply: a second apply of a complete installation must therefore not fail
  [ -e $M/complete ] && {{ echo SLG_ALREADY_APPLIED_SAME_COMMIT; exit 0; }}
  there $M && die rollback-pending 3
{pins}
  has_user || has_group && die "account-already-present $RU" 4
  for f in $REC $SVC $PTH $REC.slg-new $SVC.slg-new $PTH.slg-new $L $RES/runs; do there $f && die "already-present $f" 4; done
  [ -d $RES/bindings ] && [ ! -L $RES/bindings ] || die "spool-without-bindings (a14 not installed)" 4
  W=$(mktemp -d) && [ -n "$W" ] && [ -d "$W" ] || die no-work-directory 7; trap 'rm -rf "$W"' EXIT
{get}
  mkdir $W/app && cp $W/rec $W/app/runRecorder.mjs && cp $D/reviewBinding.mjs $D/workerCore.mjs $W/app/ || die work-copy 7
  node --input-type=module -e 'const r = await import(process.argv[2]); if (typeof r.missingDirs !== "function" || typeof r.ingestBindings !== "function") process.exit(1);' x "file://$W/app/runRecorder.mjs" || die recorder-does-not-load 5
  # the marker comes first: from here on every abort can be rolled back
  mkdir -m 700 $M || die marker 7
  intent user && mk_user && I=$(ids) && [ -n "$I" ] && got user "$I" || die user 7
  new_dir L $L && new_dir vectors $L/vectors && new_dir runs $L/runs && new_dir bindings $L/bindings && owner $RU:$RU $L/runs && owner $RU:$RU $L/bindings || die directories 7
  # parent is writable for a group: no step here with root rights
  intent spool && as_codex mkdir -m 0750 $RES/runs && got spool "$(di $RES/runs)" && as_codex chgrp $CG $RES/runs && mine spool $RES/runs || die spool 7
  new_file rec $REC $W/rec && new_file svc $SVC $W/svc && new_file pth $PTH $W/pth || die files 7
  analyze || die unit-check 7
  sc daemon-reload && sc enable --now nyxa-run-recorder.path || die path-unit 7
  sc start nyxa-run-recorder.service || die first-run 7   # takes in records written before; fails if the unit does not see a directory
  touch $M/complete; echo SLG_APPLIED;;
--verify)
  [ -e $M/complete ] || {{ echo SLG_VERIFY_FAIL not-applied; exit 1; }}
  for f in $REC $SVC $PTH; do [ ! -L $f ] && [ "$(h $f)" = "$(want $f)" ] || {{ echo "SLG_VERIFY_FAIL $f"; exit 1; }}; done
  has_user && [ "$(stat -c %a:%U $L/runs)" = "755:$({'id -un' if T else 'echo $RU'})" ] && [ "$(stat -c %a:%U $L/bindings)" = "755:$({'id -un' if T else 'echo $RU'})" ] && [ "$(stat -c %a:%u $L)" = "755:{'$(id -u)' if T else '0'}" ] && [ "$(stat -c %a:%u $L/vectors)" = "755:{'$(id -u)' if T else '0'}" ] || {{ echo SLG_VERIFY_FAIL ownership; exit 1; }}
  path_on || {{ echo SLG_VERIFY_FAIL path-unit; exit 1; }}
  echo "SLG_VERIFIED records runs=$(ls $L/runs | wc -l) bindings=$(ls $L/bindings | wc -l)";;
--rollback)
  [ -d $M ] && [ ! -L $M ] || {{ echo SLG_NOTHING_TO_ROLL_BACK; exit 0; }}
  rm -f $M/complete   # from here on --apply refuses until the rollback is through
  # something exists although only the intent was recorded: whose it is cannot be proven, so nothing is deleted
  [ ! -e $M/user.intent ] || [ -s $M/user ] || {{ ! has_user && ! has_group; }} || no "account-of-unknown-origin $RU"
  for x in "rec $REC" "svc $SVC" "pth $PTH"; do set -- $x
    for f in $2 $2.slg-new; do there $f || continue; if [ -s $M/$1 ]; then mine $1 $f && [ "$(h $f)" = "$(want $2)" ] || no "not-ours-or-modified $f"
      elif [ -e $M/$1.intent ] && [ $f != $2 ]; then rm -f $f; else no "not-ours $f"; fi; done; done   # only our own half-written temporary file has an intent without a record
  if there $PTH; then sc disable --now nyxa-run-recorder.path || no path-unit; fi
  if there $SVC; then sc stop nyxa-run-recorder.service || no service; fi
  units_off || no units-still-active
  rm -f $PTH $SVC $REC $PTH.slg-new $SVC.slg-new $REC.slg-new; for f in $PTH $SVC $REC; do there $f && no "$f"; done
  sc daemon-reload || no daemon-reload
  # rmdir only: a directory with content is evidence and stays; a directory that is not the recorded one is left alone
  KEPT=; for x in "runs $L/runs" "bindings $L/bindings" "vectors $L/vectors" "L $L"; do set -- $x; there $2 || continue; mine $1 $2 && rmdir $2 2>/dev/null || KEPT="$KEPT $2"; done
  if there $RES/runs; then mine spool $RES/runs && as_codex rmdir $RES/runs 2>/dev/null || KEPT="$KEPT $RES/runs"; fi
  if [ -s $M/user ] && {{ has_user || has_group; }}; then if there $L/runs || there $L/bindings; then KEPT="$KEPT user:$RU"
    else [ "$(ids)" = "$(cat $M/user)" ] || no account-changed; rm_user && ! has_user && ! has_group || no user; fi; fi
  mv $M $M.rolled-back-$(date -u +%s%N) || no marker
  [ -z "$KEPT" ] || echo "SLG_NOTE kept as evidence:$KEPT (a new --apply refuses until this is settled)"; echo SLG_ROLLED_BACK;;
*) exit 2;;
esac
"""
assert len(re.findall(r"\b(SUBJECT|COMMIT)\s*=", s)) == 2
Path(out).write_text(s); print("BUNDLE", sha(s.encode()))
