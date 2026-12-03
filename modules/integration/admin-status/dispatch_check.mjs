// Executes the EXACT nyxa.admin.receipt.status dispatch block from a (patched) server.js against real modules:
// authorised channels (ari, claude) get the four fields; codex and unknown channels are refused.
// usage: node dispatch_check.mjs <server.js> <toolbox-dir> <status-dir> <channel-map.json> <grant-id>
import fs from "node:fs"; import { pathToFileURL } from "node:url";
const [server, toolbox, dir, mapPath, grant] = process.argv.slice(2);
const src = fs.readFileSync(server, "utf8");
const parts = src.split("/*ARS-DISPATCH-BEGIN*/"); if (parts.length !== 2) { console.log("DISPATCH_BLOCK_NOT_UNIQUE"); process.exit(1); }
const block = parts[1].split("/*ARS-DISPATCH-END*/")[0];
const tb = pathToFileURL(toolbox.endsWith("/") ? toolbox : toolbox + "/").href;
const code = block.replaceAll('"./toolbox/', JSON.stringify(tb).slice(0, -1)).replaceAll('"/var/lib/nyxa-admin-status"', JSON.stringify(dir));
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
const run = new AsyncFunction("args", `let result; switch (1) { case 1: { ${code} } } return result;`);
const map = JSON.parse(fs.readFileSync(mapPath, "utf8"));
const call = (channel) => run.call({ __mailboxCtx: async () => ({ channel, principalMap: map }) }, { query: { grant_id: grant } });
const cases = [["data-tunnel-v2", "ok"], ["data-claude-epoch-20261106", "ok"], ["data-codex-worker", "caller_not_permitted"], ["data-unknown-channel", "caller_unauthenticated"]];
let bad = 0;
for (const [ch, want] of cases) {
  if (!(ch in map) && want === "ok") { console.log(`SKIP ${ch} (not in map)`); continue; }
  const r = await call(ch);
  const got = r?.error ? r.error.code : (r && r.grant_id === grant && /^[0-9a-f]{64}$/.test(r.bundle_sha256) && r.status && r.verification && !("bundle_path" in r) ? "ok" : "malformed");
  console.log(`${ch} -> ${got}${got === "ok" ? ` ${r.status}/${r.verification}` : ""}`); if (got !== want) bad++;
}
const mapFail = await run.call({ __mailboxCtx: async () => { throw new Error("untrusted"); } }, { query: { grant_id: grant } });
if (mapFail?.error?.code !== "agent_channel_map_untrusted_or_missing") bad++;
console.log(bad ? "DISPATCH_CHECK_FAILED" : "DISPATCH_CHECK_OK"); process.exit(bad ? 1 : 0);
