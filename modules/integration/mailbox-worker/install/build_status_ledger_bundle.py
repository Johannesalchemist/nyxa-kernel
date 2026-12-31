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
sc() {{ ${{SLG_TEST_SC:-:}} "$@"; }}
owner() {{ :; }}
path_on() {{ true; }}
path_off() {{ true; }}
analyze() {{ true; }}"""
else:
    acct = """has_user() { getent passwd $RU >/dev/null; }
has_group() { getent group $RU >/dev/null; }
mk_user() { useradd --system --user-group --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin $RU; }
rm_user() { userdel $RU && { ! has_group || groupdel $RU; }; }
sc() { systemctl "$@"; }
owner() { chown "$1" "$2"; }
path_on() { [ "$(systemctl is-active nyxa-run-recorder.path 2>/dev/null)" = active ] && [ "$(systemctl is-enabled nyxa-run-recorder.path 2>/dev/null)" = enabled ]; }
path_off() { [ "$(systemctl show -p ActiveState --value nyxa-run-recorder.path 2>/dev/null)" = inactive ] && [ "$(systemctl show -p ActiveState --value nyxa-run-recorder.service 2>/dev/null)" != active ]; }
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
{acct}
want() {{ case "$1" in $REC) echo {sha(B['rec'])};; $SVC) echo {sha(B['svc'])};; $PTH) echo {sha(B['pth'])};; esac; }}
case "${{1:-}}" in
--apply)
  there $M && {{ echo SLG_ALREADY_APPLIED_OR_ROLLBACK_PENDING; exit 3; }}
{pins}
  has_user || has_group && die "account-already-present $RU" 4
  for f in $REC $SVC $PTH $L $RES/runs; do there $f && die "already-present $f" 4; done
  [ -d $RES/bindings ] && [ ! -L $RES/bindings ] || die "spool-without-bindings (a14 not installed)" 4
  W=$(mktemp -d) && [ -n "$W" ] && [ -d "$W" ] || die no-work-directory 7; trap 'rm -rf "$W"' EXIT
{get}
  mkdir $W/app && cp $W/rec $W/app/runRecorder.mjs && cp $D/reviewBinding.mjs $D/workerCore.mjs $W/app/ || die work-copy 7
  node --input-type=module -e 'const r = await import(process.argv[2]); if (typeof r.missingDirs !== "function" || typeof r.ingestBindings !== "function") process.exit(1);' x "file://$W/app/runRecorder.mjs" || die recorder-does-not-load 5
  # the marker comes first: from here on every abort can be rolled back
  mkdir -m 700 $M || die marker 7
  mk_user && has_user || die user 7
  install -d -m 0755 $L $L/vectors $L/runs $L/bindings && owner $RU:$RU $L/runs && owner $RU:$RU $L/bindings || die directories 7
  install -d -m 0750 $RES/runs && owner nyxa-codex:nyxa-codex $RES/runs && chmod 0750 $RES/runs || die spool 7
  install -m 0644 $W/rec $REC && install -m 0644 $W/svc $SVC && install -m 0644 $W/pth $PTH || die files 7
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
  for f in $REC $SVC $PTH; do there $f || continue; [ ! -L $f ] && [ "$(h $f)" = "$(want $f)" ] || {{ echo "SLG_ROLLBACK_INCOMPLETE modified $f"; exit 1; }}; done
  if there $PTH; then sc disable --now nyxa-run-recorder.path && path_off || {{ echo SLG_ROLLBACK_INCOMPLETE path-unit-not-off; exit 1; }}; fi
  rm -f $PTH $SVC $REC; for f in $PTH $SVC $REC; do there $f && {{ echo "SLG_ROLLBACK_INCOMPLETE $f"; exit 1; }}; done
  sc daemon-reload || {{ echo SLG_ROLLBACK_INCOMPLETE daemon-reload; exit 1; }}
  # rmdir only: a directory with content is evidence and stays
  KEPT=; for d in $L/runs $L/bindings $L/vectors $L $RES/runs; do there $d || continue; rmdir $d 2>/dev/null || KEPT="$KEPT $d"; done
  if has_user; then if there $L/runs || there $L/bindings; then KEPT="$KEPT user:$RU"; else rm_user && ! has_user || {{ echo SLG_ROLLBACK_INCOMPLETE user; exit 1; }}; fi; fi
  rm -f $M/complete; rmdir $M || {{ echo SLG_ROLLBACK_INCOMPLETE marker; exit 1; }}
  [ -z "$KEPT" ] || echo "SLG_NOTE kept as evidence:$KEPT (a new --apply refuses until this is settled)"; echo SLG_ROLLED_BACK;;
*) exit 2;;
esac
"""
assert len(re.findall(r"\b(SUBJECT|COMMIT)\s*=", s)) == 2
Path(out).write_text(s); print("BUNDLE", sha(s.encode()))
