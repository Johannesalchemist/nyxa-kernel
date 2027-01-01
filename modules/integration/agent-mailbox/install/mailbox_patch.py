#!/usr/bin/env python3
"""Agent mailbox wiring (input-hash pinned, count-checked anchors) on top of the evidence pipeline:
 server.js:     server-owned radius for nyxa_agent_message_send / _transition (identity from the process channel + root-owned map),
                dispatch of both governed actions, read capability nyxa.agent.inbox.
 registry.js:   register nyxa.agent.inbox (read, argument 'query').
 toolPolicy.js: both actions I1, draft, low risk, no human approval (communication only; privileged effects keep their own gates).
usage: mailbox_patch.py <dist-dir> <out-dir> <sha-server> <sha-registry> <sha-toolpolicy>"""
import hashlib, sys
from pathlib import Path
DIR = "/var/lib/nyxa-agent-mailbox"; MAP = "/etc/nyxa-agent-channels.json"
CTX = ("    async __mailboxCtx(proposal, decision) {\n"
       "        const { readFileSync, statSync } = await import(\"node:fs\");\n"
       f"        const st = statSync(\"{MAP}\");\n"
       "        if (st.uid !== 0 || (st.mode & 0o022) !== 0) throw new Error(\"agent_channel_map_untrusted\");\n"
       f"        return {{ channel: String(this.config.dataDir).split(\"/\").pop(), principalMap: JSON.parse(readFileSync(\"{MAP}\", \"utf8\")), decision, proposal, now: new Date().toISOString() }};\n"
       "    }\n")
R = {"server.js": [
  ('        const runTestRadius = proposal.action === "nyxa_run_test"',
   '        let mailboxRadius;\n'
   '        if (proposal.action === "nyxa_agent_message_send" || proposal.action === "nyxa_agent_message_transition") {\n'
   '            try { mailboxRadius = await (await import("./toolbox/agentMailboxV1.js")).radius("' + DIR + '", proposal.action, proposal.payload, await this.__mailboxCtx(proposal, undefined)); }\n'
   '            catch { mailboxRadius = undefined; }\n'
   '        }\n'
   '        const runTestRadius = proposal.action === "nyxa_run_test"'),
  ("?? runTestRadius ?? experienceRadius", "?? runTestRadius ?? experienceRadius ?? mailboxRadius"),
  ('    async executeAllowedProposal(proposal, decision) {\n        switch (proposal.action) {\n',
   CTX + '    async executeAllowedProposal(proposal, decision) {\n        switch (proposal.action) {\n'
   '            case "nyxa_agent_message_send":\n            case "nyxa_agent_message_transition": {\n'
   '                const mailbox = await import("./toolbox/agentMailboxV1.js");\n'
   '                const mctx = await this.__mailboxCtx(proposal, decision);\n'
   '                const r = proposal.action === "nyxa_agent_message_send" ? await mailbox.sendMessage("' + DIR + '", proposal.payload, mctx) : await mailbox.transition("' + DIR + '", proposal.payload, mctx);\n'
   '                return { ...r, evidence: { claim: "Agent mailbox " + (proposal.action === "nyxa_agent_message_send" ? "message stored" : "state transition stored") + " (server-derived sender).", implementation: "agentMailboxV1", status: "SUPPORTED", trust: "VERIFIED_SOURCE", observations: [`message=${r.id} state=${r.state} by_channel=${mctx.channel} ${r.event_sha256 ? "event_sha256=" + r.event_sha256 : "message_sha256=" + r.message_sha256}`] } };\n'
   '            }\n'),
  ("capability === 'nyxa.evidence.newsroom' ? ['query'] : []);", "capability === 'nyxa.evidence.newsroom' ? ['query'] : capability === 'nyxa.agent.inbox' ? ['query'] : []);"),
  ('                        case "nyxa.evidence.newsroom": {\n',
   '                        case "nyxa.agent.inbox": {\n'
   '                            const { inbox } = await import("./toolbox/agentMailboxV1.js");\n'
   '                            let mctx; try { mctx = await this.__mailboxCtx(undefined, undefined); } catch { result = { error: { code: "agent_channel_map_untrusted_or_missing" } }; break; }\n'
   '                            result = await inbox("' + DIR + '", args.query, mctx);\n'
   '                            break;\n'
   '                        }\n'
   '                        case "nyxa.evidence.newsroom": {\n')],
 "toolbox/registry.js": [
  ("'nyxa.evidence.newsroom': 'query' }[n];", "'nyxa.evidence.newsroom': 'query', 'nyxa.agent.inbox': 'query' }[n];"),
  ('toolbox.register({ name: "nyxa.evidence.newsroom",',
   'toolbox.register({ name: "nyxa.agent.inbox", description: "Agent mailbox: messages where the calling channel\'s principal is sender or recipient, with verified state chain. Read-only.", risk: "read", version: "1.0.0", connector: "nyxa-core", resourceKind: "nyxa_runtime", evidence: true, inputSchema: { type: "object", additionalProperties: false, properties: { query: { type: "object" } }, required: ["query"] }, handler: async () => { throw Error("dispatched_by_server"); } });\n'
   'toolbox.register({ name: "nyxa.evidence.newsroom",')],
 "policy/toolPolicy.js": [
  ("    nyxa_experience_record: {",
   '    nyxa_agent_message_send: { toolName: "nyxa_agent_message_send", minimumMode: "draft", writesAuthoritativeMemory: false, requiresHumanApproval: false, executionRisk: "low", allowedInV01: true, capabilityClass: "I1" },\n'
   '    nyxa_agent_message_transition: { toolName: "nyxa_agent_message_transition", minimumMode: "draft", writesAuthoritativeMemory: false, requiresHumanApproval: false, executionRisk: "low", allowedInV01: true, capabilityClass: "I1" },\n'
   "    nyxa_experience_record: {")]}
if __name__ == "__main__":
    dist, out, *want = sys.argv[1:]
    if Path(out).resolve() == Path(dist).resolve(): raise SystemExit("MAILBOX_PATCH_REFUSED: out == dist")
    Path(out).mkdir(parents=True, exist_ok=True)
    for (rel, edits), w in zip(R.items(), want):
        b = (Path(dist) / rel).read_bytes()
        if hashlib.sha256(b).hexdigest() != w: raise SystemExit(f"MAILBOX_PATCH_REFUSED: input hash {rel}")
        t = b.decode("utf-8")
        for old, new in edits:
            if t.count(old) != 1: raise SystemExit(f"MAILBOX_PATCH_REFUSED: anchor {rel}: {old[:50]!r}")
            n = t.replace(old, new)
            if len(n) - len(t) != len(new) - len(old): raise SystemExit("MAILBOX_PATCH_REFUSED: unexpected diff")
            t = n
        data = t.encode("utf-8"); (Path(out) / rel.replace("/", "__")).write_bytes(data); print(rel, hashlib.sha256(data).hexdigest())
