'use strict';
// Sophia-direct route handler (DRAFT, Dev/Shadow only, not deployed).
// All side-effecting collaborators are injected so the handler provably performs
// exactly one model call and no memory / history / tool writes (see test file).

const DEVICE_RE = /^[0-9a-f]{16,64}$/;
const SESSION_RE = /^[A-Za-z0-9_-]{1,64}$/;

function createSophiaDirect(deps, opts = {}) {
  const o = Object.assign({
    maxMessageChars: 4000, maxTurns: 12, ttlMs: 30 * 60 * 1000,
    maxSessions: 200, timeoutMs: 22000, maxQueuePerSession: 3, serviceUsers: [],
    settleCapMs: 120000, // upper bound for holding a session after a timeout while the provider call is still running
  }, opts);
  const sessions = new Map(); // RAM only: key -> {turns:[{role,content}], touched}
  const now = deps.now || Date.now;
  // Budget/latency use a monotonic clock (a wall-clock step back must not bypass the deadline); injected now() stays the clock for tests.
  const mono = deps.now || (() => Number(process.hrtime.bigint() / 1000000n));

  function sweep() {
    const t = now();
    for (const [k, v] of sessions) if (t - v.touched > o.ttlMs) sessions.delete(k);
    while (sessions.size > o.maxSessions) sessions.delete(sessions.keys().next().value);
  }

  // Per-session serialization (different sessions run in parallel). A waiting request still
  // consumes its own deadline; on timeout it releases its place in the chain without doing work.
  const locks = new Map(); // key -> { tail: Promise, n: number }
  function acquire(key) {
    const l = locks.get(key) || { tail: Promise.resolve(), n: 0 };
    locks.set(key, l);
    l.n++;
    let open; const gate = new Promise(r => { open = r; });
    const prev = l.tail; l.tail = prev.then(() => gate);
    let released = false;
    const done = () => {
      if (released) return; released = true; open(); l.n--;
      if (l.n === 0 && locks.get(key) === l) locks.delete(key);
    };
    return { acquired: prev.then(() => done), done, queued: l.n - 1 };
  }

  async function handler(req, res) {
    const started = mono();
    const user = String(req.user && req.user.name || '').trim();
    if (!user) return res.status(403).json({ ok: false, error: 'authenticated_identity_required' });
    // Device binding is only accepted from the authenticated gateway service identity,
    // never from the client body.
    if (!o.serviceUsers.includes(user)) return res.status(403).json({ ok: false, error: 'service_identity_required' });
    const device = String(req.headers && req.headers['x-nyxa-device'] || '');
    if (!DEVICE_RE.test(device)) return res.status(400).json({ ok: false, error: 'device_binding_invalid' });
    const body = req.body || {};
    for (const f of ['device_id', 'deviceId', 'device']) {
      if (body[f] !== undefined && String(body[f]) !== device) return res.status(400).json({ ok: false, error: 'device_binding_conflict' });
    }
    const sessRaw = String(req.headers && req.headers['x-nyxa-session'] || 'default');
    if (!SESSION_RE.test(sessRaw)) return res.status(400).json({ ok: false, error: 'session_invalid' });
    const message = body.message;
    if (typeof message !== 'string' || !message.trim()) return res.status(400).json({ ok: false, error: 'message_required' });
    if (message.length > o.maxMessageChars) return res.status(413).json({ ok: false, error: 'message_too_long' });

    const key = user + '|' + device + '|' + sessRaw;
    const pending = locks.get(key);
    // A previous call of this session timed out but the provider has not settled: never start a second concurrent model call.
    if (pending && (pending.n >= o.maxQueuePerSession || pending.lingering)) return res.status(429).json({ ok: false, error: 'session_busy' });

    // One deadline from handler entry covering queue wait, memory, bridge and model call.
    const ac = new AbortController();
    let timer;
    const deadline = new Promise((_, rej) => { timer = setTimeout(() => { ac.abort(); rej(new Error('timeout')); }, o.timeoutMs); });
    deadline.catch(() => {});
    const guard = (p) => Promise.race([p, deadline]);
    const lock = acquire(key);
    let model = null, modelSettled = false;
    try {
      try { await guard(lock.acquired); } catch (e) { lock.acquired.then(d => d()); throw e; }
      if (ac.signal.aborted) throw new Error('timeout'); // deadline passed while queued: do no work
      sweep();
      const sess = sessions.get(key) || { turns: [], touched: now() };

      // Read-only context. Memory only when the binding resolves; otherwise fail closed (no memory).
      let memCtx = '';
      let memUser = null;
      try { memUser = deps.resolveMemoryUser ? await guard(Promise.resolve(deps.resolveMemoryUser(device))) : null; }
      catch (e) { if (ac.signal.aborted) throw e; memUser = null; }
      if (memUser) {
        try {
          const mem = deps.getMemories(memUser) || [];
          if (mem.length) memCtx = '\n\n[Memory (read-only, bound user)]:\n' + mem.slice(-20).map(m => '- ' + m).join('\n');
        } catch (_) { memCtx = ''; }
      }
      let evidence;
      try {
        const [ceo, self] = await guard(Promise.all([deps.readBridge('/v1/ceo-context', ac.signal), deps.readBridge('/v1/self-inspect', ac.signal)]));
        evidence = '\n\n[NYXA READ ONLY EVIDENCE GATEWAY; actual server reads]\n' +
          JSON.stringify({ observedAt: new Date(now()).toISOString(), ceo, self }).slice(0, 7200);
      } catch (e) {
        if (ac.signal.aborted) throw e;
        evidence = '\n[NYXA source gateway unavailable: HOLD/UNKNOWN. Do not claim live CEO training or self-model knowledge.]';
      }
      const system = deps.persona.system + (deps.loadAgentContext ? deps.loadAgentContext('sophia') : '') + memCtx + evidence;
      const msgs = sess.turns.concat([{ role: 'user', content: message.trim() }]);

      // Synchronous work above cannot be interrupted by the timer: do not START a model call once the deadline has passed.
      if (ac.signal.aborted || mono() - started >= o.timeoutMs) throw new Error('timeout');
      model = Promise.resolve(deps.callModel(system, msgs, ac.signal));
      model.then(() => { modelSettled = true; }, () => { modelSettled = true; });
      const text = await guard(model);
      if (ac.signal.aborted) return; // late result: no state change, response already handled
      // A model call that overran the deadline synchronously can resolve before the timer fires: check elapsed time BEFORE classifying the result
      // (late empty/failed results are timeouts too) and before committing.
      if (mono() - started >= o.timeoutMs) throw new Error('timeout');
      if (typeof text !== 'string' || !text.trim()) return res.status(502).json({ ok: false, error: 'sophia_empty' });

      // Commit (synchronous): only reached before the deadline, inside the session lock.
      sess.turns = msgs.concat([{ role: 'assistant', content: text }]).slice(-o.maxTurns);
      sess.touched = now();
      sessions.delete(key); sessions.set(key, sess); // re-insert: most recently used last
      sweep(); // enforce maxSessions after insert, evicting the oldest first
      const ts = new Date(now()).toISOString();
      return res.json({
        ok: true, route: 'direct', source: 'NYXA_SOPHIA_BRAIN', latency_ms: mono() - started,
        responses: [{ role: 'assistant', agent: deps.persona.name, agentKey: 'sophia', agentId: deps.persona.id, message: text, timestamp: ts }],
        channels: { control: [{ channel: 'control', stage: 'conversation_response', actor: 'sophia',
          governance: { decision: 'OBSERVE', authority: 'conversation_only', effectAuthorized: false },
          evidence: { responseProduced: true, toolEffectVerified: false } }] },
      });
    } catch (e) {
      const to = (e && e.message === 'timeout') || mono() - started >= o.timeoutMs;
      return res.status(to ? 504 : 502).json({ ok: false, error: to ? 'sophia_timeout' : 'sophia_unavailable' });
    } finally {
      clearTimeout(timer);
      if (model && !modelSettled) {
        // The provider call outlived the deadline and cannot be cancelled by the legacy wrapper: keep the session locked until it
        // settles (bounded by settleCapMs), so the next request of this session cannot run a second model call concurrently.
        // Counter, not a flag: after a cap a second call may start on the same entry; a late release of the first must not clear the second's mark.
        const l = locks.get(key); if (l) l.lingering = (l.lingering || 0) + 1;
        let cap, rel = false;
        const release = () => { if (rel) return; rel = true; clearTimeout(cap); if (l) l.lingering--; lock.done(); };
        cap = setTimeout(release, o.settleCapMs); if (cap.unref) cap.unref();
        model.then(release, release);
      } else lock.done();
    }
  }
  handler._sessions = sessions; // test visibility only
  return handler;
}

module.exports = { createSophiaDirect };
