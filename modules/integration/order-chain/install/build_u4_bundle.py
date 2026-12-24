#!/usr/bin/env python3
"""u4 (OWNER DECISION): let the two Claude MCP bridges pass OPENROUTER_API_KEY to their runtime child so that the governed
nyxa_newsroom_consult (NYXA's own model route; gamma-governed, provenance-checked) works on the Claude route too.
Today only the governed-memory service and the ChatGPT tunnel load /etc/nyxa/openrouter.env; the bridges' childEnv() is a
strict allow-list. This adds exactly one variable to that allow-list and an EnvironmentFile drop-in. Run ON SERVER B as jo
(reads live hashes, never the key). Reversible.
usage: build_u4_bundle.py <out.sh>"""
import hashlib, sys
from pathlib import Path
B = "/opt/nyxa-claude-mcp-bridge"; FILES = ["bridge.cjs", "bridge-actor-bound.cjs"]
OLD = "  if (CHILD_CONNECTOR_CONFIG) env.NYXA_CONNECTOR_CONFIG = CHILD_CONNECTOR_CONFIG;\n"
NEW = OLD + "  if (process.env.OPENROUTER_API_KEY) env.OPENROUTER_API_KEY = process.env.OPENROUTER_API_KEY; // u4: governed newsroom model route\n"
sha = lambda b: hashlib.sha256(b).hexdigest()
pins, outs = {}, {}
for f in FILES:
    t = Path(B, f).read_text()
    if t.count(OLD) != 1: raise SystemExit(f"U4_ANCHOR {f}")
    pins[f] = sha(t.encode()); outs[f] = sha(t.replace(OLD, NEW).encode())
UNITS = {"bridge.cjs": "nyxa-claude-mcp-bridge.service", "bridge-actor-bound.cjs": "nyxa-claude-mcp-bridge-bound.service"}
lines = []
for f in FILES:
    lines.append(f'  [ "$(sha256sum {B}/{f} | cut -d" " -f1)" = "{pins[f]}" ] || {{ echo U4_DRIFT {f}; exit 4; }}')
s = f"""#!/bin/bash
# u4 OWNER DECISION: Claude bridges pass OPENROUTER_API_KEY to their runtime child (governed nyxa_newsroom_consult). Reversible.
set -u; BK=/var/lib/nyxa-admin/backup-u4-openrouter
OLD='{OLD.rstrip(chr(10))}'
NEW='  if (process.env.OPENROUTER_API_KEY) env.OPENROUTER_API_KEY = process.env.OPENROUTER_API_KEY; // u4: governed newsroom model route'
restart() {{ systemctl daemon-reload; systemctl restart {' '.join(UNITS.values())}; sleep 5; for u in {' '.join(UNITS.values())}; do systemctl is-active --quiet $u || return 1; done; }}
case "${{1:-}}" in
--apply)
  [ -e "$BK" ] && {{ echo U4_ALREADY_APPLIED; exit 3; }}; [ -r /etc/nyxa/openrouter.env ] || {{ echo U4_NO_ENVFILE; exit 4; }}
{chr(10).join(lines)}
  mkdir -m 700 $BK
  for f in {' '.join(FILES)}; do cp -a {B}/$f $BK/$f; python3 -I -c 'import sys;p,o,n=sys.argv[1:4];t=open(p).read();assert t.count(o+"\\n")==1;open(p,"w").write(t.replace(o+"\\n",o+"\\n"+n+"\\n",1))' {B}/$f "$OLD" "$NEW"; node --check {B}/$f || {{ cp -a $BK/$f {B}/$f; echo U4_SYNTAX; exit 5; }}; done
  [ "$(sha256sum {B}/bridge.cjs | cut -d' ' -f1)" = "{outs['bridge.cjs']}" ] && [ "$(sha256sum {B}/bridge-actor-bound.cjs | cut -d' ' -f1)" = "{outs['bridge-actor-bound.cjs']}" ] || {{ for f in {' '.join(FILES)}; do cp -a $BK/$f {B}/$f; done; echo U4_OUTPUT_MISMATCH; exit 5; }}
  for u in {' '.join(UNITS.values())}; do mkdir -p /etc/systemd/system/$u.d; printf '[Service]\\nEnvironmentFile=/etc/nyxa/openrouter.env\\n' > /etc/systemd/system/$u.d/85-u4-openrouter.conf; done
  restart || {{ for f in {' '.join(FILES)}; do cp -a $BK/$f {B}/$f; done; rm -f /etc/systemd/system/nyxa-claude-mcp-bridge*.service.d/85-u4-openrouter.conf; restart; mv $BK $BK.auto-rolled-back-$(date -u +%s); echo U4_ROLLED_BACK; exit 6; }}
  echo U4_APPLIED;;
--verify)
  for u in {' '.join(UNITS.values())}; do systemctl is-active --quiet $u || exit 1; [ -f /etc/systemd/system/$u.d/85-u4-openrouter.conf ] || exit 1; done
  grep -q 'u4: governed newsroom model route' {B}/bridge.cjs && grep -q 'u4: governed newsroom model route' {B}/bridge-actor-bound.cjs || exit 1; echo U4_VERIFIED;;
--rollback) [ -d "$BK" ] || exit 1; for f in {' '.join(FILES)}; do cp -a $BK/$f {B}/$f; done; rm -f /etc/systemd/system/nyxa-claude-mcp-bridge*.service.d/85-u4-openrouter.conf; restart; mv $BK $BK.rolled-back-$(date -u +%s); echo U4_ROLLED_BACK;;
*) exit 2;;
esac
"""
Path(sys.argv[1]).write_text(s); print("BUNDLE", sha(s.encode()))
