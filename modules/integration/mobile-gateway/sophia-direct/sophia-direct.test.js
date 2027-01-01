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
    getMemories: (u) => { calls.mem++; (calls.memArgs = calls.memArgs || []).push(u); return ['m1']; },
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
  assert.equal(b.calls.mem, 1); assert.deepEqual(b.calls.memArgs, ['synthetic-user']); assert.ok(b.calls.model[0].sys.includes('m1')); assert.equal(b.calls.write, 0);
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

test('restart isolated: same options, history still valid, new instance forgets it', async () => {
  const a = mk({}, { ttlMs: 60000 });
  await a.call({ message: 'BLEIBT-NICHT' }); await a.call({ message: 'zweite' });
  assert.ok(JSON.stringify(a.calls.model[1].msgs).includes('BLEIBT-NICHT')); // history valid in old instance
  const b = mk({}, { ttlMs: 60000 }); // identical options = simulated restart
  await b.call({ message: 'nach neustart' });
  assert.ok(!JSON.stringify(b.calls.model[0].msgs).includes('BLEIBT-NICHT'));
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
  assert.ok(!calls.model[0].sys.includes('EVIDENCE GATEWAY'), 'no evidence block when bridge is down');
  assert.ok(!calls.model[0].sys.includes('"ceo"'));
});

test('input validation: empty, non-string, too long', async () => {
  const { call, calls } = mk();
  assert.equal((await call({ message: '  ' })).code, 400);
  assert.equal((await call({ message: 5 })).code, 400);
  assert.equal((await call({ message: 'x'.repeat(4001) })).code, 413);
  assert.equal(calls.model.length, 0);
});

// ---- Codex review findings (reproduced first, see commit message) ----
const sleep = (ms) => new Promise(r => setTimeout(r, ms));

test('same session is serialized: parallel requests keep both turns, never concurrent model calls', async () => {
  let active = 0, maxActive = 0; const seen = [];
  const { call } = mk({ callModel: async (sys, msgs) => { active++; maxActive = Math.max(maxActive, active); seen.push(msgs.map(m => m.content)); await sleep(20); active--; return 'ant-' + seen.length; } }, { timeoutMs: 2000 });
  const [r1, r2] = await Promise.all([call({ message: 'eins' }), call({ message: 'zwei' })]);
  assert.equal(r1.code, 200); assert.equal(r2.code, 200); assert.equal(maxActive, 1);
  const second = seen[1].join('|'); assert.ok(second.includes('eins') && second.includes('ant-1') && second.includes('zwei'), 'second call sees first turn');
  const r3 = await call({ message: 'drei' }); assert.equal(r3.code, 200);
  const third = seen[2].join('|'); assert.ok(third.includes('eins') && third.includes('zwei') && third.includes('ant-2'), 'no lost update');
});

test('different sessions run in parallel', async () => {
  let active = 0, maxActive = 0;
  const { call } = mk({ callModel: async () => { active++; maxActive = Math.max(maxActive, active); await sleep(30); active--; return 'ok'; } }, { timeoutMs: 2000 });
  await Promise.all([call({ message: 'a' }, { device: DEV_A }), call({ message: 'b' }, { device: DEV_B }), call({ message: 'c' }, { device: DEV_A, session: 's2' })]);
  assert.equal(maxActive, 3);
});

test('queue bound per session gives 429 and does not call the model', async () => {
  let n = 0; const { call } = mk({ callModel: async () => { n++; await sleep(40); return 'ok'; } }, { timeoutMs: 2000, maxQueuePerSession: 2 });
  const rs = await Promise.all([1, 2, 3, 4].map(i => call({ message: 'm' + i })));
  assert.deepEqual(rs.map(r => r.code).sort(), [200, 200, 429, 429]); assert.equal(n, 2);
});

test('deadline counts queue wait: both time out, late result changes nothing, chain is freed', async () => {
  const aborted = []; let n = 0;
  const { call, calls } = mk({ callModel: async (sys, msgs, signal) => { n++; const me = n; calls.model.push({ me, msgs }); const txt = msgs[msgs.length - 1].content; await sleep(txt === 'langsam' ? 120 : txt === 'wartet' ? 200 : 1); aborted.push([me, signal.aborted]); return 'ok' + me; } }, { timeoutMs: 60, maxQueuePerSession: 5 });   // sleeps by message, not by call number: a late waiter must not start a call at all
  const [a, b] = await Promise.all([call({ message: 'langsam' }), call({ message: 'wartet' })]);
  assert.equal(a.code, 504); assert.equal(b.code, 504);
  await sleep(300);
  assert.ok(aborted.every(([, ab]) => ab === true), 'every provider call that outlived its deadline was aborted');
  const c = await call({ message: 'danach' }); assert.equal(c.code, 200);
  const last = calls.model[calls.model.length - 1]; // history of the new request holds no late turn
  assert.ok(!JSON.stringify(last.msgs).includes('langsam') && !JSON.stringify(last.msgs).includes('wartet') && !JSON.stringify(last.msgs).includes('ok1'));
});

test('hanging bridge or memory resolution cannot exceed the deadline', async () => {
  for (const over of [{ readBridge: () => new Promise(() => {}) }, { resolveMemoryUser: () => new Promise(() => {}) }]) {
    const { call, calls } = mk(over, { timeoutMs: 40 });
    const t0 = Date.now(); const r = await call({ message: 'x' });
    assert.equal(r.code, 504); assert.ok(Date.now() - t0 < 400); assert.equal(calls.model.length, 0);
  }
});

test('AbortSignal reaches the provider on timeout', async () => {
  let sig; const { call } = mk({ callModel: (s, m, signal) => { sig = signal; return new Promise(() => {}); } }, { timeoutMs: 30 });
  const r = await call({ message: 'x' }); assert.equal(r.code, 504); assert.equal(sig.aborted, true);
});

test('late model result after 504 changes neither history nor response', async () => {
  let release; let n = 0; const gate = new Promise(r => { release = r; });
  const { call, calls } = mk({ callModel: async (sys, msgs) => { n++; if (n === 1) { await gate; return 'SPAET'; } calls.model.push({ sys, msgs }); return 'neu'; } }, { timeoutMs: 30 });
  const r1 = await call({ message: 'verspaetet' }); assert.equal(r1.code, 504);
  release(); await sleep(20);
  assert.equal(r1.body.ok, false); assert.equal(r1.body.responses, undefined);
  const r2 = await call({ message: 'naechste' }); assert.equal(r2.code, 200);
  const hist = JSON.stringify(calls.model[0].msgs); assert.ok(!hist.includes('SPAET') && !hist.includes('verspaetet'));
});

test('header/body device conflict is rejected before any work; matching body id is accepted', async () => {
  const { call, calls } = mk();
  for (const f of ['device_id', 'deviceId', 'device']) {
    const r = await call({ message: 'x', [f]: DEV_B }, { device: DEV_A }); assert.equal(r.code, 400); assert.equal(r.body.error, 'device_binding_conflict');
  }
  assert.equal(calls.model.length, 0);
  assert.equal((await call({ message: 'x', device_id: DEV_A }, { device: DEV_A })).code, 200);
});

test('auth binding: a non-service identity cannot reach memory or the model even with a valid device header', async () => {
  const { call, calls } = mk({ resolveMemoryUser: async () => 'u' });
  const r = await call({ message: 'x' }, { user: 'evil' });
  assert.equal(r.code, 403); assert.equal(calls.mem, 0); assert.equal(calls.model.length, 0);
});

test('after a 504 the session stays locked until the provider settles: no concurrent second model call', async () => {
  let release; const gate = new Promise(r => { release = r; }); let started = 0, active = 0, maxActive = 0;
  const { call } = mk({ callModel: async () => { started++; active++; maxActive = Math.max(maxActive, active); try { if (started === 1) await gate; return 'ok' + started; } finally { active--; } } }, { timeoutMs: 30 });
  const r1 = await call({ message: 'haengt' }); assert.equal(r1.code, 504);
  const r2 = await call({ message: 'zweiter versuch' }); assert.equal(r2.code, 429); assert.equal(r2.body.error, 'session_busy');
  assert.equal(started, 1, 'no second provider call while the first is still running');
  release(); await sleep(20);
  const r3 = await call({ message: 'danach' }); assert.equal(r3.code, 200);
  assert.equal(maxActive, 1);
});

test('a lingering session does not block other sessions or devices', async () => {
  let n = 0; const { call } = mk({ callModel: () => { n++; return n === 1 ? new Promise(() => {}) : Promise.resolve('ok'); } }, { timeoutMs: 30, settleCapMs: 5000 });
  assert.equal((await call({ message: 'x' }, { session: 's1' })).code, 504);
  assert.equal((await call({ message: 'y' }, { session: 's2' })).code, 200);
  assert.equal((await call({ message: 'z' }, { device: DEV_B, session: 's1' })).code, 200);
});

test('a provider call that never settles releases the session after settleCapMs', async () => {
  let n = 0; const { call } = mk({ callModel: () => { n++; return n === 1 ? new Promise(() => {}) : Promise.resolve('ok'); } }, { timeoutMs: 20, settleCapMs: 60 });
  assert.equal((await call({ message: 'x' })).code, 504);
  assert.equal((await call({ message: 'y' })).code, 429);
  await sleep(100);
  assert.equal((await call({ message: 'z' })).code, 200); assert.equal(n, 2);
});

test('late settle of the first provider call after a cap does not clear the second lingering call', async () => {
  const gates = []; let n = 0;
  const { call } = mk({ callModel: () => { n++; return n > 2 ? Promise.resolve('ok') : new Promise(r => gates.push(() => r('ok'))); } }, { timeoutMs: 60, settleCapMs: 30 });
  const pa = call({ message: 'a' });                                 // provider 1 hangs, 504 at ~60ms, cap releases at ~90ms
  await sleep(40);
  const pb = call({ message: 'b' });                                 // queued behind a in the same lock entry, starts after the cap
  assert.equal((await pa).code, 504);
  assert.equal((await pb).code, 504); assert.equal(n, 2, 'b started its own provider call after the cap and is now lingering');
  gates[0](); await sleep(20);                                       // provider 1 settles late: must not clear the mark of provider 2
  const r3 = await call({ message: 'c' });
  assert.equal(r3.code, 429, 'provider 2 is still running: the session must stay busy'); assert.equal(n, 2);
  gates[1](); await sleep(20);
  assert.equal((await call({ message: 'd' })).code, 200);
});

test('a model call that overruns the deadline synchronously and resolves first does not commit the turn', async () => {
  let tk; const { h, call, tick } = mk({ callModel: async () => { tk(500); return 'zu spaet'; } }, { timeoutMs: 50 });
  tk = tick;
  const r = await call({ message: 'x' }); assert.equal(r.code, 504); assert.equal(r.body.error, 'sophia_timeout');
  assert.equal(h._sessions.size, 0, 'no session state after a late result');
});

test('synchronous context work that overruns the deadline never starts a model call', async () => {
  let ctl; const { call, calls, tick } = mk({ loadAgentContext: () => { tick(500); return ''; } }, { timeoutMs: 50 });
  const r = await call({ message: 'x' }); assert.equal(r.code, 504); assert.equal(calls.model.length, 0);
});

// Codex v7 findings: (1) wall-clock step back must not bypass the budget (monotonic clock); (2) late empty/throwing results are timeouts, not 502.
const busy = (ms) => { const e = performance.now() + ms; while (performance.now() < e); };
test('a wall-clock step back during a blocking model call does not bypass the deadline (monotonic budget)', async () => {
  const real = Date.now; let off = 0; Date.now = () => real() + off;
  try {
    const { h, call } = mk({ now: undefined, callModel: async () => { busy(75); off = -1000; return 'gueltig'; } }, { timeoutMs: 50 });
    const r = await call({ message: 'x' }); assert.equal(r.code, 504); assert.equal(r.body.error, 'sophia_timeout'); assert.equal(h._sessions.size, 0);
  } finally { Date.now = real; }
});
for (const [name, cm] of [['empty result', async () => { busy(75); return ''; }], ['throwing call', () => { busy(75); throw new Error('boom'); }]]) {
  test(`a late ${name} after the deadline is a timeout (504), not a 502 classification`, async () => {
    const { h, call } = mk({ now: undefined, callModel: cm }, { timeoutMs: 50 });
    const r = await call({ message: 'x' }); assert.equal(r.code, 504); assert.equal(r.body.error, 'sophia_timeout'); assert.equal(h._sessions.size, 0);
  });
}
test('a fast empty result and a fast failure keep their 502 classes (no timeout masking)', async () => {
  let a = mk({ now: undefined, callModel: async () => '' }, { timeoutMs: 5000 }); let r = await a.call({ message: 'x' }); assert.equal(r.code, 502); assert.equal(r.body.error, 'sophia_empty');
  a = mk({ now: undefined, callModel: async () => { throw new Error('boom'); } }, { timeoutMs: 5000 }); r = await a.call({ message: 'x' }); assert.equal(r.code, 502); assert.equal(r.body.error, 'sophia_unavailable');
});
