"""Shared consumer handling for deployment bundles that change the governed runtime: which units count, how each one is proven, and the embedded lifecycle.sh.
usage: shell_block(BUNDLE_ID) -> shell text; the bundle sets RT before it."""
import base64
from pathlib import Path
HERE = Path(__file__).resolve().parent
KNOWN = "nyxa-claude-mcp-bridge.service nyxa-claude-mcp-bridge-bound.service nyxa-governed-memory-mcp.service nyxa-tunnel-client.service nyxa-mailbox-worker.timer"
PROBES = {"nyxa-claude-mcp-bridge.service": "listen", "nyxa-claude-mcp-bridge-bound.service": "listen", "nyxa-governed-memory-mcp.service": "listen",
          "nyxa-tunnel-client.service": "established", "nyxa-mailbox-worker.timer": "worker-timer"}
HOSTS = {"nyxa-tunnel-client.service": ["api.openai.com"]}   # from /opt/tunnel-client/nyxa-readonly.yaml, 2026-12-27; two IPv4 and two IPv6 addresses
# A remote shell, not a consumer. It only matches while somebody's command line names the runtime path, and a restart can cost its sign-in (seen 2026-12-21).
NOT_CONSUMERS = ["desktop-commander-remote.service"]
def shell_block(bundle_id: str) -> str:
    out = (HERE.parent / "order-chain/install/lib_runtime_consumers.sh").read_text()
    out += "SELF=$(sed -n 's#^0::.*/\\([^/]*\\.service\\)$#\\1#p' /proc/self/cgroup)\n"
    # NO existence filter in units(): a missing unit must abort at lc_begin (Codex m-7074afd8 CRITICAL: a silent drop led to "0 units VERIFIED")
    skip = "".join(f" -e {u}" for u in NOT_CONSUMERS)
    out += f"units() {{ local r; r=$(runtime_consumers) || return 1; ( set -o pipefail; printf '%s\\n' {KNOWN} $r | sort -u | grep -vxF -e \"${{SELF:-none}}\"{skip} ); }}\n"
    out += f"BUNDLE_ID={bundle_id}\n" + (HERE / "lifecycle.sh").read_text()
    out += '\nLC_PROBE_DIR="$LC_DIR/probes"; lc__lock || exit $?; install -d -m 0700 "$LC_PROBE_DIR" || exit 7\n'
    put = lambda data, name, mode: f"printf %s {base64.b64encode(data).decode()} | base64 -d | lc_put_probe {name} {mode} || exit 7\n"
    for u, k in PROBES.items(): out += put((HERE / "probes" / f"{k}.probe").read_bytes(), f"{u}.probe", 700)
    for u, h in HOSTS.items(): out += put(("\n".join(h) + "\n").encode(), f"{u}.hosts", 600)
    out += 'gated_stop() { local r; stop_all; r=$?; [ $r = 9 ] && { echo "LC_STOP_AND_RESTART_FAILED: consumers may be down, run --recover-services"; exit 8; }; return $r; }\n'
    return out + f'LC_REQUIRE_PROBES="{" ".join(PROBES)}"\n'
