#!/usr/bin/env python3
"""Frame families increment 1 install bundle (one passkey): families.mjs + anchored patches of 6 files (each input hash-pinned),
NO registry file yet (behaviour-preserving: default family = today's). Restarts runtime consumers; checked rollback of all files.
usage: build_families_bundle.py <out.sh>"""
import base64, hashlib, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sha = lambda b: hashlib.sha256(b).hexdigest(); b64 = lambda b: base64.b64encode(b).decode()
A = "/opt/nyxa-governed-memory-mcp-runtime/authority"
FILES = [("delegationPolicy", f"{A}/delegationPolicy.mjs", "0f5cc8c8e2b92fc43038ecd3259363ec631eed3b8a81f72cfca067b00f1a49ea"),
         ("delegationV2", f"{A}/delegationV2.mjs", "3b8c5b48c448b6ed48768595dad50f5e26fba2f2c9a3db476b3d2a91a6e35f21"),
         ("lifecycle", f"{A}/lifecycle.mjs", "7e0b2c82f5798a69b7e94e7f70c721fe792d3d12bd1214cb9e3c171dd2b0f899"),
         ("server", "/opt/nyxa-governed-memory-mcp-runtime/dist/server.js", "894a0ec336340d99c30b7f3642e0777aececb2acfc1e3ddae1222b3090f9c504"),
         ("framePublisher", "/opt/nyxa-authority-v1/framePublisher.py", "d5af820de6ed1416bc182256dd58264f8b00f31fafdba707b1e17481e926ec7b"),
         ("publishWorker", "/opt/nyxa-authority-v1/publish_worker.py", "77a521ea973c1993000adbfda833fa607db61a9ff3d7aeeaad9b07bfcd2f9015")]
patcher = (HERE / "patch_families.py").read_bytes(); fam = (HERE / "families.mjs").read_bytes()
lib = (ROOT / "integration/order-chain/install/lib_runtime_consumers.sh").read_text()
KNOWN = "nyxa-claude-mcp-bridge-bound.service nyxa-governed-memory-mcp.service nyxa-claude-mcp-bridge.service nyxa-tunnel-client.service"
patch_lines = "\n".join(f'  python3 -I $W/p.py {k} {p} $W/out/{k} {pin} >> $W/hashes || {{ echo FAM_INPUT_DRIFT {k}; exit 4; }}' for k, p, pin in FILES)
backup_lines = "\n".join(f'  cp -a {p} $BK/{k} || die backup' for k, p, _ in FILES)
install_lines = "\n".join(f'  install -o "$(stat -c %U {p})" -g "$(stat -c %G {p})" -m "$(stat -c %a {p})" $W/out/{k} {p} || {{ restore; die "install {k} (restored)"; }}' for k, p, _ in FILES)
restore_lines = " && ".join(f'install -o "$(stat -c %U $BK/{k})" -g "$(stat -c %G $BK/{k})" -m "$(stat -c %a $BK/{k})" $BK/{k} {p}' for k, p, _ in FILES)
verify_lines = " && ".join(f'[ "$(sha256sum {p} | cut -d" " -f1)" = "$(awk \'$1=="{k}"{{print $2}}\' $BK/expected-hashes)" ]' for k, p, _ in FILES)
s = f"""#!/bin/bash
# Frame families increment 1 (data-driven frame-v2; no registry file yet = behaviour unchanged). Reversible.
set -u; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; BK=/var/lib/nyxa-admin/backup-frame-families-1; FAM={A}/families.mjs
die() {{ echo "FAM_ABORT $*"; exit 7; }}
{lib}
SELF=$(sed -n 's#^0::.*/\\([^/]*\\.service\\)$#\\1#p' /proc/self/cgroup)
units() {{ {{ printf '%s\\n' {KNOWN}; runtime_consumers; }} | sort -u | grep -vx -- "${{SELF:-none}}" | while read -r u; do systemctl cat "$u" >/dev/null 2>&1 && echo "$u"; done; }}
restart_all() {{ U=$(units | tr '\\n' ' '); echo "RESTART $U"; systemctl restart $U || return 1; sleep 5; for u in $U; do systemctl is-active --quiet $u || {{ echo "DOWN $u"; return 1; }}; done; }}
restore() {{ {restore_lines} && rm -f $FAM && restart_all; }}
case "${{1:-}}" in
--apply)
  [ -e "$BK" ] && {{ echo FAM_ALREADY_APPLIED; exit 3; }}
  [ -e /opt/nyxa-authority-v1/families.json ] && {{ echo FAM_REGISTRY_PRESENT_UNEXPECTED; exit 4; }}
  printf %s '{b64(patcher)}' | base64 -d > $W/p.py; [ "$(sha256sum $W/p.py | cut -d' ' -f1)" = "{sha(patcher)}" ] || exit 10
  printf %s '{b64(fam)}' | base64 -d > $W/families.mjs; [ "$(sha256sum $W/families.mjs | cut -d' ' -f1)" = "{sha(fam)}" ] || exit 10
  mkdir -p $W/out
{patch_lines}
  cp $W/families.mjs $W/out/families.mjs
  for f in delegationPolicy delegationV2 lifecycle server; do cp $W/out/$f $W/chk-$f.mjs; done   # ESM syntax check needs .mjs
  for f in delegationPolicy delegationV2 lifecycle server; do node --check $W/chk-$f.mjs || exit 5; done
  cp $W/out/framePublisher $W/fp.py && cp $W/out/publishWorker $W/pw.py && python3 -m py_compile $W/fp.py $W/pw.py || exit 5
  [ ! -e $FAM ] || {{ echo FAM_MODULE_PRESENT_UNEXPECTED; exit 4; }}
  mkdir -m 700 $BK && cp $W/hashes $BK/expected-hashes || die backup
{backup_lines}
  install -o "$(stat -c %U {A}/delegationPolicy.mjs)" -g "$(stat -c %G {A}/delegationPolicy.mjs)" -m 0644 $W/families.mjs $FAM || {{ restore; die "install families (restored)"; }}
{install_lines}
  restart_all || {{ echo FAM_ROLLING_BACK; if restore; then mv $BK $BK.auto-rolled-back-$(date -u +%s); exit 6; else echo FAM_ROLLBACK_FAILED; exit 8; fi; }}
  echo FAM_APPLIED;;
--verify)
  {verify_lines} && [ "$(sha256sum $FAM | cut -d' ' -f1)" = "{sha(fam)}" ] || exit 1
  node -e 'import("{A}/families.mjs").then(m=>process.exit(m.frameAllowed("nyxa-dev-frame-v2-governed-dev-regular-claude")&&!m.frameAllowed("nyxa-dev-frame-v2-nyxa-diag-regular-claude")?0:1))' || exit 1
  for u in $(units); do systemctl is-active --quiet $u || exit 1; done; echo FAM_VERIFIED;;
--rollback) [ -d "$BK" ] || exit 1; if restore; then mv $BK $BK.rolled-back-$(date -u +%s); echo FAM_ROLLED_BACK; else echo FAM_ROLLBACK_FAILED; exit 8; fi;;
*) exit 2;;
esac
"""
Path(sys.argv[1]).write_text(s); print("BUNDLE", sha(s.encode()))
