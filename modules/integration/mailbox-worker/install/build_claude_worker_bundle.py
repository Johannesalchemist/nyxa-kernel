#!/usr/bin/env python3
"""Claude worker install bundle (P0.2, one passkey). Installs, does NOT enable: Claude poller (shadow by default), read-only Claude
runner, user nyxa-claude (no groups, no shell), Claude Code 2.1.319 via npm ci (lockfile integrity, no scripts), spool with split
permissions, runtime data dir data-claude-worker, channel map entry data-claude-worker -> claude (map pinned), systemd units.
Timer/path stay disabled: runner login (claude setup-token as nyxa-claude) is a separate human step; then enable, shadow first.
Workercore update is backward compatible for Codex (defaults principal codex/actor codex-worker; same tests green).
usage: build_claude_worker_bundle.py <out.sh>"""
import base64, hashlib, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; SRC = HERE.parent
sha = lambda b: hashlib.sha256(b).hexdigest(); b64 = lambda b: base64.b64encode(b).decode()
BASE = {"data-tunnel-v2": "ari", "data-claude-epoch-20261106": "claude", "data-claude-bridge-bound": "claude", "data-codex-worker": "codex"}
OLD_MAP = (json.dumps(BASE, indent=1) + "\n").encode(); NEW_MAP = (json.dumps({**BASE, "data-claude-worker": "claude"}, indent=1) + "\n").encode()
APPF = ["workerCore.mjs", "worker-claude.mjs", "runner-claude.mjs", "runner.mjs"]
files = {n: (SRC / n).read_bytes() for n in APPF}
files.update({"package.json": (SRC / "claude-pkg/package.json").read_bytes(), "package-lock.json": (SRC / "claude-pkg/package-lock.json").read_bytes()})
UNITS = ["nyxa-claude-worker.service", "nyxa-claude-worker.timer", "nyxa-claude-runner.service", "nyxa-claude-runner.path"]
units = {n: (SRC / "systemd" / n).read_bytes() for n in UNITS}
unpack = "\n".join(f"  printf %s '{b64(b)}' | base64 -d > $W/{n}; [ \"$(sha256sum $W/{n} | cut -d' ' -f1)\" = \"{sha(b)}\" ] || exit 10" for n, b in {**files, **units}.items())
APPS = " ".join(APPF); UNS = " ".join(UNITS)
s = f"""#!/bin/bash
# NYXA Claude mailbox worker (P0.2 2026-12-08): install only, shadow default; activation after runner login.
set -u; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; RT=/opt/nyxa-governed-memory-mcp-runtime; APP=/opt/nyxa-mailbox-worker; MAP=/etc/nyxa-agent-channels.json
BK=/var/lib/nyxa-admin/backup-claude-worker; SP=/var/lib/nyxa-claude-spool; H=/var/lib/nyxa-claude; PKG=/opt/nyxa-claude-runner
die() {{ echo "CLWORKER_ABORT $*"; exit 7; }}
case "${{1:-}}" in
--apply)
  [ -e "$BK" ] && {{ echo CLWORKER_ALREADY_APPLIED; exit 3; }}
  [ "$(sha256sum $MAP | cut -d' ' -f1)" = "{sha(OLD_MAP)}" ] || {{ echo CLWORKER_MAP_DRIFT; exit 4; }}
  [ -d $APP ] || die "codex worker app dir missing"
  [ "$(sha256sum $APP/workerCore.mjs | cut -d' ' -f1)" = "85d41785ac33763c2f86e6c5c3b706f428117f620a6dccc24782f5a3857173df" ] || {{ echo CLWORKER_CORE_DRIFT; exit 4; }}
{unpack}
  printf %s '{b64(NEW_MAP)}' | base64 -d > $W/map.json; [ "$(sha256sum $W/map.json | cut -d' ' -f1)" = "{sha(NEW_MAP)}" ] || exit 10
  for f in {APPS}; do node --check $W/$f || exit 5; done
  if id nyxa-claude >/dev/null 2>&1; then  # only re-adopt the account an earlier run of THIS bundle created
    E=$(getent passwd nyxa-claude); [ "$(echo "$E" | cut -d: -f6,7)" = "$H:/usr/sbin/nologin" ] && [ "$(echo "$E" | cut -d: -f3)" -lt 1000 ] || die "user nyxa-claude exists with foreign home/shell/uid (refusing to adopt)"
  fi
  [ -e $H ] && [ "$(stat -c %U $H)" != nyxa-claude ] && die "$H foreign owner"
  for d in $SP $PKG $APP/worker-claude.mjs $APP/runner-claude.mjs; do [ -e "$d" ] && die "$d already exists"; done
  mkdir -m 700 $BK && cp -a $MAP $BK/agent-channels.json && cp -a $APP/workerCore.mjs $BK/workerCore.mjs || die backup
  [ "$(uname -m)" = x86_64 ] && ldd --version 2>&1 | grep -qi glibc || die "platform not linux-x64 glibc"
  id nyxa-claude >/dev/null 2>&1 || useradd --system --home-dir $H --no-create-home --shell /usr/sbin/nologin --user-group nyxa-claude || die user
  [ -z "$(id -nG nyxa-claude | tr ' ' '\\n' | grep -vx nyxa-claude)" ] || die "nyxa-claude has extra groups"
  install -d -o nyxa-claude -g nyxa-claude -m 0700 $H $H/.claude $H/work || die home
  install -d -o root -g root -m 0755 $PKG && install -o root -g root -m 0644 $W/package.json $W/package-lock.json $PKG/ || die pkg
  (cd $PKG && npm ci --ignore-scripts --no-audit --no-fund --omit=dev >/dev/null) || die "claude install (npm ci, lockfile integrity)"
  runuser -u nyxa-claude -- env HOME=$H $PKG/node_modules/@anthropic-ai/claude-code-linux-x64/claude --version || die "claude binary"
  install -d -o root -g root -m 0755 $SP && install -d -o nyxamcp -g nyxa-claude -m 2750 $SP/jobs && install -d -o nyxa-claude -g nyxamcp -m 2770 $SP/results || die spool
  install -d -o nyxamcp -g nyxamcp -m 0750 $RT/data-claude-worker || die datadir
  for f in {APPS}; do install -o root -g root -m 0644 $W/$f $APP/$f; done || die app
  for u in {UNS}; do install -o root -g root -m 0644 $W/$u /etc/systemd/system/$u || die "unit $u"; done
  install -o root -g root -m 0644 $W/map.json $MAP || die map
  systemctl daemon-reload || die daemon-reload
  echo "CLWORKER_INSTALLED shadow=default timer/path NOT enabled; runner logged in: $([ -s $H/.claude/.credentials.json ] && echo yes || echo no)";;
--verify)
  [ "$(sha256sum $MAP | cut -d' ' -f1)" = "{sha(NEW_MAP)}" ] || exit 1
{chr(10).join(f'  [ "$(sha256sum $APP/{n} | cut -d" " -f1)" = "{sha(files[n])}" ] || exit 1' for n in APPF)}
  [ "$(stat -c '%U:%G %a' $SP/jobs)" = "nyxamcp:nyxa-claude 2750" ] && [ "$(stat -c '%U:%G %a' $SP/results)" = "nyxa-claude:nyxamcp 2770" ] || exit 1
  [ -z "$(id -nG nyxa-claude | tr ' ' '\\n' | grep -vx nyxa-claude)" ] || exit 1
  runuser -u nyxa-claude -- env HOME=$H $PKG/node_modules/@anthropic-ai/claude-code-linux-x64/claude --version >/dev/null || exit 1
  systemctl cat nyxa-claude-worker.timer >/dev/null && systemctl cat nyxa-claude-runner.path >/dev/null || exit 1
  [ "$(systemctl is-active nyxa-mailbox-worker.timer)" = active ] || exit 1
  echo "CLWORKER_VERIFIED claude=$(runuser -u nyxa-claude -- env HOME=$H $PKG/node_modules/@anthropic-ai/claude-code-linux-x64/claude --version 2>&1 | head -1) timer=$(systemctl is-enabled nyxa-claude-worker.timer 2>&1) path=$(systemctl is-enabled nyxa-claude-runner.path 2>&1)";;
--rollback)
  [ -d "$BK" ] || {{ echo CLWORKER_NOTHING_TO_ROLL_BACK; exit 0; }}; systemctl disable --now nyxa-claude-worker.timer nyxa-claude-runner.path 2>/dev/null; systemctl stop nyxa-claude-worker.service nyxa-claude-runner.service 2>/dev/null
  rm -rf $PKG $APP/worker-claude.mjs $APP/runner-claude.mjs; install -o root -g root -m 0644 $BK/workerCore.mjs $APP/workerCore.mjs
  rm -f /etc/systemd/system/nyxa-claude-worker.* /etc/systemd/system/nyxa-claude-runner.*; systemctl daemon-reload
  install -o root -g root -m 0644 $BK/agent-channels.json $MAP; mv $BK $BK.rolled-back-$(date -u +%s); echo CLWORKER_ROLLED_BACK_user_and_data_kept;;
*) exit 2;;
esac
"""
Path(sys.argv[1]).write_text(s); print("BUNDLE", sha(s.encode()))
