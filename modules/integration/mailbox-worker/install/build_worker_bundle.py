#!/usr/bin/env python3
"""Mailbox worker install bundle (one passkey). Installs, but does NOT enable: poller code, Codex runner, user nyxa-codex (no groups,
no shell), Codex CLI 0.172.0 via npm (registry integrity), spool dirs with split permissions, runtime data dir for the worker channel,
channel map entry data-codex-worker -> codex (map pinned), systemd units (timer/path left disabled until Codex is authenticated).
usage: build_worker_bundle.py <out.sh>"""
import base64, hashlib, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; SRC = HERE.parent
sha = lambda b: hashlib.sha256(b).hexdigest(); b64 = lambda b: base64.b64encode(b).decode()
OLD_MAP = (json.dumps({"data-tunnel-v2": "ari", "data-claude-epoch-20261106": "claude", "data-claude-bridge-bound": "claude"}, indent=1) + "\n").encode()
NEW_MAP = (json.dumps({"data-tunnel-v2": "ari", "data-claude-epoch-20261106": "claude", "data-claude-bridge-bound": "claude", "data-codex-worker": "codex"}, indent=1) + "\n").encode()
files = {n: (SRC / n).read_bytes() for n in ["workerCore.mjs", "worker.mjs", "runner.mjs"]}
files.update({"package.json": (SRC / "codex-pkg/package.json").read_bytes(), "package-lock.json": (SRC / "codex-pkg/package-lock.json").read_bytes()})
units = {n: (SRC / "systemd" / n).read_bytes() for n in ["nyxa-mailbox-worker.service", "nyxa-mailbox-worker.timer", "nyxa-codex-runner.service", "nyxa-codex-runner.path"]}
unpack = "\n".join(f"  printf %s '{b64(b)}' | base64 -d > $W/{n}; [ \"$(sha256sum $W/{n} | cut -d' ' -f1)\" = \"{sha(b)}\" ] || exit 10" for n, b in {**files, **units}.items())
s = f"""#!/bin/bash
# NYXA mailbox worker (dispatch-v1 / dispatch-v1-codex): install only; activation needs Codex authentication first.
set -u; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; RT=/opt/nyxa-governed-memory-mcp-runtime; APP=/opt/nyxa-mailbox-worker; MAP=/etc/nyxa-agent-channels.json
BK=/var/lib/nyxa-admin/backup-mailbox-worker; SP=/var/lib/nyxa-codex-spool
die() {{ echo "WORKER_ABORT $*"; exit 7; }}
case "${{1:-}}" in
--apply)
  [ -e "$BK" ] && {{ echo WORKER_ALREADY_APPLIED; exit 3; }}
  [ "$(sha256sum $MAP | cut -d' ' -f1)" = "{sha(OLD_MAP)}" ] || {{ echo WORKER_MAP_DRIFT; exit 4; }}
{unpack}
  printf %s '{b64(NEW_MAP)}' | base64 -d > $W/map.json; [ "$(sha256sum $W/map.json | cut -d' ' -f1)" = "{sha(NEW_MAP)}" ] || exit 10
  for f in workerCore.mjs worker.mjs runner.mjs; do node --check $W/$f || exit 5; done
  id nyxa-codex >/dev/null 2>&1 && die "user nyxa-codex already exists (refusing to adopt a foreign account)"
  for d in /var/lib/nyxa-codex /var/lib/nyxa-codex-spool /opt/nyxa-codex $APP; do [ -e "$d" ] && die "$d already exists"; done
  mkdir -m 700 $BK && cp -a $MAP $BK/agent-channels.json || die backup
  useradd --system --home-dir /var/lib/nyxa-codex --no-create-home --shell /usr/sbin/nologin --user-group nyxa-codex || die user
  [ -z "$(id -nG nyxa-codex | tr ' ' '\\n' | grep -vx nyxa-codex)" ] || die "nyxa-codex has extra groups"
  install -d -o nyxa-codex -g nyxa-codex -m 0700 /var/lib/nyxa-codex /var/lib/nyxa-codex/.codex /var/lib/nyxa-codex/work || die codex-home
  printf 'sandbox_mode = "read-only"\\napproval_policy = "never"\\ncli_auth_credentials_store = "file"\\n' > $W/config.toml && install -o nyxa-codex -g nyxa-codex -m 0600 $W/config.toml /var/lib/nyxa-codex/.codex/config.toml || die config
  install -d -o root -g root -m 0755 /opt/nyxa-codex && install -o root -g root -m 0644 $W/package.json $W/package-lock.json /opt/nyxa-codex/ || die "codex pkg"
  (cd /opt/nyxa-codex && npm ci --ignore-scripts --no-audit --no-fund --omit=dev >/dev/null) || die "codex install (npm ci, lockfile integrity)"
  runuser -u nyxa-codex -- /opt/nyxa-codex/node_modules/.bin/codex --version || die "codex binary"
  install -d -o root -g root -m 0755 $SP && install -d -o nyxamcp -g nyxa-codex -m 2750 $SP/jobs && install -d -o nyxa-codex -g nyxamcp -m 2770 $SP/results || die spool
  install -d -o nyxamcp -g nyxamcp -m 0750 $RT/data-codex-worker || die datadir
  install -d -o root -g root -m 0755 $APP && for f in workerCore.mjs worker.mjs runner.mjs; do install -o root -g root -m 0644 $W/$f $APP/$f; done || die app
  for u in nyxa-mailbox-worker.service nyxa-mailbox-worker.timer nyxa-codex-runner.service nyxa-codex-runner.path; do install -o root -g root -m 0644 $W/$u /etc/systemd/system/$u || die "unit $u"; done
  install -o root -g root -m 0644 $W/map.json $MAP || die map
  systemctl daemon-reload || die daemon-reload
  echo "WORKER_INSTALLED (timer/path NOT enabled; codex authenticated: $([ -f /var/lib/nyxa-codex/.codex/auth.json ] && echo yes || echo no))";;
--verify)
  [ "$(sha256sum $MAP | cut -d' ' -f1)" = "{sha(NEW_MAP)}" ] || exit 1
  for f in workerCore.mjs worker.mjs runner.mjs; do [ -f $APP/$f ] || exit 1; done
  [ "$(sha256sum $APP/workerCore.mjs | cut -d' ' -f1)" = "{sha(files['workerCore.mjs'])}" ] || exit 1
  [ "$(stat -c '%U:%G %a' $SP/jobs)" = "nyxamcp:nyxa-codex 2750" ] && [ "$(stat -c '%U:%G %a' $SP/results)" = "nyxa-codex:nyxamcp 2770" ] || exit 1
  [ -z "$(id -nG nyxa-codex | tr ' ' '\\n' | grep -vx nyxa-codex)" ] || exit 1
  runuser -u nyxa-codex -- /opt/nyxa-codex/node_modules/.bin/codex --version >/dev/null || exit 1
  systemctl cat nyxa-mailbox-worker.timer >/dev/null && systemctl cat nyxa-codex-runner.path >/dev/null || exit 1
  echo "WORKER_VERIFIED codex=$(runuser -u nyxa-codex -- /opt/nyxa-codex/node_modules/.bin/codex --version 2>&1 | head -1) timer=$(systemctl is-enabled nyxa-mailbox-worker.timer 2>&1) path=$(systemctl is-enabled nyxa-codex-runner.path 2>&1)";;
--rollback)
  [ -d "$BK" ] || exit 1; systemctl disable --now nyxa-mailbox-worker.timer nyxa-codex-runner.path 2>/dev/null; systemctl stop nyxa-mailbox-worker.service nyxa-codex-runner.service 2>/dev/null
  rm -rf $APP /opt/nyxa-codex
  rm -f /etc/systemd/system/nyxa-mailbox-worker.* /etc/systemd/system/nyxa-codex-runner.*; systemctl daemon-reload
  install -o root -g root -m 0644 $BK/agent-channels.json $MAP; mv $BK $BK.rolled-back-$(date -u +%s); echo WORKER_ROLLED_BACK_data_kept;;
*) exit 2;;
esac
"""
Path(sys.argv[1]).write_text(s); print("BUNDLE", sha(s.encode()))
