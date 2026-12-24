#!/usr/bin/env bash
# Read-only live check on Server B: prints the identity chain, never secrets. Exit 1 on drift.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
node --input-type=module -e '
import fs from "node:fs"; import { resolveChain } from "'"$here"'/identityChain.mjs";
const { loadFamilies } = await import("/opt/nyxa-governed-memory-mcp-runtime/authority/families.mjs");
const y = fs.readFileSync("/opt/tunnel-client/nyxa-readonly.yaml", "utf8");
const transports = [...y.matchAll(/channel:\s*(\S+)\s*\n\s*command:\s*"([^"]+)"/g)].map((m) => ({ name: "openai-tunnel/" + m[1], command: m[2] }));
const r = resolveChain({ channels: JSON.parse(fs.readFileSync("/etc/nyxa-agent-channels.json", "utf8")), transports, families: loadFamilies().families });
console.log(JSON.stringify(r, null, 1)); process.exit(r.ok ? 0 : 1);'
