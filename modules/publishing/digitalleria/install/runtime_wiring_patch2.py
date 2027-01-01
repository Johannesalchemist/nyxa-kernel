#!/usr/bin/env python3
"""Runtime wiring #2: server-trusted effect radius for digitalleria_article_stage (same pattern as patchContractRadius/newsroomRadius).
usage: runtime_wiring_patch2.py <dist-dir> <out-dir> <sha-server>"""
import hashlib, sys
from pathlib import Path
OLD = "        const trustedEffectRadius = patchContractRadius ?? dreamAppendRadius ?? agencyEventRadius ?? pendingAppendRadius ?? candidatePromotionRadius ?? identityWriteRadius ?? selfModelWriteRadius ?? newsroomRadius;\n"
NEW = ("        const digitalleriaStageRadius = proposal.action === \"digitalleria_article_stage\" ? (await import(\"./toolbox/digitalleriaPublishingV1.js\")).assessStageRadius(proposal.payload) : undefined;\n"
       + OLD.replace("?? newsroomRadius;", "?? newsroomRadius ?? digitalleriaStageRadius;"))
if __name__ == "__main__":
    dist, out, want = sys.argv[1:4]; b = (Path(dist) / "server.js").read_bytes()
    if hashlib.sha256(b).hexdigest() != want: raise SystemExit("WIRING2_REFUSED: input hash")
    t = b.decode()
    if t.count(OLD) != 1: raise SystemExit("WIRING2_REFUSED: anchor")
    Path(out).mkdir(parents=True, exist_ok=True); t = t.replace(OLD, NEW); (Path(out) / "server.js").write_text(t); print("server.js", hashlib.sha256(t.encode()).hexdigest())
