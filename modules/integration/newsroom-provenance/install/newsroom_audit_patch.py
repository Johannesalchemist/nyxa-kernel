#!/usr/bin/env python3
"""Newsroom provenance in the audit (server.js only, input-hash pinned, count-checked): the nyxa_newsroom_consult result gets an
`evidence` object so the EXISTING auditGovernance/extractEvidence path persists hashes + identifiers. Output to the caller unchanged
apart from that extra key. usage: newsroom_audit_patch.py <dist-dir> <out-dir> <sha-server>"""
import hashlib, sys
from pathlib import Path
OLD = ("                const newsroomResult = await consultNewsroom(parseNewsroomInput(proposal.payload));\n"
       "                return buildControlRoomEnvelope(newsroomResult);\n")
NEW = ("                const newsroomInput = parseNewsroomInput(proposal.payload);\n"
       "                const newsroomResult = await consultNewsroom(newsroomInput);\n"
       "                const { newsroomEvidence } = await import(\"./toolbox/newsroomProvenanceV1.js\");\n"
       "                return { ...buildControlRoomEnvelope(newsroomResult), evidence: newsroomEvidence(newsroomResult, newsroomInput, proposal.provenance) };\n")
if __name__ == "__main__":
    dist, out, want = sys.argv[1:4]; b = (Path(dist) / "server.js").read_bytes()
    if hashlib.sha256(b).hexdigest() != want: raise SystemExit("NEWSROOM_PATCH_REFUSED: input hash")
    t = b.decode()
    if t.count(OLD) != 1: raise SystemExit("NEWSROOM_PATCH_REFUSED: anchor")
    Path(out).mkdir(parents=True, exist_ok=True); t = t.replace(OLD, NEW); (Path(out) / "server.js").write_text(t); print("server.js", hashlib.sha256(t.encode()).hexdigest())
