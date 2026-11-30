#!/usr/bin/env python3
"""Newsroom Evidence Pipeline wiring (input-hash pinned, count-checked anchors, block-scoped):
 server.js:   nyxa_newsroom_consult persists every contribution in the dedicated evidence store BEFORE returning; the audit gets
              metadata/hashes/refs only; the caller gets evidence_persistence + experiment_evidence_status. Store failure never
              costs the caller the result but marks evidence_incomplete. Read capability nyxa.evidence.newsroom (verifying read-back).
 registry.js: register nyxa.evidence.newsroom (read, single argument 'query').
usage: evidence_patch.py <dist-dir> <out-dir> <sha-server> <sha-registry>"""
import hashlib, sys
from pathlib import Path
DIR = "/opt/nyxa-governed-memory-mcp-runtime/evidence-newsroom"
OLD = ("                const newsroomResult = await consultNewsroom(parseNewsroomInput(proposal.payload));\n"
       "                return buildControlRoomEnvelope(newsroomResult);\n")
NEW = ("                {\n"
       "                const newsroomInput = parseNewsroomInput(proposal.payload);\n"
       "                const newsroomResult = await consultNewsroom(newsroomInput);\n"
       "                const newsroomEnvelope = buildControlRoomEnvelope(newsroomResult);\n"
       "                try {\n"
       "                    const newsroomStore = await import(\"./toolbox/newsroomEvidenceStoreV1.js\");\n"
       f"                    const newsroomPersistence = await newsroomStore.persistNewsroomEvidence(newsroomResult, newsroomInput, proposal, decision, {{ dir: \"{DIR}\", channel: String(this.config.dataDir).split(\"/\").pop() }});\n"
       "                    return { ...newsroomEnvelope, evidence_persistence: newsroomPersistence, experiment_evidence_status: newsroomPersistence.status === \"complete\" ? \"evidence_complete\" : \"evidence_incomplete\",\n"
       "                        evidence: { claim: \"Newsroom contributions captured in the evidence store (audit holds hashes and references only).\", implementation: \"nyxa_newsroom_consult/newsroomEvidenceStoreV1\", status: \"SUPPORTED\", trust: \"UNVERIFIED_SOURCE\", observations: newsroomStore.auditObservations(newsroomResult, newsroomPersistence, proposal) } };\n"
       "                }\n"
       "                catch {\n"
       "                    return { ...newsroomEnvelope, experiment_evidence_status: \"evidence_incomplete\", evidence: { claim: \"Newsroom evidence capture unavailable.\", implementation: \"nyxa_newsroom_consult/patch-fallback\", status: \"SUPPORTED\", trust: \"UNVERIFIED_SOURCE\", observations: [\"evidence_module_error\"] } };\n"
       "                }\n"
       "                }\n")
READ = ('                        case "nyxa.evidence.newsroom": {\n'
        '                            const { readNewsroomEvidence } = await import("./toolbox/newsroomEvidenceStoreV1.js");\n'
        f'                            result = await readNewsroomEvidence("{DIR}", args.query);\n'
        '                            break;\n'
        '                        }\n')
R = {"server.js": [(OLD, NEW),
   ("capability === 'nyxa.experience.recall' ? ['query'] : []);", "capability === 'nyxa.experience.recall' ? ['query'] : capability === 'nyxa.evidence.newsroom' ? ['query'] : []);"),
   ('                        case "nyxa.experience.recall": {\n', READ + '                        case "nyxa.experience.recall": {\n')],
 "toolbox/registry.js": [
   ("'nyxa.experience.recall': 'query' }[n];", "'nyxa.experience.recall': 'query', 'nyxa.evidence.newsroom': 'query' }[n];"),
   ('toolbox.register({ name: "nyxa.experience.recall",',
    'toolbox.register({ name: "nyxa.evidence.newsroom", description: "Read-back of server-captured newsroom contributions (raw output + provenance) with integrity verification. Read-only.", risk: "read", version: "1.0.0", connector: "nyxa-core", resourceKind: "nyxa_runtime", evidence: true, inputSchema: { type: "object", additionalProperties: false, properties: { query: { type: "object" } }, required: ["query"] }, handler: async () => { throw Error("dispatched_by_server"); } });\n'
    'toolbox.register({ name: "nyxa.experience.recall",')]}
if __name__ == "__main__":
    dist, out, *want = sys.argv[1:]
    if Path(out).resolve() == Path(dist).resolve(): raise SystemExit("EVIDENCE_PATCH_REFUSED: out == dist")
    Path(out).mkdir(parents=True, exist_ok=True)
    for (rel, edits), w in zip(R.items(), want):
        b = (Path(dist) / rel).read_bytes()
        if hashlib.sha256(b).hexdigest() != w: raise SystemExit(f"EVIDENCE_PATCH_REFUSED: input hash {rel}")
        t = b.decode("utf-8")
        for old, new in edits:
            if t.count(old) != 1: raise SystemExit(f"EVIDENCE_PATCH_REFUSED: anchor {rel}: {old[:50]!r}")
            n = t.replace(old, new)
            if len(n) - len(t) != len(new) - len(old): raise SystemExit("EVIDENCE_PATCH_REFUSED: unexpected diff")
            t = n
        data = t.encode("utf-8"); (Path(out) / rel.replace("/", "__")).write_bytes(data); print(rel, hashlib.sha256(data).hexdigest())
