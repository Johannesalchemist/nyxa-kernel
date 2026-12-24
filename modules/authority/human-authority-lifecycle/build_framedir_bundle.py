#!/usr/bin/env python3
"""Admin bundle generator: passkey frame data directory for ONE frame-v2 operation (generalises the 2026-11-28
framedir-chatgpt bundle 92bc90e4…, which only covered governed-dev-regular-chatgpt).

Root cause it fixes (CRG-01 P0, request 0e547e93-9d58-4d24-a842-75ab61230674, 2026-12-08 09:37Z):
publish_worker -> framePublisher.publish(frames_root/<op>) -> trusted_directory() -> ENOENT, because only the
regular-chatgpt frame had a publisher-owned data directory. Frame file + pin existed; the data directory did not.

The binding template is exactly frameTransaction(policy, raw) (live delegationPolicy.mjs) + max_executions 1 + schema,
serialised like the original bundle (json.dumps, sort_keys, ensure_ascii=False). Grants no authority: it only lets the
publisher put a proposal in front of Johannes' passkey.
usage: build_framedir_bundle.py <operation> <frame.json> <out.sh>"""
import base64, hashlib, json, re, sys
from pathlib import Path

OP = re.compile(r'nyxa-dev-frame-v2-(governed-dev|silicon-dev)-(regular|extended)-(chatgpt|claude|sophia)')
sha = lambda b: hashlib.sha256(b).hexdigest()


def template(op, raw):
    p = json.loads(raw)
    m = OP.fullmatch(op)
    if not m or p['actor'] != m[3] or p['approvalClass'] != m[2] or p['scopePrefix'] != m[1] + ':/':
        raise SystemExit('frame_operation_mismatch')
    approval = 'Erweitertes Entwicklungsmandat' if p['approvalClass'] == 'extended' else 'Entwicklungsmandat'
    display = (f"{approval} für {p['actor']}. {p['action']} in {p['scopePrefix']} für {p['ttlSeconds']} Sekunden. "
               f"Delegierbar an {', '.join(p['allowedActors'])}. Pro Fenster {p['maxExecutionsPerWindow']} Ausführungen und "
               f"{p['maxEffectUnitsPerWindow']} Effekte. Insgesamt {p['maxTotalExecutions']} Ausführungen und {p['maxTotalEffectUnits']} Effekte.")
    t = {'action': 'nyxa_delegation_frame_issue', 'artifact_path': f'/opt/nyxa-authority-v1/frames/{op}.json',
         'artifact_sha256': sha(raw), 'display': display, 'max_executions': 1, 'operation_id': op,
         'schema': 'nyxa-generic-approval-binding-v1', 'target': p['targetPrefix'], 'ttl_seconds': 1800}
    return json.dumps(t, sort_keys=True, ensure_ascii=False).encode()


def bundle(op, raw):
    t = template(op, raw); b64 = base64.b64encode(t).decode(); frame_sha = sha(raw); tag = op.removeprefix('nyxa-dev-frame-v2-')
    return f"""#!/bin/bash
# Passkey frame data directory for {op} (generalised framedir bundle; root cause of request 0e547e93 publish_failed ENOENT). Reversible.
set -u; DATA=/var/lib/sentinelx/uploads/nyxa-passkey-v1/data; D=$DATA/{op}; F=/opt/nyxa-authority-v1/frames/{op}.json
FT=$DATA/authority-grants/frame-transactions; BK=/var/lib/nyxa-admin/backup-framedir-{tag}; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
case "${{1:-}}" in
--apply)
  [ "$(hostname)" = ubuntu-4gb-nbg1-1 ] || {{ echo FRAMEDIR_WRONG_HOST; exit 9; }}
  [ -e "$BK" ] && {{ echo FRAMEDIR_ALREADY_APPLIED; exit 3; }}
  [ -e "$D" ] && {{ echo FRAMEDIR_EXISTS_UNTOUCHED; exit 3; }}
  [ "$(stat -c %u "$DATA")" = 993 ] && [ -d "$FT" ] || {{ echo FRAMEDIR_PRECONDITION; exit 4; }}
  [ "$(sha256sum "$F" | cut -d' ' -f1)" = "{frame_sha}" ] || {{ echo FRAMEDIR_FRAME_HASH; exit 4; }}
  grep -q '"{op}"' /opt/nyxa-authority-v1/pins.json || {{ echo FRAMEDIR_NOT_PINNED; exit 4; }}
  printf %s '{b64}' | base64 -d > $W/t.json; [ "$(sha256sum $W/t.json | cut -d' ' -f1)" = "{sha(t)}" ] || exit 10
  python3 -I -c 'import json,sys,uuid;o=json.load(open(sys.argv[1]));o["binding_id"]=str(uuid.uuid4());print(json.dumps(o,ensure_ascii=False))' $W/t.json > $W/binding.json || exit 5
  mkdir -m 700 "$BK" && echo "$D" > "$BK/created-frame-dir" || exit 7
  install -d -o sentinelx -g sentinelx -m 0755 "$D" "$D/pending" "$D/reserved" "$D/consumed" \\
    && install -o sentinelx -g sentinelx -m 0644 $W/binding.json "$D/binding.json" \\
    || {{ rm -rf -- "$D"; mv "$BK" "$BK.failed-$(date -u +%s)"; echo FRAMEDIR_INSTALL_FAILED; exit 6; }}
  echo FRAMEDIR_APPLIED;;
--verify)
  for p in "$D" "$D/pending" "$D/reserved" "$D/consumed"; do
    [ -d "$p" ] && [ ! -L "$p" ] && [ "$(stat -c '%u %a' "$p")" = "993 755" ] || {{ echo "FRAMEDIR_VERIFY $p"; exit 1; }}; done
  [ "$(stat -c '%u %a' "$D/binding.json")" = "993 644" ] || exit 1
  python3 -I -c 'import json,sys;b=json.load(open(sys.argv[1]));t=json.load(open(sys.argv[2]));import uuid;assert str(uuid.UUID(b.pop("binding_id"),version=4));assert b==t' "$D/binding.json" <(printf %s '{b64}' | base64 -d) || {{ echo FRAMEDIR_VERIFY_BINDING; exit 1; }}
  echo FRAMEDIR_VERIFIED;;
--rollback)
  [ -f "$BK/created-frame-dir" ] && [ "$(cat "$BK/created-frame-dir")" = "$D" ] || {{ echo FRAMEDIR_NOT_CREATED_BY_BUNDLE; exit 1; }}
  [ -z "$(ls -A "$D/pending" "$D/reserved" "$D/consumed" 2>/dev/null)" ] || {{ echo FRAMEDIR_HAS_PROPOSAL_STATE_KEPT; exit 1; }}
  rm -rf -- "$D" && mv "$BK" "$BK.rolled-back-$(date -u +%s)" && echo FRAMEDIR_ROLLED_BACK;;
*) exit 2;;
esac
"""


if __name__ == '__main__':
    op, frame, out = sys.argv[1:4]
    raw = Path(frame).read_bytes(); s = bundle(op, raw).encode()
    Path(out).write_bytes(s); print('BUNDLE', sha(s), 'TEMPLATE', sha(template(op, raw)))
