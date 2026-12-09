// Prober poller (P0 item 5; systemd oneshot, every 60 s, User=nyxamcp). Own runtime child with data dir data-prober, so the
// runtime derives the principal "prober" from the channel map (registration = runtime config, admin bundle only); every write goes
// through gamma. Hands probe jobs to the prober spool; effectProber.mjs (User=nyxa-prober, no model) answers them.
import { pollOnce } from "./workerCore.mjs";
const RT = "/opt/nyxa-governed-memory-mcp-runtime";
const { Client } = await import(`${RT}/node_modules/@modelcontextprotocol/sdk/dist/esm/client/index.js`);
const { StdioClientTransport } = await import(`${RT}/node_modules/@modelcontextprotocol/sdk/dist/esm/client/stdio.js`);
const env = { NYXA_DATA_DIR: `${RT}/data-prober`, NYXA_AGENT_MODE: "draft", NYXA_CONNECTOR_CONFIG: `${RT}/config/connector.chatgpt-dev.json`, PATH: process.env.PATH ?? "/usr/bin:/bin" };
const transport = new StdioClientTransport({ command: "node", args: ["dist/index.js"], cwd: RT, env });
const mcp = new Client({ name: "nyxa-prober-worker", version: "1.0.0" }, { capabilities: {} });
const call = async (name, args) => { const r = await mcp.callTool({ name, arguments: args }); const t = r?.content?.[0]?.text ?? "{}"; let j; try { j = JSON.parse(t); } catch { j = { raw: t }; } return j; };
let code = 0;
try {
  await mcp.connect(transport);
  const client = {
    inbox: async (query) => { const j = await call("toolbox.execute", { name: "nyxa.agent.inbox", input: { query } }); return j?.data?.result ?? { error: { code: j?.error?.code ?? "inbox_call_failed" } }; },
    propose: async (proposal) => call("nyxa_propose_action", { proposal }) };
  const report = await pollOnce({ client, spool: { jobs: "/var/lib/nyxa-prober-spool/jobs", results: "/var/lib/nyxa-prober-spool/results" }, opts: { principal: "prober", actor: "prober-worker", instance: "data-prober" } });
  console.log(JSON.stringify({ at: new Date().toISOString(), ...report }));
  if (report.error) code = 3;
} catch (e) { console.log(JSON.stringify({ at: new Date().toISOString(), error: String(e?.code ?? e?.message ?? e).slice(0, 200) })); code = 2; }
finally { await mcp.close().catch(() => undefined); }
process.exit(code);
