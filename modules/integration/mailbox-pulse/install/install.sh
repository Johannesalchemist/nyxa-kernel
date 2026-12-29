#!/bin/bash
# Installs the pulse as a user service. No root, no change to the mailbox, the runtime or any system unit.
# usage: install.sh apply <binary> <expected sha256> | verify | remove
set -eu
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
N=nyxa-mailbox-pulse
H=${HOME:?}/$N; U=${HOME:?}/.config/systemd/user; S=/opt/nyxa-governed-memory-mcp-dev/experiments/artifact-exchange/status
HERE=$(cd "$(dirname "$0")" && pwd)
case "${1:-}" in
apply)
  [ "$(sha256sum "$2" | cut -d' ' -f1)" = "$3" ] || { echo "ABORT binary hash"; exit 4; }
  [ -r /var/lib/nyxa-agent-mailbox ] || { echo "ABORT store not readable"; exit 4; }
  mkdir -p "$H/bin" "$H/out" "$S" "$U"
  [ -f "$H/owner.json" ] || echo '[]' > "$H/owner.json"
  [ -f "$H/bin/$N" ] && cp -p "$H/bin/$N" "$H/bin/$N.previous"
  install -m 755 "$2" "$H/bin/$N.new" && mv -f "$H/bin/$N.new" "$H/bin/$N"
  install -m 644 "$HERE/$N.service" "$U/$N.service"
  systemctl --user daemon-reload && systemctl --user enable "$N" && systemctl --user restart "$N"
  sleep 2; exec "$HERE/install.sh" verify;;
verify)
  systemctl --user is-active --quiet "$N" || { echo "FAIL not active"; systemctl --user status "$N" --no-pager | tail -5; exit 1; }
  python3 - "$S" <<'P'
import json, sys, datetime as d
for f in ("mailbox-status.json", "knowledge.json", "work.json"):
    v = json.load(open(f"{sys.argv[1]}/{f}")); age = (d.datetime.now(d.timezone.utc) - d.datetime.fromisoformat(v["checked_at"].replace("Z", "+00:00"))).total_seconds()
    if age >= v["stale_after_sec"]: sys.exit(f"FAIL {f} is stale: {age:.0f} s")
    print("OK", f, f"age={age:.0f}s", v.get("by_status", v.get("keys", v.get("running"))))
P
  ;;
remove)   # the unit file stays in place, switched off; nothing is deleted
  systemctl --user disable --now "$N"; echo "DISABLED (files in $H and $S are kept)";;
*) echo "usage: install.sh apply <binary> <sha256> | verify | remove"; exit 2;;
esac
