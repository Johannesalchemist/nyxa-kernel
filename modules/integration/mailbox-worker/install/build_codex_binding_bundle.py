#!/usr/bin/env python3
"""MAILBOX-DRIFT-01 worker bundle, PHASE 1 (PREPARED, NOT INSTALLED; HOLD until its own passkey).
Deploys the runner side of the review binding to /opt/nyxa-mailbox-worker:
  runner.mjs       (replaces 617d0498..., the P0-variant-A scratch runner)   gate before the model starts, model-written confirmation lines stripped, runner line always last,
                                                                            attestation record written to the runner-owned spool (results/bindings), never part of the model output
  reviewBinding.mjs (new)   vectorRun.mjs (new, needed by runner.mjs)
Unchanged and pinned as preconditions: workerCore.mjs, worker.mjs. Units are untouched (the runner unit already binds the whole results spool).
Bytes come from `git show <commit>:path` (replace refs disabled), pinned by sha256. Reuses the pattern of build_codex_runner_scratch_bundle.py (idle check, staged backup, atomic install, rollback).
NOT part of phase 1 (stated, not hidden): the recorder principal nyxa-runrec, /var/lib/nyxa-status-ledger and the verifier side do not exist on the server yet. Creating that user is an identity/rights change = a separate owner decision.
Until phase 2, the attestation record stays in the spool: the runner-side behaviour is enforced, the independent verification is not.
usage: build_codex_binding_bundle.py <git-dir> <commit> <out.sh> [--test-root DIR]"""
import base64, hashlib, os, re, subprocess, sys
from pathlib import Path
repo, commit, out, *rest = sys.argv[1:]
assert re.fullmatch(r"[0-9a-f]{40}", commit)
test_root = rest[rest.index("--test-root") + 1] if "--test-root" in rest else None
git = lambda *a: subprocess.run(["git", "--no-replace-objects", "-C", repo, *a], check=True, capture_output=True, env={**os.environ, "GIT_NO_REPLACE_OBJECTS": "1"}).stdout
assert git("rev-parse", "--verify", f"{commit}^{{commit}}").decode().strip() == commit
SRC = "modules/integration/mailbox-worker"
# every module the runner needs, followed from its own imports (heartbeat.mjs was missing: the live directory has none of them); workerCore.mjs is pinned live, not shipped
NEW, todo = {}, ["runner.mjs"]
while todo:
    n = todo.pop(0)
    if n in NEW or n == "workerCore.mjs": continue
    NEW[n] = git("show", f"{commit}:{SRC}/{n}"); todo += re.findall(r'from "\./([\w.-]+\.mjs)"', NEW[n].decode())
ADD = [n[:-4] for n in NEW if n != "runner.mjs"]; assert {"reviewBinding", "vectorRun"} <= set(ADD)
H = {n: hashlib.sha256(b).hexdigest() for n, b in NEW.items()}
assert b"finalizeResult" in NEW["runner.mjs"] and b"bindingRecord" in NEW["reviewBinding.mjs"], "commit does not carry the review-binding runner"
LIVE = {"runner.mjs": "617d0498140fcb264ea5c2c561a24051952051c044b8aabd1cb744ea9821fcca", "workerCore.mjs": "0240fd174dcb7f596d411b97dfd1b1804be09bd2095b4f3ae9aed145b4d36384", "worker.mjs": "b7fd78b79f1c14bb4f2560b9d046d3073889a05f7969b9d25777de4c98b69517"}
if test_root:   # test variant: whatever the test placed at the pinned live files is pinned instead; no systemd, no foreign owners
    for k in LIVE: LIVE[k] = hashlib.sha256((Path(test_root) / "opt/nyxa-mailbox-worker" / k).read_bytes()).hexdigest()
P = (lambda p: f"{test_root}{p}") if test_root else (lambda p: p)
D, SPOOL, BK = P("/opt/nyxa-mailbox-worker"), P("/var/lib/nyxa-codex-spool/results/bindings"), P(f"/var/lib/nyxa-admin/backup-codex-binding-{commit[:7]}")
own = "root:root" if test_root else "nyxa-codex:nyxa-codex"
idle = "true" if test_root else '[ "$(systemctl show -p ActiveState --value $U 2>/dev/null)" = inactive ] && J=$(systemctl list-jobs --no-legend --plain 2>/dev/null) && [ -z "$(printf \'%s\' "$J" | grep nyxa-codex)" ]'
ptmp = "true" if test_root else '[ "$(systemctl show -p PrivateTmp --value $U 2>/dev/null)" = yes ]'
TIMER = git("show", f"{commit}:{SRC}/systemd/nyxa-codex-runner.timer"); TH = hashlib.sha256(TIMER).hexdigest(); TF = P("/etc/systemd/system/nyxa-codex-runner.timer")
sc = '${CXB_TEST_SC:-:} "$@"' if test_root else 'systemctl "$@"'   # test variant: no systemd
timer_on = "true" if test_root else '[ "$(systemctl is-active nyxa-codex-runner.timer 2>/dev/null)" = active ] && [ "$(systemctl is-enabled nyxa-codex-runner.timer 2>/dev/null)" = enabled ]'
timer_off = "true" if test_root else '[ "$(systemctl show -p ActiveState --value nyxa-codex-runner.timer 2>/dev/null)" = inactive ]'
pins = "\n".join(f'  [ "$(sha256sum $D/{k} | cut -d" " -f1)" = "{v}" ] || {{ echo "CXB_INPUT_DRIFT {k}"; exit 4; }}' for k, v in LIVE.items())
payload = "\n".join(f"  printf %s '{base64.b64encode(b).decode()}' | base64 -d > $W/{n}; [ \"$(sha256sum $W/{n} | cut -d' ' -f1)\" = \"{H[n]}\" ] || exit 10" for n, b in NEW.items())
s = f"""#!/bin/bash
# NYXA-DEPLOY-IDENTITY v1
readonly SUBJECT=CODEX-BINDING COMMIT={commit}
# MAILBOX-DRIFT-01 worker bundle phase 1: review binding in the Codex runner. Touches only {D}/{{runner,reviewBinding,vectorRun}}.mjs and the runner-owned spool dir {SPOOL}.
set -u; export LC_ALL=C
D={D}; SPOOL={SPOOL}; BK={BK}; U=nyxa-codex-runner.service; OWN={own}
idle() {{ {idle}; }}
sc() {{ {sc}; }}
TF={TF}; WANTS={P("/etc/systemd/system/timers.target.wants/nyxa-codex-runner.timer")}   # Codex m-153c937a: one job per activation needs a trigger that does not depend on a change in the spool
want() {{ case "$1" in {" ".join(f"{n[:-4]}) echo {h};;" for n, h in H.items())} esac; }}
case "${{1:-}}" in
--apply)
  [ -e $BK ] && {{ echo CXB_ALREADY_APPLIED_OR_BACKUP_PRESENT; exit 3; }}
{pins}
  for f in {" ".join(ADD)}; do [ ! -e $D/$f.mjs ] || {{ echo CXB_INPUT_DRIFT new-files-already-present; exit 4; }}; done
  for f in $TF $TF.cxb-new; do [ ! -e $f ] && [ ! -L $f ] || {{ echo "CXB_INPUT_DRIFT already-present $f"; exit 4; }}; done   # also the temporary name: a foreign file is never overwritten (Codex m-01db2a59)
  idle || {{ echo CXB_ABORT runner-not-idle; exit 7; }}
  {ptmp} || {{ echo CXB_ABORT unit-without-PrivateTmp; exit 7; }}   # the runner relies on it for removing the scratch
  W=$(mktemp -d) && [ -n "$W" ] && [ -d "$W" ] || {{ echo CXB_ABORT no-work-directory; exit 7; }}; trap 'rm -rf "$W"' EXIT
{payload}
  printf %s '{base64.b64encode(TIMER).decode()}' | base64 -d > $W/timer; [ "$(sha256sum $W/timer | cut -d' ' -f1)" = "{TH}" ] || exit 10
  for f in runner {" ".join(ADD)}; do node --check $W/$f.mjs || exit 5; done
  cp $D/workerCore.mjs $W/workerCore.mjs   # the smoke test imports reviewBinding next to the (pinned, unchanged) live workerCore
  node --input-type=module -e 'const b = await import(process.argv[2]); const r = await import(process.argv[3]); const g = b.snapshotGate("commit: " + "a".repeat(40) + "\\nsnapshot_files_sha256: " + "b".repeat(64), {{commit: "a".repeat(40), files_sha256: "b".repeat(64)}}); if (g.status !== "MATCH" || typeof b.finalizeResult !== "function" || typeof b.stripModelConfirmations !== "function" || typeof r.codexArgs !== "function") process.exit(1);' x "file://$W/reviewBinding.mjs" "file://$W/runner.mjs" || {{ echo CXB_ABORT smoke; exit 5; }}
  rm -rf $BK.staging; mkdir -m 700 $BK.staging && cp -a $D/runner.mjs $BK.staging/runner.mjs && cmp -s $D/runner.mjs $BK.staging/runner.mjs && (cd $BK.staging && sha256sum runner.mjs > manifest) && mv -T $BK.staging $BK || {{ echo CXB_ABORT backup; exit 7; }}
  for f in {" ".join(ADD)} runner; do install -o root -g root -m 0644 $W/$f.mjs $D/$f.mjs.new && mv -f $D/$f.mjs.new $D/$f.mjs || {{ echo CXB_ABORT install-$f; exit 7; }}; done   # runner last: it needs the others
  install -d -o ${{OWN%%:*}} -g ${{OWN##*:}} -m 0750 $SPOOL || {{ echo CXB_ABORT spool-dir; exit 7; }}
  install -o root -g root -m 0644 $W/timer $TF.cxb-new && sync $TF.cxb-new && mv -f $TF.cxb-new $TF && sc daemon-reload && sc enable --now nyxa-codex-runner.timer || {{ echo CXB_ABORT timer; exit 7; }}
  echo CXB_APPLIED;;
--verify)
  for f in runner {" ".join(ADD)}; do [ "$(sha256sum $D/$f.mjs | cut -d' ' -f1)" = "$(want $f)" ] || {{ echo "CXB_VERIFY_FAIL hash $f"; exit 1; }}; done
  [ "$(sha256sum $D/workerCore.mjs | cut -d' ' -f1)" = "{LIVE['workerCore.mjs']}" ] && [ "$(sha256sum $D/worker.mjs | cut -d' ' -f1)" = "{LIVE['worker.mjs']}" ] || {{ echo CXB_VERIFY_FAIL pinned-files-changed; exit 1; }}
  node --input-type=module -e 'const r = await import(process.argv[2]); if (typeof r.codexArgs !== "function") process.exit(1);' x "file://$D/runner.mjs" || {{ echo CXB_VERIFY_FAIL import; exit 1; }}
  [ "$(sha256sum $TF 2>/dev/null | cut -d' ' -f1)" = "{TH}" ] && {timer_on} || {{ echo CXB_VERIFY_FAIL timer; exit 1; }}
  [ -d $SPOOL ] && case "$(stat -c %a $SPOOL)" in 750|2750) true;; *) false;; esac || {{ echo CXB_VERIFY_FAIL spool; exit 1; }}   # 2750: setgid inherited from the results directory
  [ -d $BK ] || {{ echo CXB_VERIFY_FAIL no-backup; exit 1; }}
  echo "CXB_VERIFIED runner sha256={H['runner.mjs']}";;
--rollback)
  [ -d $BK ] || {{ echo CXB_NOTHING_TO_ROLL_BACK; exit 0; }}
  (cd $BK && sha256sum -c --quiet manifest) || {{ echo CXB_ROLLBACK_REFUSED_backup_corrupt; exit 1; }}
  # Codex m-3bb3e804: every step of removing the timer can be repeated; the reload always runs, also when the file is already gone
  rm -f $TF.cxb-new && [ ! -e $TF.cxb-new ] && [ ! -L $TF.cxb-new ] || {{ echo CXB_ROLLBACK_INCOMPLETE timer-temporary-file; exit 1; }}
  if [ -e $TF ] || [ -L $TF ]; then
    [ ! -L $TF ] && [ "$(sha256sum $TF | cut -d' ' -f1)" = "{TH}" ] || {{ echo CXB_ROLLBACK_INCOMPLETE timer-modified; exit 1; }}
    sc disable --now nyxa-codex-runner.timer && {timer_off} && [ ! -L $WANTS ] || {{ echo CXB_ROLLBACK_INCOMPLETE timer-not-switched-off; exit 1; }}   # file kept: the next rollback tries again
    rm -f $TF && [ ! -e $TF ] || {{ echo CXB_ROLLBACK_INCOMPLETE timer-file; exit 1; }}; fi
  sc daemon-reload && [ ! -L $WANTS ] || {{ echo CXB_ROLLBACK_INCOMPLETE daemon-reload; exit 1; }}
  idle || {{ echo CXB_ROLLBACK_NOT_IDLE_backup_kept; exit 1; }}
  install -o root -g root -m 0644 $BK/runner.mjs $D/runner.mjs.new && mv -f $D/runner.mjs.new $D/runner.mjs && cmp -s $BK/runner.mjs $D/runner.mjs || {{ echo CXB_ROLLBACK_INCOMPLETE_backup_kept; exit 1; }}
  for f in {" ".join(ADD)}; do [ ! -e $D/$f.mjs ] || [ "$(sha256sum $D/$f.mjs | cut -d' ' -f1)" = "$(want $f)" ] && rm -f $D/$f.mjs || {{ echo CXB_ROLLBACK_INCOMPLETE $f-modified; exit 1; }}; done
  rmdir $SPOOL 2>/dev/null; [ ! -e $SPOOL ] || echo "CXB_NOTE spool dir kept (not empty: attestation records are evidence, never deleted)"
  mv $BK $BK.rolled-back-$(date -u +%s); echo CXB_ROLLED_BACK;;
*) exit 2;;
esac
"""
assert len(re.findall(r"\b(SUBJECT|COMMIT)\s*=", s)) == 2
Path(out).write_text(s); print("BUNDLE", hashlib.sha256(s.encode()).hexdigest(), "RUNNER", H["runner.mjs"], "BINDING", H["reviewBinding.mjs"], "VECTORRUN", H["vectorRun.mjs"])
