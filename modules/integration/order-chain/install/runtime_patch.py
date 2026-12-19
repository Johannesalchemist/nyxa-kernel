#!/usr/bin/env python3
"""Order-chain runtime wiring (count-checked anchors, input-hash pinned; same pattern as the digitalleria wiring bundles):
 server.js:   server-owned effect radius 0 for nyxa_run_test on a CONFIGURED test target (isolated R10 test runner, no durable
              mutation) -> gamma C5 no longer escalates an unknown radius for exactly these targets; all others stay unknown.
 server.js:   read capability nyxa.order.passport (evaluator + Evidence Passport) dispatched with server state.
 registry.js: register nyxa.order.passport (read) + its single allowed argument 'order'.
usage: runtime_patch.py <dist-dir> <out-dir> <sha-server> <sha-registry>"""
import hashlib, sys
from pathlib import Path
CASE = '''                        case "nyxa.order.passport": {
                            const { buildOrderPassport } = await import("./toolbox/orderPassportV1.js");
                            const order = args.order;
                            const candidate = order && typeof order === "object" && typeof order.candidateId === "string" ? await this.candidateStore.getLatestCandidate(order.candidateId) : undefined;
                            result = buildOrderPassport({ order, events: await this.auditLog.recent(500), auditLog: (await buildMemoryStatus(this.backend, this.auditLog)).audit_log, candidate: candidate ?? undefined, testTargets: (this.config.connector.testTargets ?? []).map((t) => t.id), now: Date.now() });
                            break;
                        }
'''
R = {"server.js": [
 ('        const digitalleriaStageRadius = proposal.action === "digitalleria_article_stage" ? ',
  '        // order chain: configured test targets run in the isolated R10 test runner (no durable mutation) -> server-owned radius 0\n'
  '        const runTestRadius = proposal.action === "nyxa_run_test" && (this.config.connector.testTargets ?? []).some((t) => t && t.id === proposal.target) ? 0 : undefined;\n'
  '        const digitalleriaStageRadius = proposal.action === "digitalleria_article_stage" ? '),
 ("?? newsroomRadius ?? digitalleriaStageRadius", "?? newsroomRadius ?? digitalleriaStageRadius ?? runTestRadius"),
 ("(capability === 'digitalleria.article.inspect' || capability === 'digitalleria.article.verify') ? ['route'] : []);",
  "(capability === 'digitalleria.article.inspect' || capability === 'digitalleria.article.verify') ? ['route'] : capability === 'nyxa.order.passport' ? ['order'] : []);"),
 ('                    let result;\n                    switch (capability) {\n',
  '                    let result;\n                    switch (capability) {\n' + CASE)],
 "toolbox/registry.js": [
 ("'digitalleria.article.verify': 'route' }[n];", "'digitalleria.article.verify': 'route', 'nyxa.order.passport': 'order' }[n];"),
 ('toolbox.registerConnector({ id: "fabric-read"',
  'toolbox.register({ name: "nyxa.order.passport", description: "Evaluator: recomputes one governed order (gamma decisions, execution evidence, memory candidate, audit integrity) from server state and returns its Evidence Passport. Read-only.", risk: "read", version: "1.0.0", connector: "nyxa-core", resourceKind: "nyxa_runtime", evidence: true, inputSchema: { type: "object", additionalProperties: false, properties: { order: { type: "object" } }, required: ["order"] }, handler: async () => { throw Error("dispatched_by_server"); } });\n'
  'toolbox.registerConnector({ id: "fabric-read"')]}
if __name__ == "__main__":
    dist, out, *want = sys.argv[1:]; Path(out).mkdir(parents=True, exist_ok=True)
    for (rel, edits), w in zip(R.items(), want):
        b = (Path(dist) / rel).read_bytes()
        if hashlib.sha256(b).hexdigest() != w: raise SystemExit(f"ORDER_WIRING_REFUSED: input hash {rel}")
        t = b.decode()
        for old, new in edits:
            if t.count(old) != 1: raise SystemExit(f"ORDER_WIRING_REFUSED: anchor {rel}: {old[:40]!r}")
            t = t.replace(old, new)
        (Path(out) / rel.replace("/", "__")).write_text(t); print(rel, hashlib.sha256(t.encode()).hexdigest())
