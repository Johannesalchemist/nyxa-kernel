#!/usr/bin/env python3
"""Minimal runtime wiring for digitalleria.article.* using the runtime's own existing patterns (count-checked, input-hash pinned):
 registry.js + server.js: argument allow-list gets 'route' for the two read capabilities (like remote.job.preflight/'request');
 toolPolicy.js: digitalleria_article_stage policy (I1, draft, no human approval: it only submits; publication needs the passkey);
 server.js executeAllowedProposal: dispatch digitalleria_article_stage -> stagePackage (outbox submission only).
usage: runtime_wiring_patch.py <dist-dir> <out-dir> <sha-registry> <sha-server> <sha-toolpolicy>"""
import hashlib, sys
from pathlib import Path
R = {"toolbox/registry.js": [(
"""        if (n === 'remote.job.preflight') {
            if (Object.keys(i).length !== 1 || !Object.prototype.hasOwnProperty.call(i, 'request'))
                throw Error('arguments_invalid');
        }""",
"""        const argKey = { 'remote.job.preflight': 'request', 'digitalleria.article.inspect': 'route', 'digitalleria.article.verify': 'route' }[n];
        if (argKey) {
            if (Object.keys(i).length !== 1 || !Object.prototype.hasOwnProperty.call(i, argKey))
                throw Error('arguments_invalid');
        }""")],
 "server.js": [(
"""assertKeys(args, capability === 'remote.job.preflight' ? ['request'] : []);""",
"""assertKeys(args, capability === 'remote.job.preflight' ? ['request'] : (capability === 'digitalleria.article.inspect' || capability === 'digitalleria.article.verify') ? ['route'] : []);"""), (
"""    async executeAllowedProposal(proposal, decision) {
        switch (proposal.action) {
""",
"""    async executeAllowedProposal(proposal, decision) {
        switch (proposal.action) {
            case "digitalleria_article_stage": {
                const { stagePackage } = await import("./toolbox/digitalleriaPublishingV1.js");
                return await stagePackage({ package: proposal.payload?.package });
            }
""")],
 "policy/toolPolicy.js": [(
"""    nyxa_e2e_write_scratch: {""",
"""    digitalleria_article_stage: { toolName: "digitalleria_article_stage", minimumMode: "draft", writesAuthoritativeMemory: false, requiresHumanApproval: false, executionRisk: "low", allowedInV01: true, capabilityClass: "I1", effectId: "digitalleria.package.submit" },
    nyxa_e2e_write_scratch: {""")]}
if __name__ == "__main__":
    dist, out, *want = sys.argv[1:]; Path(out).mkdir(parents=True, exist_ok=True)
    for (rel, edits), w in zip(R.items(), want):
        b = (Path(dist) / rel).read_bytes()
        if hashlib.sha256(b).hexdigest() != w: raise SystemExit(f"WIRING_REFUSED: input hash {rel}")
        t = b.decode()
        for old, new in edits:
            if t.count(old) != 1: raise SystemExit(f"WIRING_REFUSED: anchor {rel}")
            t = t.replace(old, new)
        (Path(out) / rel.replace("/", "__")).write_text(t); print(rel, hashlib.sha256(t.encode()).hexdigest())
