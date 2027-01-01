/** writes the prompt pack for a set of cells: runs/pack/<cell>/<cond>.b<k>.prompt.txt + manifest with SHA-256 */
import fs from 'node:fs'; import { createHash } from 'node:crypto';
import { buildCell, prompts, SEEDS, LOADS } from './harnessACF.mjs';
const [mapping = 'vowel', loadsArg = 'mixed,trap,srcswap', condArg = 'FULL,STATIC,RANDOM,FIXED,ADAPT,META', perArg = '30'] = process.argv.slice(2);
const conds = condArg.split(','); const per = Number(perArg);
const loads = LOADS.filter((l) => loadsArg.split(',').includes(l.name));
const manifest = [];
for (const seed of SEEDS) for (const load of loads) {
  const cell = buildCell(seed, mapping, load); const dir = `runs/pack/${seed}-${mapping}-${load.name}`; fs.mkdirSync(dir, { recursive: true });
  for (const cond of conds) for (const p of prompts(cell, cond, per)) { const f = `${dir}/${cond}.b${p.batch}.prompt.txt`; fs.writeFileSync(f, p.text);
    manifest.push({ file: f, sha256: createHash('sha256').update(p.text).digest('hex'), chars: p.text.length }); }
}
fs.writeFileSync('runs/pack/MANIFEST.json', JSON.stringify(manifest, null, 1));
console.log(manifest.length, 'prompts;', Math.round(manifest.reduce((s, m) => s + m.chars, 0) / 4), 'approx tokens');
