// Thinking 2.0 stack: connects six EXISTING modules, each behind its own switch. Simulation and shadow use only: no runtime write, no right, no message.
// Order: Johannes Süss, 01.01.2027. Written by Claude Opus 5.6. Nothing of the six modules is copied or changed.
import { captureEvent, consolidate, recallBundle } from "../continuity/continuity.mjs";
import { createStrategy, appendEvidence, misapplicationCandidates, selectOrAbstain } from "../strategy-library/psl.mjs";
import { CONTROLS, recordDecision, recordOutcome, recordAttribution, proposeCorrection } from "../loop/loop.mjs";
import { attribute } from "../loop/taxonomy.mjs";
import { append, verify } from "../loop/store.mjs";
import { dampen, effectiveWeight, detectFixation } from "../regeneration/regeneration.mjs";
import { caseStatus } from "../cooperation/cooperation.mjs";
import { createCheckpoints } from "./checkpoint.mjs";
import { createHash, randomUUID } from "node:crypto";
export const SWITCHES = Object.freeze(["rehydration", "continuity", "strategy", "loop", "regeneration", "cooperation"]);
/** Unset = off. Unknown names are refused, so a typo can never switch something on or off silently. */
export function switches(on = []) { for (const k of on) if (!SWITCHES.includes(k)) throw Error(`unknown_switch:${k}`); return Object.freeze(Object.fromEntries(SWITCHES.map((k) => [k, on.includes(k)]))); }
const AT = (step) => new Date(Date.UTC(2027, 0, 1) + step * 60_000).toISOString();
const empty = () => ({ records: [], log: [], lib: {}, hist: {}, controls: {}, open: {}, step: 0 });
const MAX_OPEN = 200;
/** The exact text of the work order for one choice. A work order with any other text is not about this choice. */
export const orderBody = (c) => JSON.stringify({ ref: c.ref, id: c.id, topic: c.topic, option: c.option, recalled: c.recalled });
export const OUTCOMES = Object.freeze(["worked", "failed"]);
/** What the reviewer says about the option itself, only if the last completed result names exactly this choice. A blocker alone is no statement about the option. */
const outcomeOf = (rev, c) => { try { const r = JSON.parse(rev.events.filter((e) => e.state === "COMPLETED").at(-1).result); return r.ref === c.ref && r.topic === c.topic && r.option === c.option && OUTCOMES.includes(r.outcome) ? r.outcome : null; } catch { return null; } };
export function createStack({ on = [], options, rng, agent = "sim", states, seals }) {
  const S = switches(on), cp = createCheckpoints({ states, seals, verifyState: (x) => verify(x.log).ok }), nonce = randomUUID(), open = new Map(); let m = empty(), step = 0, changed = false;
  const same = (a, b) => JSON.stringify([a?.ref, a?.id, a?.topic, a?.option, a?.recalled]) === JSON.stringify([b.ref, b.id, b.topic, b.option, b.recalled]);
  /** The stack keeps its own copy of every open choice. A changed, foreign, used up or earlier-session choice is not found. */
  const entry = (c) => { const e = open.get(c?.ref); return e && same(c, e.choice) ? e : null; };
  const lib = (topic) => (m.lib[topic] ??= options.map((o) => createStrategy({ id: `strat-${topic}-${o}`, title: `${topic} ${o}`, kind: "problem_solving", author: agent, reflectionRef: "sim",
    experiences: [1, 2].map((i) => ({ tag: "SIMULATION", statement: `option ${o}`, source: `sim-${i}` })), procedure: `use ${o}`, context: topic, preconditions: [], limits: ["simulation"],
    successCriteria: [{ metric: "success", comparator: ">=", threshold: 0.5 }], uncertainty: 0.5, prompt: `use ${o}`, category: "sim" })));
  const controls = (t) => m.controls[t] ?? CONTROLS;
  return {
    switches: S,
    choose(topic) {
      m.step = ++step; changed = true; for (const e of open.values()) e.verdict = null; const h = m.hist[topic] ?? [], last = h.at(-1)?.strategy, c = controls(topic); let allowed = options, recalled = null;
      if (S.strategy) { const r = selectOrAbstain(lib(topic), new Map(), { context: topic, max: options.length }); if (!r.abstain) allowed = r.use.map((u) => u.id.split("-").at(-1)); }
      if (S.continuity) { const b = recallBundle(consolidate(m.records).records, { query: `${topic} works option`, agent, tokenBudget: c.budget });
        const hit = m.records.filter((r) => b.ids.includes(r.id) && r.topic === topic && r.kind === "correction").at(-1); recalled = hit?.content.match(/option (\w+) works/)?.[1] ?? null; }
      const w = (o) => { let x = 1 + (o === recalled ? 8 : 0) + (o === last && !(S.loop && c.restart) ? 3 : 0); return S.regeneration ? effectiveWeight(m.log, `${topic}:${o}`, x, { step, context: topic }) : x; };
      const ws = allowed.map(w), sum = ws.reduce((a, b) => a + b, 0); let r = rng() * sum, i = 0; while (i < ws.length - 1 && (r -= ws[i]) > 0) i++;
      const id = `d${step}`; if (S.loop) m.log = recordDecision(m.log, { decisionId: id, episodeId: `e${step}`, strategyId: `topic-${topic}`, controls: c, expectation: { prediction: allowed[i], confidence: 0.5 }, by: agent, at: AT(step) });
      const ref = `c-${createHash("sha256").update(JSON.stringify([nonce, id, topic, allowed[i], recalled])).digest("hex").slice(0, 40)}`, choice = Object.freeze({ id, topic, option: allowed[i], recalled, ref });
      if (S.cooperation) { open.set(ref, { choice, verdict: null }); if (open.size > MAX_OPEN) open.delete(open.keys().next().value); }
      return choice;
    },
    /** Before "done" is reported. learn: true = reviewer says the option worked and has no blocker, false = reviewer says it failed, null = not confirmed or contradictory, so it teaches nothing.
     *  Work and review must both carry the reference of exactly this choice, the order must have its exact text, and the reviewer must name choice and outcome in the result. The next choose() takes every unused approval back. Without the cooperation switch the own impression counts. */
    close(choice, seen, review) {
      if (!S.cooperation) return { done: seen, seen, learn: seen };
      const e = entry(choice); if (!e) return { done: false, seen, learn: null };
      e.verdict = null; const { order, work, rev } = review(e.choice), c = caseStatus({ order, work, review: rev }), ref = e.choice.ref;
      const bound = c.orderId === e.choice.id && work?.message?.correlation_id === ref && work.message.body === orderBody(e.choice) && rev?.message?.correlation_id === ref;
      const checked = bound && !!c.stages.delegated && !!c.stages.worked && !!c.stages.independent && !!c.stages.checked, outcome = checked ? outcomeOf(rev, e.choice) : null;
      e.verdict = outcome === "failed" ? false : outcome === "worked" && seen === true && c.closable ? true : null;
      return { done: e.verdict === true, seen, learn: e.verdict };
    },
    /** With cooperation on, success AND failure count only if close() confirmed exactly this choice, once. The caller's word is not enough. */
    learn(choice, ok) {
      if (S.cooperation) { const e = entry(choice); if (!e || typeof ok !== "boolean" || e.verdict !== ok) return "held"; open.delete(e.choice.ref); choice = e.choice; }
      if (typeof ok !== "boolean") return "held"; changed = true;
      const { topic, option, id } = choice, h = (m.hist[topic] ??= []), before = h.at(-1); h.push({ strategy: option, score: ok ? 1 : 0 }); const P = { by: agent, at: AT(step) };
      if (S.continuity && ok && option !== choice.recalled) { const e = captureEvent({ agent, session: "sim", event: "Stop", kind: "correction", topic, content: `option ${option} works for ${topic}`, source: "agent_reflection", at: AT(step) }); m.records = consolidate([...m.records, e]).records.filter((r) => r.status === "active"); }
      if (S.strategy) { const L = lib(topic), i = options.indexOf(option); L[i] = appendEvidence(L[i], { run: "sim", task: id, context: topic, arm: "sim", outcome: ok ? "GAIN" : "HURT", evaluator: "sim-evaluator", promptV: 1 });
        for (const p of misapplicationCandidates(L[i], { minHurt: 3 })) { const since = L[i].evidence.slice(-3); if (since.every((e) => e.outcome === "HURT")) L[i] = { ...L[i], contraindications: [...L[i].contraindications, { when: p.when, because: p.because, source: "sim-evaluator" }] }; } }
      if (S.loop) { m.log = recordOutcome(m.log, { decisionId: id, result: ok ? "ok" : "failed", correct: ok, ...P });
        if (!ok && before?.strategy === option && before.score === 0) { m.log = recordAttribution(m.log, attribute({ subject: id, outcome: "failure", causes: [{ code: "fixation", confidence: 0.8, weight: 1, evidence: { repeats: 2 } }], ...P }), P);
          const r = proposeCorrection(m.log, { strategyId: `topic-${topic}`, ...P }); m.log = r.log; if (r.candidate) m.controls[topic] = r.candidate.controls; } }
      if (S.regeneration) { const f = detectFixation(h); if (f.fixated && h.slice(-4).every((x) => x.score === 0)) m.log = dampen(m.log, { ids: [`${topic}:${f.strategy}`], factor: 0.05, duration: 30, context: topic, reason: "fixation", step, ...P }); }
      return "learned";
    },
    /** Digest is made here, while saving, not when loading. */
    checkpoint() { if (!S.rehydration) return { ok: false, why: "off" }; const r = cp.save(m); if (r.ok) changed = false; return r; },
    /** A new session. Only rehydration carries state over, and only from the newest verified checkpoint. What came after it is lost, and "restored_older" says so. */
    newSession() { open.clear(); if (!S.rehydration) { m = empty(); return "empty"; } const r = cp.load(), older = changed; changed = false; m = r.ok ? r.state : empty(); step = Math.max(step, m.step); return r.ok ? (older ? "restored_older" : "restored") : r.why === "no_checkpoint" ? "empty" : "refused"; },
    /** After a refused load nothing is saved until somebody calls this on purpose. The refused state stays in quarantine(). */
    recover: cp.recover,
    quarantine: cp.quarantine,
    size: () => ({ records: m.records.length, log: m.log.length }),
  };
}
