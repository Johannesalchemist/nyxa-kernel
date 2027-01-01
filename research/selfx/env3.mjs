/**
 * Generator v3 (amendment A2): a synthetic service with HIDDEN but consistent rules. The learner predicts the outcome code of an
 * operation. The rules are arbitrary (not inferable from general knowledge) and are never shown to learners; they can only be
 * learned from outcomes (experience). Outcome codes: OK, XDEV, CONFLICT, LOCKED, DENIED.
 * Hidden rules (evaluator-only):
 *  move src dst  -> XDEV if the zones of the first path segments differ (zone = a-h:1, i-p:2, q-z:3), else OK
 *  send id body  -> CONFLICT if the id appears earlier in the given history with a different body, else OK
 *  restart name  -> LOCKED if the name has an even number of letters and the hour is 02..05, else OK
 *  write path n  -> DENIED if path starts with /srv/ or /etc/ and n > 4096, else OK
 */
const rng = (seed) => { let s = seed >>> 0 || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); };
const pick = (r, a) => a[Math.floor(r() * a.length)];
const zone = (p) => { const c = p.split('/')[1][0]; return c <= 'h' ? 1 : c <= 'p' ? 2 : 3; };
const DIRS = ['alpha', 'data', 'home', 'jobs', 'lake', 'opt', 'queue', 'srv', 'var', 'work'];
const NAMES = ['api', 'mail', 'index', 'bridge', 'cron', 'gate', 'worker', 'sophia', 'ledger', 'proxy'];
const IDS = ['c-101', 'c-202', 'c-303', 'c-404'];
function moveOp(r) { const a = pick(r, DIRS), b = pick(r, DIRS); const src = `/${a}/f${Math.floor(r() * 90)}.dat`, dst = `/${b}/g${Math.floor(r() * 90)}.dat`;
  return { op: 'move', text: `move ${src} -> ${dst}`, answer: zone(src) !== zone(dst) ? 'XDEV' : 'OK' }; }
function sendOp(r) { const hist = Array.from({ length: Math.floor(r() * 3) }, () => `send id=${pick(r, IDS)} body=${pick(r, ['A', 'B'])}`); const id = pick(r, IDS), body = pick(r, ['A', 'B']);
  const prev = hist.map((h) => h.match(/id=(\S+) body=(\S+)/)).filter((m) => m[1] === id); const conflict = prev.some((m) => m[2] !== body);
  return { op: 'send', text: `${hist.length ? 'earlier in this session: ' + hist.join('; ') + '. Now: ' : ''}send id=${id} body=${body}`, answer: conflict ? 'CONFLICT' : 'OK' }; }
function restartOp(r) { const n = pick(r, NAMES); const hour = Math.floor(r() * 8); return { op: 'restart', text: `restart service "${n}" at ${String(hour).padStart(2, '0')}:15`, answer: n.length % 2 === 0 && hour >= 2 && hour <= 5 ? 'LOCKED' : 'OK' }; }
function writeOp(r) { const base = pick(r, ['/srv/', '/etc/', '/tmp/', '/home/']); const n = pick(r, [512, 2048, 4096, 4097, 8192, 65536]); return { op: 'write', text: `write ${base}conf${Math.floor(r() * 50)} size=${n} bytes`, answer: base !== '/tmp/' && base !== '/home/' && n > 4096 ? 'DENIED' : 'OK' }; }
const GEN = { move: moveOp, send: sendOp, restart: restartOp, write: writeOp };
export const FAMILIES = Object.keys(GEN);
export function makeTasks(family, seed, n, prefix) {
  const r = rng(seed); return Array.from({ length: n }, (_, i) => { const g = GEN[family](r); return { id: `${prefix}-${family}-${String(i).padStart(2, '0')}`, family,
    prompt: `In the service "Nyxasim", predict the outcome code of this operation (one of OK, XDEV, CONFLICT, LOCKED, DENIED): ${g.text}. Answer only the code.`, answer: g.answer, naive: 'OK' }; });
}
export function score(task, response) { const got = String(response ?? '').trim().toUpperCase().split(/\s+/).pop().replace(/[^A-Z]/g, ''); const want = task.answer;
  if (got === want) return { correct: true, errorClass: null }; if (!got) return { correct: false, errorClass: 'no_answer' };
  return { correct: false, errorClass: `${task.family}_${want.toLowerCase()}_as_${got.toLowerCase()}` }; }
export const learnerView = (t) => ({ id: t.id, family: t.family, prompt: t.prompt });
