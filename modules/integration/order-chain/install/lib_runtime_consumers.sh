# WP5: discover EVERY systemd service that runs code from the runtime dist (by process cmdline or working directory), so a
# runtime bundle restarts all consumers in the same authorised deployment (no second passkey for a forgotten restart).
# usage (root, inside a bundle): RT=/opt/nyxa-governed-memory-mcp-runtime; runtime_consumers   -> one unit per line
runtime_consumers() {
  local p c w P=${PROC:-/proc}; [ -n "${RT:-}" ] || { echo "CONSUMER_DISCOVERY_FAILED RT not set" >&2; return 1; }
  # Codex m-9afa4e91 HIGH: "found nothing" and "could not look" are different answers. Our own process must be visible, otherwise nobody else would be either.
  [ -r "$P/${CONSUMER_SELF_PID:-$$}/cmdline" ] || { echo "CONSUMER_DISCOVERY_FAILED $P not readable" >&2; return 1; }
  ( set -o pipefail
  for p in "$P"/[0-9]*; do
    { c=$(tr '\0' ' ' < "$p/cmdline"); } 2>/dev/null || continue; w=$(readlink "$p/cwd" 2>/dev/null)
    case "$c|$w|" in *"$RT/"*|*"|$RT|"*) sed -n 's#^0::.*/\([^/]*\.service\)$#\1#p' "$p/cgroup" 2>/dev/null;; esac
  done | sort -u )
}
