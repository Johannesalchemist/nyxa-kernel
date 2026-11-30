#!/usr/bin/env python3
"""Newsroom provenance in the audit (server.js only, input-hash pinned, count-checked): the nyxa_newsroom_consult result gets an
`evidence` object so the EXISTING auditGovernance/extractEvidence path persists hashes + identifiers. Output to the caller unchanged
apart from that extra key. usage: newsroom_audit_patch.py <dist-dir> <out-dir> <sha-server>"""
import hashlib, sys
from pathlib import Path
OLD = ("                const newsroomResult = await consultNewsroom(parseNewsroomInput(proposal.payload));\n"
       "                return buildControlRoomEnvelope(newsroomResult);\n")
NEW = ("                {\n                const newsroomInput = parseNewsroomInput(proposal.payload);\n"
       "                const newsroomResult = await consultNewsroom(newsroomInput);\n"
       "                const newsroomEnvelope = buildControlRoomEnvelope(newsroomResult);\n"
       "                try {\n"
       "                    const { newsroomEvidence } = await import(\"./toolbox/newsroomProvenanceV1.js\");\n"
       "                    return { ...newsroomEnvelope, evidence: newsroomEvidence(newsroomResult, newsroomInput, proposal.provenance) };\n"
       "                }\n"
       "                catch {\n"
       "                    // provenance must never cost the caller a (paid) consultation result; leave a minimal audit trace\n"
       "                    return { ...newsroomEnvelope, evidence: { claim: \"Newsroom consultation provenance unavailable.\", implementation: \"nyxa_newsroom_consult/patch-fallback\", status: \"SUPPORTED\", trust: \"UNVERIFIED_SOURCE\", observations: [\"provenance_module_error\"] } };\n"
       "                }\n"
       "                }\n")
if __name__ == "__main__":
    dist, out, want = sys.argv[1:4]
    if Path(out).resolve() == Path(dist).resolve(): raise SystemExit("NEWSROOM_PATCH_REFUSED: out == dist")
    b = (Path(dist) / "server.js").read_bytes()
    if hashlib.sha256(b).hexdigest() != want: raise SystemExit("NEWSROOM_PATCH_REFUSED: input hash")
    t = b.decode()
    if t.count(OLD) != 1: raise SystemExit("NEWSROOM_PATCH_REFUSED: anchor")
    n = t.replace(OLD, NEW)
    if len(n) - len(t) != len(NEW) - len(OLD) or n.count(NEW) != 1: raise SystemExit("NEWSROOM_PATCH_REFUSED: unexpected diff")
    Path(out).mkdir(parents=True, exist_ok=True); data = n.encode("utf-8"); (Path(out) / "server.js").write_bytes(data); print("server.js", hashlib.sha256(data).hexdigest())
