#!/usr/bin/env python3
"""policy.mode: show the governed route next to the direct-call verdict (NYXA-MCP-REPAIR-ARCH-01, 2026-12-29).
Observed: Ari read `tool_not_allowed_by_profile` for nyxa_agent_message_send and took his write path for blocked, although the same
configuration had stored his message on 2026-12-23. policy.mode only reports DIRECT calls; effects run through nyxa_propose_action.
The patch adds information, it changes no decision: every existing field keeps its value. The route is computed by the live gamma itself
(evaluateProposal), so there is no second rule set that could drift. Only dist/tools/policy.mode.js; input hash pinned.
usage: policy_mode_patch.py <policy.mode.js in> <out> [expected sha256]"""
import hashlib, sys
from pathlib import Path
PIN = "53e9cd5818ba0fccaba1406ba436219b763b56ea0ac94264c66de71da2d30885"
EDITS = [
('import { isToolAllowedByProfile } from "../policy/toolProfile.js";\n',
 'import { isToolAllowedByProfile } from "../policy/toolProfile.js";\nimport { evaluateProposal } from "../governance/gamma.js";\n'
 '/** Baseline gamma verdict for an honest proposal of this effect tool. Read-only; mandates, grants, E0, radius, replay and rate limit still apply per call. */\n'
 'function proposalRoute(tool, policy, mode, proposeExposed) {\n'
 '    if (policy.capabilityClass === "I0")\n        return undefined;\n'
 '    if (!proposeExposed)\n        return { via: "nyxa_propose_action", baseline: "DENY", reason: "nyxa_propose_action_not_available" };\n'
 '    const d = evaluateProposal({ action: tool, target: "policy-mode-preflight", estimatedIrreversibility: policy.capabilityClass, claims: [{ tag: "FACT", statement: "preflight", source: "policy.mode" }] }, { toolPolicy: policy, mode, now: 0 });\n'
 '    return { via: "nyxa_propose_action", baseline: d.outcome, reason: d.reason };\n}\n'),
('    const tools = Object.keys(TOOL_POLICIES).map(tool => {\n',
 '    const proposeExposed = isToolAllowedByProfile(profile, "nyxa_propose_action") && enforcePolicy("nyxa_propose_action", config.agentMode).allowed;\n'
 '    const tools = Object.keys(TOOL_POLICIES).map(tool => {\n'
 '        const proposal_route = proposalRoute(tool, TOOL_POLICIES[tool], config.agentMode, proposeExposed);\n'),
('            reason: exposed ? decision.reason : "tool_not_allowed_by_profile" };\n',
 '            reason: exposed ? decision.reason : "tool_not_allowed_by_profile",\n            ...(proposal_route ? { proposal_route } : {}) };\n'),
('        tools\n    };\n',
 '        proposable_capabilities: tools.filter(t => t.proposal_route?.baseline === "ALLOW").map(t => t.tool),\n'
 '        how_to_read: "blocked_capabilities lists DIRECT calls only. A tool in proposable_capabilities is reachable through nyxa_propose_action; per-call checks (payload, E0, effect radius, replay, rate limit) still decide.",\n'
 '        tools\n    };\n')]
def patch(b: bytes, pin: str = PIN) -> bytes:
    if hashlib.sha256(b).hexdigest() != pin: raise SystemExit("POLICY_MODE_PATCH_REFUSED: input hash")
    t = b.decode()
    for old, new in EDITS:
        if t.count(old) != 1: raise SystemExit("POLICY_MODE_PATCH_REFUSED: anchor")
        t = t.replace(old, new)
    return t.encode()
if __name__ == "__main__":
    out = patch(Path(sys.argv[1]).read_bytes(), *(sys.argv[3:4])); Path(sys.argv[2]).write_bytes(out); print("policy.mode.js", hashlib.sha256(out).hexdigest())
