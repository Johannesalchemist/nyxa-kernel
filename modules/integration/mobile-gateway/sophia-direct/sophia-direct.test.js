'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { createSophiaDirect } = require('./sophia-direct');

const DEV_A = 'a'.repeat(64), DEV_B = 'b'.repeat(64);
function mkRes() { const r = { code: 200, body: null, status(c) { r.code = c; return r; }, json(b) { r.body = b; return r; } }; return r; }
function mk(over = {}, opts = {}) {
  const calls = { model: [], orch: 0, mem: 0, write: 0 };
  let t = 1000;
  const deps = Object.assign({
    persona: { name: 'Sophia', id: 'sophia', system: 'SYS' },
    now: () => t,
    callModel: async (sys, msgs) => { calls.model.push({ sys, msgs }); return 'antwort-' + calls.model.length; },
    readBridge: async () => ({ ok: true }),
    getMemories: () => { calls.mem++; return ['m1']; },
    resolveMemoryUser: async () => null,
    loadAgentContext: () => '',
    // anything below must never be invoked by the direct path:
    orchestratorPick: () => { calls.orch++; }, distillMemories: () => { calls.write++; },
    onAgentResponse: () => { calls.write++; }, pushRoomHistory: () => { calls.write++; },
  }, over);
  const h = createSophiaDirect(deps, Object.assign({ serviceUsers: ['gw'], timeoutMs: 50 }, opts));
  const call = (body, { user = 'gw', device = DEV_A, session } = {}) => {
    const res = mkRes();
    const headers = { 'x-nyxa-device': device }; if (session) headers['x-nyxa-session'] = session;
    return h({ user: user && { name: user }, headers, body }, res).then(() => res);
  };
  return { h, call, calls, tick: (ms) => { t += ms; } };
}

test('exactly one model call, no orchestrator, no writes', async () => {
  const { call, calls } = mk();
  const r = await call({ message: 'hallo' });
  assert.equal(r.code, 200); assert.equal(calls.model.length, 1);
  assert.equal(calls.orch, 0); assert.equal(calls.write, 0);
  assert.equal(r.body.responses.length, 1); assert.equal(r.body.responses[0].agentKey, 'sophia');
  assert.equal(r.body.channels.control[0].governance.effectAuthorized, false);
});

test('client-claimed device id in body is ignored; non-service identity rejected', async () => {
  const { call, calls } = mk();
  const r1 = await call({ message: 'x', device_id: DEV_B }, { user: 'someone-else' });
  assert.equal(r1.code, 403); assert.equal(calls.model.length, 0);
  const r2 = await call({ message: 'x' }, { device: 'nothex' });
  assert.equal(r2.code, 400); assert.equal(calls.model.length, 0);
});

test('unauthenticated rejected', async () => {
  const { call } = mk();
  assert.equal((await call({ message: 'x' }, { user: '' })).code, 403);
});

test('device/session isolation: history of A never reaches B', async () => {
  const { call, calls } = mk();
  await call({ message: 'GEHEIM-A' }, { device: DEV_A });
  await call({ message: 'frage B' }, { device: DEV_B });
  assert.ok(!JSON.stringify(calls.model[1].msgs).includes('GEHEIM-A'));
  await call({ message: 'noch mal A' }, { device: DEV_A });
  assert.ok(JSON.stringify(calls.model[2].msgs).includes('GEHEIM-A'));
  await call({ message: 'andere session' }, { device: DEV_A, session: 'other' });
  assert.ok(!JSON.stringify(calls.model[3].msgs).includes('GEHEIM-A'));
});

test('memory fails closed when binding unresolved; read-only when resolved', async () => {
  const a = mk(); await a.call({ message: 'x' });
  assert.equal(a.calls.mem, 0); assert.ok(!a.calls.model[0].sys.includes('Memory'));
  const b = mk({ resolveMemoryUser: async () => 'synthetic-user' }); await b.call({ message: 'x' });
  assert.equal(b.calls.mem, 1); assert.ok(b.calls.model[0].sys.includes('m1')); assert.equal(b.calls.write, 0);
  const c = mk({ resolveMemoryUser: async () => { throw new Error('boom'); } });
  const r = await c.call({ message: 'x' }); assert.equal(r.code, 200); assert.equal(c.calls.mem, 0);
});

test('RAM TTL expiry and restart lose history', async () => {
  const { call, calls, tick } = mk({}, { ttlMs: 1000 });
  await call({ message: 'ALT' });
  tick(2000);
  await call({ message: 'neu' });
  assert.ok(!JSON.stringify(calls.model[1].msgs).includes('ALT'));
  const fresh = mk(); await fresh.call({ message: 'neu' }); // new handler = restart
  assert.equal(fresh.calls.model[0].msgs.length, 1);
});

test('turn and session caps bound memory', async () => {
  const { call, calls, h } = mk({}, { maxTurns: 4, maxSessions: 2 });
  for (let i = 0; i < 5; i++) await call({ message: 'm' + i });
  assert.ok(calls.model[4].msgs.length <= 5);
  for (const d of ['c', 'd', 'e']) await call({ message: 'x' }, { device: d.repeat(16) });
  assert.ok(h._sessions.size <= 2);
});

test('timeout gives 504 within bound; model error gives 502 without leak', async () => {
  const slow = mk({ callModel: () => new Promise(() => {}) });
  const t0 = Date.now(); const r = await slow.call({ message: 'x' });
  assert.equal(r.code, 504); assert.equal(r.body.error, 'sophia_timeout'); assert.ok(Date.now() - t0 < 1000);
  const bad = mk({ callModel: async () => { throw new Error('SECRET-KEY-123'); } });
  const r2 = await bad.call({ message: 'x' });
  assert.equal(r2.code, 502); assert.ok(!JSON.stringify(r2.body).includes('SECRET'));
});

test('bridge outage yields HOLD note, no fabricated evidence', async () => {
  const { call, calls } = mk({ readBridge: async () => { throw new Error('down'); } });
  await call({ message: 'x' });
  assert.ok(calls.model[0].sys.includes('HOLD/UNKNOWN'));
});

test('input validation: empty, non-string, too long', async () => {
  const { call, calls } = mk();
  assert.equal((await call({ message: '  ' })).code, 400);
  assert.equal((await call({ message: 5 })).code, 400);
  assert.equal((await call({ message: 'x'.repeat(4001) })).code, 413);
  assert.equal(calls.model.length, 0);
});
