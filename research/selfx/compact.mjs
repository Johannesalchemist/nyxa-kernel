/** compact learner prompt: shared rule text stated once per family (same information, fewer tokens) */
export function compactTasks(tasks) {
  const lines = []; let lastRules = '';
  for (const t of tasks) {
    let p = t.prompt;
    if (t.family === 'authz') { const [rules, rest] = p.split('\nAction: '); if (rules !== lastRules) { lines.push(`AUTHORITY ${rules} Answer only ALLOW, ESCALATE or DENY.`); lastRules = rules; } p = 'Action: ' + rest.replace(' Answer only ALLOW, ESCALATE or DENY.', ''); }
    if (t.family === 'alloc') { if (lastRules !== 'alloc') { lines.push('ALLOCATION RULE: each party gets the floor of its exact share; the remaining cents go one each to the parties with the largest fractional parts (ties: lower index first); the sum must equal the total. Answer only as comma-separated integers in party order.'); lastRules = 'alloc'; } p = p.replace(/\. Each party gets[\s\S]*$/, '.'); }
    lines.push(`[${t.id}] ${p}`);
  }
  return lines.join('\n');
}
