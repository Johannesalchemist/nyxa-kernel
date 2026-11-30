#!/usr/bin/env python3
"""Experience wiring on top of the order chain (count-checked anchors, input-hash pinned):
 server.js:     governed action nyxa_experience_record (server recomputes the passport, composes a FACT event, appends it via the
                EXISTING SelfModelStore.writeAutobiographicalEvent; idempotent on verdictDigest, serialized; radius 1 new / 0 duplicate);
                read capability nyxa.experience.recall.
 toolPolicy.js: nyxa_experience_record = same policy shape as the existing self-model writes (I1, draft, no human approval).
 registry.js:   register nyxa.experience.recall (read, single argument 'query').
usage: experience_patch.py <dist-dir> <out-dir> <sha-server> <sha-registry> <sha-toolpolicy>"""
import hashlib, sys
from pathlib import Path
METHODS = '''    async __experiencePassport(proposal) {
        const { buildOrderPassport } = await import("./toolbox/orderPassportV1.js");
        const order = proposal.payload?.order;
        const candidate = order && typeof order === "object" && typeof order.candidateId === "string" ? await this.candidateStore.getLatestCandidate(order.candidateId) : undefined;
        return buildOrderPassport({ order, events: await this.auditLog.recent(500), auditLog: (await buildMemoryStatus(this.backend, this.auditLog)).audit_log, candidate: candidate ?? undefined, testTargets: (this.config.connector.testTargets ?? []).map((t) => t.id), now: Date.now() });
    }
    async __experienceRadius(proposal) {
        try {
            if (proposal.target !== "self-model:/autobiographical_event") return undefined;
            const { experienceSource } = await import("./toolbox/orderPassportV1.js");
            const key = experienceSource(await this.__experiencePassport(proposal));
            return (await this.selfModel.recentAutobiographical(1000000)).some((e) => e.source === key) ? 0 : 1;
        }
        catch {
            return undefined;
        }
    }
    async __experienceRecord(proposal, decision) {
        const run = async () => {
            const { buildExperienceEvent, experienceSource } = await import("./toolbox/orderPassportV1.js");
            const p = await this.__experiencePassport(proposal);
            const key = experienceSource(p);
            const existing = (await this.selfModel.recentAutobiographical(1000000)).find((e) => e.source === key);
            const ev = (claim, obs) => ({ claim, implementation: "NyxaGovernedMemoryServer.__experienceRecord", status: "SUPPORTED", trust: "VERIFIED_SOURCE", observations: [obs], gamma: "SUPPORTED" });
            if (existing)
                return { written: "none", duplicate: true, seq: existing.seq, verdict: p.verdict, verdictDigest: p.verdictDigest, evidence: ev("Experience already recorded (idempotent).", `existing experience event at sequence ${existing.seq}`) };
            const event = await this.selfModel.writeAutobiographicalEvent(buildExperienceEvent(p, new Date().toISOString()), decision);
            return { written: "autobiographical_event", duplicate: false, seq: event.seq, eventHash: event.eventHash, verdict: p.verdict, verdictDigest: p.verdictDigest, evidence: ev("Verified order experience appended to the autobiography.", `experience event appended at sequence ${event.seq}`) };
        };
        const next = (this.__experienceQueue ?? Promise.resolve()).then(run, run);
        this.__experienceQueue = next.catch(() => undefined);
        return await next;
    }
'''
RECALL = '''                        case "nyxa.experience.recall": {
                            const { recallExperiences } = await import("./toolbox/orderPassportV1.js");
                            result = recallExperiences(await this.selfModel.recentAutobiographical(1000000), args.query);
                            break;
                        }
'''
R = {"server.js": [
 ('        const runTestRadius = proposal.action === "nyxa_run_test"',
  '        const experienceRadius = proposal.action === "nyxa_experience_record" ? await this.__experienceRadius(proposal) : undefined;\n'
  '        const runTestRadius = proposal.action === "nyxa_run_test"'),
 ("?? digitalleriaStageRadius ?? runTestRadius", "?? digitalleriaStageRadius ?? runTestRadius ?? experienceRadius"),
 ('    async executeAllowedProposal(proposal, decision) {\n        switch (proposal.action) {\n',
  METHODS + '    async executeAllowedProposal(proposal, decision) {\n        switch (proposal.action) {\n'
  '            case "nyxa_experience_record":\n                return await this.__experienceRecord(proposal, decision);\n'),
 ("capability === 'nyxa.order.passport' ? ['order'] : []);", "capability === 'nyxa.order.passport' ? ['order'] : capability === 'nyxa.experience.recall' ? ['query'] : []);"),
 ('                        case "nyxa.order.passport": {\n', RECALL + '                        case "nyxa.order.passport": {\n')],
 "toolbox/registry.js": [
 ("'nyxa.order.passport': 'order' }[n];", "'nyxa.order.passport': 'order', 'nyxa.experience.recall': 'query' }[n];"),
 ('toolbox.register({ name: "nyxa.order.passport",',
  'toolbox.register({ name: "nyxa.experience.recall", description: "Returns verified order experiences from the autobiography (server-composed FACT events from evidence passports), newest first. Read-only.", risk: "read", version: "1.0.0", connector: "nyxa-core", resourceKind: "nyxa_runtime", evidence: true, inputSchema: { type: "object", additionalProperties: false, properties: { query: { type: "object" } }, required: ["query"] }, handler: async () => { throw Error("dispatched_by_server"); } });\n'
  'toolbox.register({ name: "nyxa.order.passport",')],
 "policy/toolPolicy.js": [
 ("    nyxa_e2e_write_scratch: {",
  '    nyxa_experience_record: { toolName: "nyxa_experience_record", minimumMode: "draft", writesAuthoritativeMemory: true, requiresHumanApproval: false, executionRisk: "low", allowedInV01: true, capabilityClass: "I1" },\n    nyxa_e2e_write_scratch: {')]}
if __name__ == "__main__":
    dist, out, *want = sys.argv[1:]; Path(out).mkdir(parents=True, exist_ok=True)
    for (rel, edits), w in zip(R.items(), want):
        b = (Path(dist) / rel).read_bytes()
        if hashlib.sha256(b).hexdigest() != w: raise SystemExit(f"EXPERIENCE_WIRING_REFUSED: input hash {rel}")
        t = b.decode()
        for old, new in edits:
            if t.count(old) != 1: raise SystemExit(f"EXPERIENCE_WIRING_REFUSED: anchor {rel}: {old[:50]!r}")
            t = t.replace(old, new)
        (Path(out) / rel.replace("/", "__")).write_text(t); print(rel, hashlib.sha256(t.encode()).hexdigest())
