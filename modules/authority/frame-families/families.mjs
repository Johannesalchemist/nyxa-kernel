/**
 * Frame families registry (data-driven frame-v2). Root-owned /opt/nyxa-authority-v1/families.json, read once per process.
 * Without the file the built-in default reproduces today's hard-coded family exactly (behaviour-preserving install).
 * A family binds: root (frame/scope root), action, scopePrefix (= targetPrefix), actors, and the class (documentation only).
 * Validation is strict; any malformed registry FAILS CLOSED (no family at all), never falls back silently.
 */
import fs from 'node:fs';

export const REGISTRY_PATH = '/opt/nyxa-authority-v1/families.json';
const DEFAULT = Object.freeze({ schema: 'nyxa-frame-families-v1', families: [
  { root: 'governed-dev', action: 'nyxa_apply_patch', scopePrefix: 'governed-dev:/', class: 'development', actors: ['chatgpt', 'claude', 'sophia'] },
  { root: 'silicon-dev', action: 'nyxa_apply_patch', scopePrefix: 'silicon-dev:/', class: 'development', actors: ['chatgpt', 'claude', 'sophia'] },
] });
const NAME = /^[a-z][a-z0-9]{1,15}(-[a-z0-9]{1,15}){0,2}$/, ACTOR = /^[a-z][a-z0-9]{1,15}$/, ACTION = /^nyxa_[a-z0-9_]{2,60}$/;
const CLASSES = new Set(['diagnostics', 'development', 'reversible', 'operations']);

export function validateRegistry(reg) {
  if (!reg || typeof reg !== 'object' || reg.schema !== 'nyxa-frame-families-v1' || !Array.isArray(reg.families) ||
      !reg.families.length || reg.families.length > 32) throw Error('families_invalid');
  const roots = new Set();
  for (const f of reg.families) {
    if (!f || typeof f !== 'object' || Array.isArray(f) || Object.keys(f).sort().join('|') !== 'action|actors|class|root|scopePrefix')
      throw Error('family_fields_invalid');
    if (!NAME.test(f.root) || roots.has(f.root) || !ACTION.test(f.action) || f.scopePrefix !== f.root + ':/' || !CLASSES.has(f.class) ||
        !Array.isArray(f.actors) || !f.actors.length || f.actors.length > 8 || new Set(f.actors).size !== f.actors.length ||
        f.actors.some((a) => !ACTOR.test(a))) throw Error('family_invalid');
    roots.add(f.root);
  }
  return reg;
}

let cache;
export function loadFamilies(path = REGISTRY_PATH, { owner = 0 } = {}) {
  if (cache && cache.path === path) return cache.reg;
  let reg;
  let fd;
  try { fd = fs.openSync(path, fs.constants.O_RDONLY | fs.constants.O_NOFOLLOW); }
  catch (e) { if (e.code === 'ENOENT') { cache = { path, reg: DEFAULT }; return DEFAULT; } throw Error('families_unreadable'); }
  try {
    const st = fs.fstatSync(fd);
    if (!st.isFile() || st.uid !== owner || (st.mode & 0o022) || st.size > 65536) throw Error('families_untrusted');
    reg = validateRegistry(JSON.parse(fs.readFileSync(fd, 'utf8')));
  } finally { fs.closeSync(fd); }
  cache = { path, reg: Object.freeze(reg) };
  return cache.reg;
}
export const _resetCache = () => { cache = undefined; };
/** tests only: install a validated registry as if read from REGISTRY_PATH (never called by production code) */
export const _useRegistry = (reg) => { cache = { path: REGISTRY_PATH, reg: Object.freeze(validateRegistry(reg)) }; };

export const familyByRoot = (root, reg = loadFamilies()) => reg.families.find((f) => f.root === root);
export const allActors = (reg = loadFamilies()) => [...new Set(reg.families.flatMap((f) => f.actors))];
/** frame operation name: nyxa-dev-frame-v2-<root>-<regular|extended>-<actor> */
export function frameAllowed(operation, reg = loadFamilies()) {
  const m = /^nyxa-dev-frame-v2-([a-z0-9-]+)-(regular|extended)-([a-z][a-z0-9]{1,15})$/.exec(String(operation));
  if (!m) return false;
  const f = familyByRoot(m[1], reg);
  return !!f && f.actors.includes(m[3]);
}
export function validFamilyPath(path, reg = loadFamilies()) {
  if (typeof path !== 'string' || !/^[a-z0-9-]+:\/[a-zA-Z0-9_./-]*$/.test(path)) return false;
  const root = path.slice(0, path.indexOf(':/'));
  if (!familyByRoot(root, reg)) return false;
  return path.slice(path.indexOf(':/') + 2).split('/').every((part, index, parts) =>
    part !== '.' && part !== '..' && (part || index === parts.length - 1));
}
