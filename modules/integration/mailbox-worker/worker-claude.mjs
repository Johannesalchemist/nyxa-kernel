// Claude poller entry (systemd oneshot via timer, User=nyxamcp). Own runtime channel data-claude-worker -> principal "claude"
// (channel map), actor "claude-worker": every transition is recorded with by_channel=data-claude-worker, so the server worker is
// distinguishable in audit from the Claude cloud session (data-claude-epoch-20261106) and the bridge (data-claude-bridge-bound).
// SHADOW BY DEFAULT: only NYXA_CLAUDE_WORKER_LIVE=1 (set in the unit after the shadow acceptance) makes it write. Kill switch: STOP file.
import { pollOnce } from "./workerCore.mjs";
const RT = "/opt/nyxa-governed-memory-mcp-runtime", SPOOL = "/var/lib/nyxa-claude-spool";
const { Client } = await import(`${RT}/node_modules/@modelcontextprotocol/sdk/dist/esm/client/index.js`);
const { StdioClientTransport } = await import(`${RT}/node_modules/@modelcontextprotocol/sdk/dist/esm/client/stdio.js`);
const env = { NYXA_DATA_DIR: `${RT}/data-claude-worker`, NYXA_AGENT_MODE: "draft", NYXA_CONNECTOR_CONFIG: `${RT}/config/connector.chatgpt-dev.json`, PATH: process.env.PATH ?? "/usr/bin:/bin" };
const transport = new StdioClientTransport({ command: "node", args: ["dist/index.js"], cwd: RT, env });
const mcp = new Client({ name: "nyxa-claude-worker", version: "1.0.0" }, { capabilities: {} });
const call = async (name, args) => { const r = await mcp.callTool({ name, arguments: args }); const t = r?.content?.[0]?.text ?? "{}"; try { return JSON.parse(t); } catch { return { raw: t }; } };
const opts = { principal: "claude", actor: "claude-worker", instance: "data-claude-worker", instanceExclusive: false, shadow: process.env.NYXA_CLAUDE_WORKER_LIVE !== "1", killSwitch: `${SPOOL}/STOP`, maxRunsPerDay: 10 };
let code = 0;
try {
  await mcp.connect(transport);
  const client = {
    inbox: async (query) => { const j = await call("toolbox.execute", { name: "nyxa.agent.inbox", input: { query } }); return j?.data?.result ?? { error: { code: j?.error?.code ?? "inbox_call_failed" } }; },
    propose: async (proposal) => call("nyxa_propose_action", { proposal }) };
  const report = await pollOnce({ client, spool: { jobs: `${SPOOL}/jobs`, results: `${SPOOL}/results` }, opts });
  console.log(JSON.stringify({ at: new Date().toISOString(), ...report }));
  if (report.error) code = 3;
} catch (e) { console.log(JSON.stringify({ at: new Date().toISOString(), error: String(e?.code ?? e?.message ?? e).slice(0, 200) })); code = 2; }
finally { await mcp.close().catch(() => undefined); }
process.exit(code);
