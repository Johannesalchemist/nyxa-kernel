// usage: node test_families.mjs <dir containing delegationPolicy.patched.mjs + families.mjs>
import assert from 'node:assert/strict'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
const dir = path.resolve(process.argv[2]); const F = await import(path.join(dir, 'families.mjs')); const D = await import(path.join(dir, 'delegationPolicy.patched.mjs'));
const base = { schema: 'nyxa-delegation-frame-v2', approvalClass: 'regular', actor: 'claude', action: 'nyxa_apply_patch', scopePrefix: 'governed-dev:/', targetPrefix: 'governed-dev:/', ttlSeconds: 86400, maxExecutionsPerWindow: 30, maxEffectUnitsPerWindow: 100, maxTotalExecutions: 30, maxTotalEffectUnits: 100, allowedActors: ['chatgpt', 'claude', 'sophia'] };
let n = 0; const t = (name, fn) => { fn(); n++; console.log('ok', name); };
t('default registry = today (regression)', () => {
  for (const r of ['governed-dev', 'silicon-dev']) for (const w of ['regular', 'extended']) for (const a of ['chatgpt', 'claude', 'sophia']) assert.ok(F.frameAllowed(`nyxa-dev-frame-v2-${r}-${w}-${a}`));
  assert.ok(!F.frameAllowed('nyxa-dev-frame-v2-nyxa-diag-regular-claude')); assert.ok(!F.frameAllowed('nyxa-dev-frame-v2-governed-dev-regular-codex'));
  assert.equal(D.frameOperation(base), 'nyxa-dev-frame-v2-governed-dev-regular-claude');
  assert.equal(D.frameOperation({ ...base, scopePrefix: 'silicon-dev:/', targetPrefix: 'silicon-dev:/', approvalClass: 'extended', ttlSeconds: 604800 }), 'nyxa-dev-frame-v2-silicon-dev-extended-claude');
  assert.deepEqual(F.allActors().sort(), ['chatgpt', 'claude', 'sophia']);
});
t('display/transaction shape unchanged (existing pins stay valid)', () => {
  const tx = D.frameTransaction(base, '{}'); assert.match(tx.display, /^Entwicklungsmandat für claude\. nyxa_apply_patch in governed-dev:\/ für 86400 Sekunden/); assert.equal(tx.action, 'nyxa_delegation_frame_issue');
});
const reg = { schema: 'nyxa-frame-families-v1', families: [
  { root: 'governed-dev', action: 'nyxa_apply_patch', scopePrefix: 'governed-dev:/', class: 'development', actors: ['chatgpt', 'claude', 'sophia'] },
  { root: 'silicon-dev', action: 'nyxa_apply_patch', scopePrefix: 'silicon-dev:/', class: 'development', actors: ['chatgpt', 'claude', 'sophia'] },
  { root: 'nyxa-diag', action: 'nyxa_ops_probe', scopePrefix: 'nyxa-diag:/', class: 'diagnostics', actors: ['chatgpt', 'claude', 'codex'] } ] };
t('registry adds a family without code change', () => {
  F._useRegistry(reg);
  assert.ok(F.frameAllowed('nyxa-dev-frame-v2-nyxa-diag-extended-codex')); assert.ok(!F.frameAllowed('nyxa-dev-frame-v2-nyxa-diag-regular-sophia'));
  const diag = { ...base, actor: 'codex', action: 'nyxa_ops_probe', scopePrefix: 'nyxa-diag:/', targetPrefix: 'nyxa-diag:/', allowedActors: ['codex', 'claude'] };
  assert.equal(D.frameOperation(diag), 'nyxa-dev-frame-v2-nyxa-diag-regular-codex');
  assert.ok(D.validEffectPath('nyxa-diag:/receipts')); assert.ok(!D.validEffectPath('nyxa-diag:/../x'));
});
t('no cross-family escalation', () => {
  const bad = [ { action: 'nyxa_apply_patch', scopePrefix: 'nyxa-diag:/', targetPrefix: 'nyxa-diag:/' },     // dev action in diag family
    { actor: 'codex', allowedActors: ['codex'] },                                                         // codex in dev family
    { actor: 'claude', action: 'nyxa_ops_probe', scopePrefix: 'nyxa-diag:/', targetPrefix: 'nyxa-diag:/', allowedActors: ['claude', 'sophia'] },  // derive to non-member
    { scopePrefix: 'nyxa-diag:/', targetPrefix: 'governed-dev:/', action: 'nyxa_ops_probe' },            // target outside scope
    { scopePrefix: 'unknown:/', targetPrefix: 'unknown:/' } ];
  for (const b of bad) assert.throws(() => D.frameOperation({ ...base, ...b }), /frame_policy_invalid/, JSON.stringify(b));
});
t('malformed or untrusted registry fails closed', () => {
  for (const r of [{ ...reg, schema: 'x' }, { ...reg, families: [{ ...reg.families[2], scopePrefix: 'governed-dev:/' }] }, { ...reg, families: [reg.families[0], reg.families[0]] },
    { ...reg, families: [{ ...reg.families[2], extra: 1 }] }, { ...reg, families: [{ ...reg.families[2], actors: ['Codex!'] }] }, { ...reg, families: [{ ...reg.families[2], class: 'root' }] }])
    assert.throws(() => F.validateRegistry(JSON.parse(JSON.stringify(r))));
  for (const r of [{ ...reg, families: [{ ...reg.families[2], root: 'mailbox', scopePrefix: 'mailbox:/' }] },
    { ...reg, families: [{ ...reg.families[0], action: 'nyxa_ops_probe' }] }]) assert.throws(() => F.validateRegistry(JSON.parse(JSON.stringify(r))), /family_root_reserved/);
  const base0 = fs.mkdtempSync('/var/tmp/fam-');   // /var/tmp is world-writable+sticky: parent check must refuse it
  const bad = path.join(base0, 'x.json'); F._resetCache(); assert.throws(() => F.loadFamilies(path.join('/var/tmp', path.basename(base0), 'missing.json')), /families_parent_untrusted/);
  const p = path.join(fs.mkdtempSync('/root/fam-'), 'families.json'); fs.writeFileSync(p, JSON.stringify(reg)); fs.chmodSync(p, 0o666);
  F._resetCache(); assert.throws(() => F.loadFamilies(p), /families_untrusted/);
  fs.chmodSync(p, 0o644); F._resetCache(); assert.equal(F.loadFamilies(p, { owner: process.getuid() }).families.length, 3);
  fs.writeFileSync(p, '{"schema":"nyxa-frame-families-v1","families":[]}'); F._resetCache(); assert.throws(() => F.loadFamilies(p, { owner: process.getuid() }), /families_invalid/);
});
console.log(`${n} tests passed`);
