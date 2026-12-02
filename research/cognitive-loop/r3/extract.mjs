// Extract a run's final answer + audit (tool calls) from a subagent transcript (JSONL). Provenance: Claude Code.
import fs from "node:fs";
export function extract(file) {
  const lines = fs.readFileSync(file, "utf8").trim().split("\n").map((l) => { try { return JSON.parse(l); } catch { return null; } }).filter(Boolean);
  const tools = []; let last = null;
  for (const e of lines) { const c = e.message?.content; if (e.type !== "assistant" || !Array.isArray(c)) continue;
    for (const b of c) { if (b.type === "tool_use" && b.name === "SubagentHandback") { last = b.input?.message ?? ""; continue; } /* the hand-back is the delivery channel, not a tool use */
      if (b.type === "tool_use") tools.push(b.name); if (b.type === "text") last = b.text; } }
  const m = last?.match(/\[[\s\S]*\]/); let answers = null; try { answers = m ? JSON.parse(m[0]) : null; } catch {}
  const reads = tools.filter((t) => t === "Read").length;
  return { tools, clean: tools.length === 1 && reads === 1, answers, parsed: Array.isArray(answers) };
}
if (import.meta.url === `file://${process.argv[1]}`) {
  const T = "/tmp/claude-0/-home-user-nyxa-kernel/0d690fb2-99ab-58b2-8b3d-e11d24894304/tasks/";
  const map = JSON.parse(process.argv[2]); const audit = [];
  for (const [id, run] of Object.entries(map)) { const [ln, cond] = run.split("/"); const x = extract(`${T}${id}.output`);
    const status = !x.clean ? "AUDIT-FAIL" : !x.parsed ? "INCOMPLETE" : "ok";
    if (status === "ok") fs.writeFileSync(`pack/404-vowel-${ln}/${cond}.b0.haiku.raw.json`, JSON.stringify(x.answers));
    audit.push(`404-vowel-${ln} ${cond} ${status} tools=${x.tools.join(",")} n=${x.answers?.length ?? 0}`); }
  fs.appendFileSync("AUDIT-haiku.txt", audit.join("\n") + "\n"); console.log(audit.join("\n"));
}
