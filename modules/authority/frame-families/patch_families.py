#!/usr/bin/env python3
"""Frame families increment 1: replace the hard-coded frame family (governed-dev/silicon-dev, nyxa_apply_patch, chatgpt/claude/sophia)
by the root-owned registry (families.mjs; default = today's family, so the install is behaviour-preserving until a registry file is
installed). Display texts and transaction shapes are unchanged, so existing frame pins stay valid. Every edit is anchor- and
count-checked; each input file is hash-pinned. usage: patch_families.py <file-kind> <in> <out> <expected sha256>
kinds: delegationPolicy | delegationV2 | lifecycle | server | framePublisher | publishWorker"""
import hashlib, sys
from pathlib import Path
EDITS = {
 "delegationPolicy": [
  ("const actors = ['chatgpt', 'claude', 'sophia'];\n",
   "import { familyByRoot, validFamilyPath } from './families.mjs';   // frame families registry (data-driven)\n"),
  ("export function frameOperation(policy) {\n  if (!exactFields(policy, policyFields) || policy.schema !== 'nyxa-delegation-frame-v2' ||\n"
   "    !actors.includes(policy.actor) || !Array.isArray(policy.allowedActors) ||\n"
   "    !policy.allowedActors.length || new Set(policy.allowedActors).size !== policy.allowedActors.length ||\n"
   "    policy.allowedActors.some(actor => !actors.includes(actor)) || !policy.allowedActors.includes(policy.actor) ||\n"
   "    policy.action !== 'nyxa_apply_patch' ||\n"
   "    !['governed-dev:/', 'silicon-dev:/'].includes(policy.scopePrefix) ||\n"
   "    policy.scopePrefix !== policy.targetPrefix) throw Error('frame_policy_invalid');\n",
   "export function frameOperation(policy) {\n  const family = policy && typeof policy.scopePrefix === 'string' && policy.scopePrefix.endsWith(':/') ?\n"
   "    familyByRoot(policy.scopePrefix.slice(0, -2)) : undefined;\n"
   "  if (!exactFields(policy, policyFields) || policy.schema !== 'nyxa-delegation-frame-v2' || !family ||\n"
   "    !family.actors.includes(policy.actor) || !Array.isArray(policy.allowedActors) ||\n"
   "    !policy.allowedActors.length || new Set(policy.allowedActors).size !== policy.allowedActors.length ||\n"
   "    policy.allowedActors.some(actor => !family.actors.includes(actor)) || !policy.allowedActors.includes(policy.actor) ||\n"
   "    policy.action !== family.action ||\n"
   "    policy.scopePrefix !== family.scopePrefix ||\n"
   "    policy.scopePrefix !== policy.targetPrefix) throw Error('frame_policy_invalid');\n"),
  ("  if (typeof path !== 'string' || !/^(governed-dev|silicon-dev):\\/[a-zA-Z0-9_.\\/-]*$/.test(path)) return false;\n"
   "  return path.slice(path.indexOf(':/') + 2).split('/').every((part, index, parts) =>\n"
   "    part !== '.' && part !== '..' && (part || index === parts.length - 1));\n",
   "  return validFamilyPath(path);\n"),
 ],
 "delegationV2": [
  ("import { checkFrameTransaction, framePrefix, frameRoute, uuid } from './delegationPolicy.mjs';\n",
   "import { checkFrameTransaction, framePrefix, frameRoute, uuid } from './delegationPolicy.mjs';\nimport { allActors } from './families.mjs';\n"),
  ("  if (!['chatgpt', 'claude', 'sophia'].includes(actor)) return rejected('authenticated_development_actor_required');\n",
   "  if (!allActors().includes(actor)) return rejected('authenticated_development_actor_required');\n"),
 ],
 "lifecycle": [
  ("const FRAME = /^nyxa-dev-frame-v2-(governed-dev|silicon-dev)-(regular|extended)-(chatgpt|claude|sophia)$/;\n",
   "import { frameAllowed } from \"./families.mjs\";\nconst FRAME = { test: (operation) => frameAllowed(operation) };   // frame families registry\n"),
 ],
 "server": [
  ("        if (![\"chatgpt\", \"claude\", \"sophia\"].includes(actor))\n            return toolJsonResult({ error: \"authenticated_development_actor_required\" }, true);\n",
   "        if (!(await import(\"../authority/families.mjs\")).allActors().includes(actor))\n            return toolJsonResult({ error: \"authenticated_development_actor_required\" }, true);\n"),
 ],
 "framePublisher": [
  ("FRAME = re.compile(r'nyxa-dev-frame-v2-(governed-dev|silicon-dev)-(regular|extended)-(chatgpt|claude|sophia)')\n",
   "# frame families: the operation must also have a publisher-owned frame directory with binding.json (trusted_directory) and a pin\nFRAME = re.compile(r'nyxa-dev-frame-v2-[a-z][a-z0-9]{1,15}(-[a-z0-9]{1,15}){0,2}-(regular|extended)-[a-z][a-z0-9]{1,15}')\n"),
 ],
 "publishWorker": [
  ("FRAME = re.compile(r'^nyxa-dev-frame-v2-(governed-dev|silicon-dev)-(regular|extended)-(chatgpt|claude|sophia)$')\n",
   "FRAME = re.compile(r'^nyxa-dev-frame-v2-[a-z][a-z0-9]{1,15}(-[a-z0-9]{1,15}){0,2}-(regular|extended)-[a-z][a-z0-9]{1,15}$')   # + pinned set\n"),
 ],
}
def patch(kind, text):
    for old, new in EDITS[kind]:
        if text.count(old) != 1: raise SystemExit(f"FAMILIES_PATCH_REFUSED: {kind} anchor {old[:50]!r}")
        text = text.replace(old, new)
    return text
if __name__ == "__main__":
    kind, src, dst, pin = sys.argv[1:5]; b = Path(src).read_bytes()
    if pin != "-" and hashlib.sha256(b).hexdigest() != pin: raise SystemExit(f"FAMILIES_PATCH_REFUSED: {kind} input hash")
    out = patch(kind, b.decode()).encode(); Path(dst).write_bytes(out); print(kind, hashlib.sha256(out).hexdigest())
