'use strict';
// Sophia-direct route handler (DRAFT, Dev/Shadow only, not deployed).
// All side-effecting collaborators are injected so the handler provably performs
// exactly one model call and no memory / history / tool writes (see test file).

const DEVICE_RE = /^[0-9a-f]{16,64}$/;
const SESSION_RE = /^[A-Za-z0-9_-]{1,64}$/;

function createSophiaDirect(deps, opts = {}) {
  const o = Object.assign({
    maxMessageChars: 4000, maxTurns: 12, ttlMs: 30 * 60 * 1000,
    maxSessions: 200, timeoutMs: 22000, serviceUsers: [],
  }, opts);
  const sessions = new Map(); // RAM only: key -> {turns:[{role,content}], touched}
  const now = deps.now || Date.now;

  function sweep() {
    const t = now();
    for (const [k, v] of sessions) if (t - v.touched > o.ttlMs) sessions.delete(k);
    while (sessions.size > o.maxSessions) sessions.delete(sessions.keys().next().value);
  }

  async function handler(req, res) {
    const started = now();
    const user = String(req.user && req.user.name || '').trim();
    if (!user) return res.status(403).json({ ok: false, error: 'authenticated_identity_required' });
    // Device binding is only accepted from the authenticated gateway service identity,
    // never from the client body.
    if (!o.serviceUsers.includes(user)) return res.status(403).json({ ok: false, error: 'service_identity_required' });
    const device = String(req.headers && req.headers['x-nyxa-device'] || '');
    if (!DEVICE_RE.test(device)) return res.status(400).json({ ok: false, error: 'device_binding_invalid' });
    const sessRaw = String(req.headers && req.headers['x-nyxa-session'] || 'default');
    if (!SESSION_RE.test(sessRaw)) return res.status(400).json({ ok: false, error: 'session_invalid' });
    const message = req.body && req.body.message;
    if (typeof message !== 'string' || !message.trim()) return res.status(400).json({ ok: false, error: 'message_required' });
    if (message.length > o.maxMessageChars) return res.status(413).json({ ok: false, error: 'message_too_long' });

    sweep();
    const key = user + '|' + device + '|' + sessRaw;
    const sess = sessions.get(key) || { turns: [], touched: now() };

    // Read-only context. Memory only when the binding resolves; otherwise fail closed (no memory).
    let memCtx = '';
    try {
      const memUser = deps.resolveMemoryUser ? await deps.resolveMemoryUser(device) : null;
      if (memUser) {
        const mem = deps.getMemories(memUser) || [];
        if (mem.length) memCtx = '\n\n[Memory (read-only, bound user)]:\n' + mem.slice(-20).map(m => '- ' + m).join('\n');
      }
    } catch (_) { memCtx = ''; }
    let evidence;
    try {
      const [ceo, self] = await Promise.all([deps.readBridge('/v1/ceo-context'), deps.readBridge('/v1/self-inspect')]);
      evidence = '\n\n[NYXA READ ONLY EVIDENCE GATEWAY; actual server reads]\n' +
        JSON.stringify({ observedAt: new Date(now()).toISOString(), ceo, self }).slice(0, 7200);
    } catch (_) {
      evidence = '\n[NYXA source gateway unavailable: HOLD/UNKNOWN. Do not claim live CEO training or self-model knowledge.]';
    }
    const system = deps.persona.system + (deps.loadAgentContext ? deps.loadAgentContext('sophia') : '') + memCtx + evidence;
    const msgs = sess.turns.concat([{ role: 'user', content: message.trim() }]);

    const ac = new AbortController();
    let timer;
    const timeout = new Promise((_, rej) => { timer = setTimeout(() => { ac.abort(); rej(new Error('timeout')); }, o.timeoutMs); });
    let text;
    try {
      text = await Promise.race([deps.callModel(system, msgs, ac.signal), timeout]);
    } catch (e) {
      return res.status(e && e.message === 'timeout' ? 504 : 502)
        .json({ ok: false, error: e && e.message === 'timeout' ? 'sophia_timeout' : 'sophia_unavailable' });
    } finally { clearTimeout(timer); }
    if (typeof text !== 'string' || !text.trim()) return res.status(502).json({ ok: false, error: 'sophia_empty' });

    sess.turns = msgs.concat([{ role: 'assistant', content: text }]).slice(-o.maxTurns);
    sess.touched = now();
    sessions.delete(key); sessions.set(key, sess); // re-insert: most recently used last
    sweep(); // enforce maxSessions after insert, evicting the oldest first
    const ts = new Date(now()).toISOString();
    return res.json({
      ok: true, route: 'direct', source: 'NYXA_SOPHIA_BRAIN', latency_ms: now() - started,
      responses: [{ role: 'assistant', agent: deps.persona.name, agentKey: 'sophia', agentId: deps.persona.id, message: text, timestamp: ts }],
      channels: { control: [{ channel: 'control', stage: 'conversation_response', actor: 'sophia',
        governance: { decision: 'OBSERVE', authority: 'conversation_only', effectAuthorized: false },
        evidence: { responseProduced: true, toolEffectVerified: false } }] },
    });
  }
  handler._sessions = sessions; // test visibility only
  return handler;
}

module.exports = { createSophiaDirect };
