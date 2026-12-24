// Builds the research store from captured runtime read snapshots (read-only origin). Provenance: Claude Code, WP4/WP8.
import fs from "node:fs"; import { ingestRecall } from "../../modules/cognition/loop/runtimeAdapter.mjs"; import { load, save, verify } from "../../modules/cognition/loop/store.mjs";
const [snap, out = "research/cognitive-loop/store/loop.jsonl"] = process.argv.slice(2);
const log0 = fs.existsSync(out) ? load(out) : [];
const { log, added } = ingestRecall(log0, JSON.parse(fs.readFileSync(snap, "utf8")), { by: "claude:ingest", at: new Date().toISOString() });
save(out, log); console.log(JSON.stringify({ added, ...verify(log) }));
