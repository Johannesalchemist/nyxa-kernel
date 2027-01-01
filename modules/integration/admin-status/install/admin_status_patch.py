#!/usr/bin/env python3
"""Wire read-only I0 capability nyxa.admin.receipt.status (input-hash pinned, count-checked anchors).
 server.js:   dispatch; caller must resolve to an authenticated channel (same root-owned channel map as the mailbox);
              reads only /var/lib/nyxa-admin-status (four-field projection). No governed action, no policy change.
 registry.js: register the capability (risk read, argument 'query' = {grant_id}).
usage: admin_status_patch.py <dist-dir> <out-dir> <sha-server> <sha-registry>"""
import hashlib, sys
from pathlib import Path
DIR = "/var/lib/nyxa-admin-status"
R = {"server.js": [
  ("capability === 'nyxa.agent.inbox' ? ['query'] : []);", "capability === 'nyxa.agent.inbox' ? ['query'] : capability === 'nyxa.admin.receipt.status' ? ['query'] : []);"),
  ('                        case "nyxa.agent.inbox": {\n',
   '                        case "nyxa.admin.receipt.status": {\n'
   '                            /*ARS-DISPATCH-BEGIN*/\n'
   '                            let actx; try { actx = await this.__mailboxCtx(undefined, undefined); } catch { result = { error: { code: "agent_channel_map_untrusted_or_missing" } }; break; }\n'
   '                            const { principalOf } = await import("./toolbox/agentMailboxV1.js");\n'
   '                            const { adminStatusForCaller } = await import("./toolbox/adminReceiptStatusV1.js");\n'
   '                            result = adminStatusForCaller("' + DIR + '", args.query, actx, principalOf);\n'
   '                            /*ARS-DISPATCH-END*/\n'
   '                            break;\n'
   '                        }\n'
   '                        case "nyxa.agent.inbox": {\n')],
 "toolbox/registry.js": [
  ("'nyxa.agent.inbox': 'query' }[n];", "'nyxa.agent.inbox': 'query', 'nyxa.admin.receipt.status': 'query' }[n];"),
  ('toolbox.register({ name: "nyxa.agent.inbox",',
   'toolbox.register({ name: "nyxa.admin.receipt.status", description: "Admin executor (Human Gate bundle) status by grant ID: grant_id, bundle_sha256, status, verification only. Read-only projection; nyxa_authority_status covers the development lifecycle only.", risk: "read", version: "1.0.0", connector: "nyxa-core", resourceKind: "nyxa_runtime", evidence: true, inputSchema: { type: "object", additionalProperties: false, properties: { query: { type: "object", additionalProperties: false, properties: { grant_id: { type: "string" } }, required: ["grant_id"] } }, required: ["query"] }, handler: async () => { throw Error("dispatched_by_server"); } });\n'
   'toolbox.register({ name: "nyxa.agent.inbox",')]}
if __name__ == "__main__":
    dist, out, *want = sys.argv[1:]
    if Path(out).resolve() == Path(dist).resolve(): raise SystemExit("ADMIN_STATUS_PATCH_REFUSED: out == dist")
    Path(out).mkdir(parents=True, exist_ok=True)
    for (rel, edits), w in zip(R.items(), want):
        b = (Path(dist) / rel).read_bytes()
        if hashlib.sha256(b).hexdigest() != w: raise SystemExit(f"ADMIN_STATUS_PATCH_REFUSED: input hash {rel}")
        t = b.decode("utf-8")
        for old, new in edits:
            if t.count(old) != 1: raise SystemExit(f"ADMIN_STATUS_PATCH_REFUSED: anchor {rel}: {old[:50]!r}")
            t = t.replace(old, new)
        data = t.encode("utf-8"); (Path(out) / rel.replace("/", "__")).write_bytes(data); print(rel, hashlib.sha256(data).hexdigest())
