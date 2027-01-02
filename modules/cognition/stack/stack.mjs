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
export const SWITCHES = Object.freeze(["rehydration", "continuity", "strategy", "loop", "regeneration", "cooperation"]);
/** Unset = off. Unknown names are refused, so a typo can never switch something on or off silently. */
export function switches(on = []) { for (const k of on) if (!SWITCHES.includes(k)) throw Error(`unknown_switch:${k}`); return Object.freeze(Object.fromEntries(SWITCHES.map((k) => [k, on.includes(k)]))); }
const AT = (step) => new Date(Date.UTC(2027, 0, 1) + step * 60_000).toISOString();
const empty = () => ({ records: [], log: [], lib: {}, hist: {}, controls: {}, open: {} });
export function createStack({ on = [], options, rng, agent = "sim", states, seals }) {
  const S = switches(on), cp = createCheckpoints({ states, seals, verifyState: (x) => verify(x.log).ok }), verdicts = new Map(); let m = empty(), step = 0, changed = false;
  const key = (c) => JSON.stringify([c.id, c.topic, c.option]);
  const lib = (topic) => (m.lib[topic] ??= options.map((o) => createStrategy({ id: `strat-${topic}-${o}`, title: `${topic} ${o}`, kind: "problem_solving", author: agent, reflectionRef: "sim",
    experiences: [1, 2].map((i) => ({ tag: "SIMULATION", statement: `option ${o}`, source: `sim-${i}` })), procedure: `use ${o}`, context: topic, preconditions: [], limits: ["simulation"],
    successCriteria: [{ metric: "success", comparator: ">=", threshold: 0.5 }], uncertainty: 0.5, prompt: `use ${o}`, category: "sim" })));
  const controls = (t) => m.controls[t] ?? CONTROLS;
  return {
    switches: S,
    choose(topic) {
      step++; changed = true; const h = m.hist[topic] ?? [], last = h.at(-1)?.strategy, c = controls(topic); let allowed = options, recalled = null;
      if (S.strategy) { const r = selectOrAbstain(lib(topic), new Map(), { context: topic, max: options.length }); if (!r.abstain) allowed = r.use.map((u) => u.id.split("-").at(-1)); }
      if (S.continuity) { const b = recallBundle(consolidate(m.records).records, { query: `${topic} works option`, agent, tokenBudget: c.budget });
        const hit = m.records.filter((r) => b.ids.includes(r.id) && r.topic === topic && r.kind === "correction").at(-1); recalled = hit?.content.match(/option (\w+) works/)?.[1] ?? null; }
      const w = (o) => { let x = 1 + (o === recalled ? 8 : 0) + (o === last && !(S.loop && c.restart) ? 3 : 0); return S.regeneration ? effectiveWeight(m.log, `${topic}:${o}`, x, { step, context: topic }) : x; };
      const ws = allowed.map(w), sum = ws.reduce((a, b) => a + b, 0); let r = rng() * sum, i = 0; while (i < ws.length - 1 && (r -= ws[i]) > 0) i++;
      const id = `d${step}`; if (S.loop) m.log = recordDecision(m.log, { decisionId: id, episodeId: `e${step}`, strategyId: `topic-${topic}`, controls: c, expectation: { prediction: allowed[i], confidence: 0.5 }, by: agent, at: AT(step) });
      return { id, topic, option: allowed[i], recalled };
    },
    /** Before "done" is reported. learn: true = reviewed and passed, false = failed, null = nobody independent has checked it, so it teaches nothing. Without the cooperation switch the own impression counts. */
    close(choice, seen, review) {
      if (!S.cooperation) return { done: seen, seen, learn: seen };
      const { order, work, rev } = review(choice), c = caseStatus({ order, work, review: rev }), about = c.orderId === choice.id, checked = about && !!c.stages.independent && !!c.stages.checked;
      const learn = seen !== true ? false : about && c.closable ? true : checked && c.review.blockers > 0 ? false : null;
      verdicts.set(key(choice), learn); return { done: learn === true, seen, learn };
    },
    /** With cooperation on, success counts only if close() approved exactly this choice, once. The caller's word is not enough. */
    learn(choice, ok) {
      if (S.cooperation) { const k = key(choice), v = verdicts.get(k); verdicts.delete(k); if (ok === true && v !== true) return "held"; }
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
    newSession() { verdicts.clear(); if (!S.rehydration) { m = empty(); return "empty"; } const r = cp.load(), older = changed; changed = false; m = r.ok ? r.state : empty(); return r.ok ? (older ? "restored_older" : "restored") : r.why === "no_checkpoint" ? "empty" : "refused"; },
    quarantine: cp.quarantine,
    size: () => ({ records: m.records.length, log: m.log.length }),
  };
}
