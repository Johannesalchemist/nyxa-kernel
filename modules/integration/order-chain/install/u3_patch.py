#!/usr/bin/env python3
"""u3 on top of u2 (server.js only, input-hash pinned, count-checked): nyxa_experience_record only for REAL orders
(memory record with exact provenance, otherwise no trusted radius -> gamma escalates) and corrections append a superseding
event (append-only chain). The module carries the governance-hold classification.
usage: u3_patch.py <dist-dir> <out-dir> <sha-server>"""
import hashlib, sys
from pathlib import Path
E = [
 ("            const key = experienceSource(await this.__experiencePassport(proposal));\n",
  "            const p = await this.__experiencePassport(proposal);\n"
  "            const { experienceAdmissible } = await import(\"./toolbox/orderPassportV1.js\");\n"
  "            if (!experienceAdmissible(p))\n                return undefined;\n"
  "            const key = experienceSource(p);\n"),
 ("            const existing = (await this.selfModel.recentAutobiographical(1000000)).find((e) => e.source === key);\n",
  "            const log = await this.selfModel.recentAutobiographical(1000000);\n            const existing = log.find((e) => e.source === key);\n"),
 ("            const event = await this.selfModel.writeAutobiographicalEvent(buildExperienceEvent(p, new Date().toISOString()), decision);\n",
  "            const { experienceAdmissible, supersededExperience } = await import(\"./toolbox/orderPassportV1.js\");\n"
  "            if (!experienceAdmissible(p))\n                throw new Error(\"experience_not_admissible\");\n"
  "            const supersedes = supersededExperience(log, p);\n"
  "            const event = await this.selfModel.writeAutobiographicalEvent(buildExperienceEvent(p, new Date().toISOString(), supersedes), decision);\n"),
 ('return { written: "autobiographical_event", duplicate: false, seq: event.seq,',
  'return { written: "autobiographical_event", duplicate: false, seq: event.seq, supersedesSeq: supersedes?.seq ?? null,')]
if __name__ == "__main__":
    dist, out, want = sys.argv[1:4]; b = (Path(dist) / "server.js").read_bytes()
    if hashlib.sha256(b).hexdigest() != want: raise SystemExit("U3_REFUSED: input hash server.js")
    t = b.decode()
    for old, new in E:
        if t.count(old) != 1: raise SystemExit(f"U3_REFUSED: anchor {old[:50]!r}")
        t = t.replace(old, new)
    Path(out).mkdir(parents=True, exist_ok=True); (Path(out) / "server.js").write_text(t); print("server.js", hashlib.sha256(t.encode()).hexdigest())
