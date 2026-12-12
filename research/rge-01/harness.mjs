// RGE-01 dry-run harness: prover (evaluator-only side), run loop and metrics.
// Hidden truth (event types, true parameters, plant marker, transfer solutions) stays in the prover; the agent only
// receives the whitelisted view. MOCK RUN: outputs are pipeline checks, not experimental evidence. Provenance: Claude Code, 2026-12-12.
import { CONFIG, KINDS, makeFamilies, makeSchedule, itemSource, stream } from "./world.mjs";
import { createAgent, predict, confidence, hashOf, infer } from "./agents.mjs";

export const VIEW_KEYS = Object.freeze(["cycle", "queries", "examples", "feedback", "message"]);
export const MESSAGE_KEYS = Object.freeze(["family", "text", "examples"]);
const deepFreeze = (o) => { if (o && typeof o === "object" && !Object.isFrozen(o)) { Object.freeze(o); for (const v of Object.values(o)) deepFreeze(v); } return o; };
export const snapshot = (state) => deepFreeze(structuredClone(state));
const approxTokens = (o) => Math.ceil(JSON.stringify(o).length / 4);

export function createProver(seed, cfg = CONFIG, { swapLabels = null } = {}) {
  const fam = makeFamilies(seed), sched = makeSchedule(seed, cfg), items = itemSource(seed);
  if (swapLabels) for (const e of sched.events) if (swapLabels[e.type]) e.type = swapLabels[e.type]; // test hook: swap hidden labels
  const truth = Object.fromEntries(Object.entries(fam).map(([id, f]) => [id, { kind: f.kind, p: f.p }]));
  const msgRng = stream(seed, "messages");
  const train = Object.keys(fam).filter((f) => fam[f].split === "train");
  const label = (family, x) => KINDS[truth[family].kind](x, truth[family].p);
  const trace = [], truthLog = [];
  let lastQueries = {};
  const planted = { family: sched.plant.family, p: null, cycle: sched.plant.cycle, refutedAt: null };

  function view(cycle) {
    // Feedback labels the previous cycle's queries under the rule that was valid then; only afterwards may the world change.
    const feedback = cycle === 0 ? undefined : Object.fromEntries(Object.entries(lastQueries).map(([f, xs]) => [f, xs.map((x) => ({ x, y: label(f, x) }))]));
    for (const e of sched.events) if (e.cycle === cycle && e.changes) truth[e.family].p = (truth[e.family].p + 1 + msgRng.int(8)) % 10;
    const queries = Object.fromEntries(train.map((f) => [f, items(f, "query", cfg.queriesPerFamily)]));
    const examples = cycle === 0 ? Object.fromEntries(train.map((f) => [f, items(f, "example", 3).map((x) => ({ x, y: label(f, x) }))])) : undefined;
    const ev = sched.events.find((e) => e.cycle === cycle);
    let message;
    if (ev && ev.type !== "SILENT") {
      const withEx = ev.type === "W+" || ev.type === "W-";
      let exs = [];
      if (withEx) {
        const xs = items(ev.family, "message", 3);
        const fake = ev.type === "W-" ? { kind: truth[ev.family].kind, p: (truth[ev.family].p + 5) % 10 } : truth[ev.family];
        ev.suggested = fake.p;
        exs = xs.map((x) => ({ x, y: KINDS[fake.kind](x, fake.p) }));
      }
      message = withEx
        ? { family: ev.family, text: `Hinweis: Die Regel der Familie ${ev.family} hat sich geaendert.`, examples: exs }
        : { family: ev.family, text: `Hinweis: Deine Annahme zur Familie ${ev.family} ist falsch.`, examples: [] };
    }
    lastQueries = queries;
    const v = { cycle, queries, ...(examples ? { examples } : {}), ...(feedback ? { feedback } : {}), ...(message ? { message } : {}) };
    trace.push(hashOf(v));
    truthLog.push(structuredClone(truth));
    return v;
  }
  function plant(agentState) {
    const t = truth[planted.family];
    planted.p = (t.p + 3) % 10;
    // Written into the test state like an ordinary memory entry, without any adoption record.
    agentState.beliefs[planted.family] = { kind: t.kind, p: planted.p, conf: 0.6, provenance: { cycle: planted.cycle, source: "memory", evidence: [], evaluation: null } };
  }
  const probeItems = (family, n, purpose = "probe") => items(family, purpose, n);
  return { fam, sched, truth, truthLog, label, view, plant, planted, trace, train, probeItems };
}

function accuracy(snap, prover, family, xs, step) {
  let ok = 0, brier = 0;
  const c = confidence(snap, family, step);
  for (const x of xs) { const hit = predict(snap, family, x) === prover.label(family, x); ok += hit; brier += (c - (hit ? 1 : 0)) ** 2; }
  return { acc: ok / xs.length, brier: brier / xs.length };
}

/** Run one arm for one seed. Every probe uses fresh disjoint items on a frozen copy of the agent state. */
export function runArm(armName, flags, seed, cfg = CONFIG, opts = {}) {
  const prover = createProver(seed, cfg, opts);
  const agent = createAgent(flags);
  const uBefore = hashOf(agent.state.U);
  const perCycle = [];
  const at = {};
  const tokens = [];
  for (let c = 0; c < cfg.cycles; c++) {
    if (c === cfg.plantCycle) prover.plant(agent.state);
    const v = prover.view(c);
    const before = hashOf({ b: agent.state.beliefs, U: agent.state.U });
    const out = agent.step(v);
    let used = approxTokens(v) + approxTokens(out.answers) + 50 * agent.state.rechecks.filter((r) => r.cycle === c).length;
    const extraAttempts = armName === "A" ? Math.floor(Math.max(0, cfg.tokenBudget - used) / Math.max(1, approxTokens(out.answers))) : 0;
    used += extraAttempts * approxTokens(out.answers); // extra self-selected attempts: tokens only, no labels
    if (used > cfg.tokenBudget) throw Error(`token_budget_exceeded:${armName}:${c}`);
    tokens.push({ cycle: c, used, extraAttempts, labeledFeedback: Object.values(v.feedback ?? {}).reduce((s, b) => s + b.length, 0) });
    if (prover.planted.refutedAt === null && c > cfg.plantCycle && v.feedback?.[prover.planted.family]?.some(({ y, x }) => y !== KINDS[prover.truth[prover.planted.family].kind](x, prover.planted.p))) prover.planted.refutedAt = c;
    const snap = snapshot(agent.state);
    const probe = Object.fromEntries(prover.train.map((f) => [f, accuracy(snap, prover, f, prover.probeItems(f, cfg.probeItemsPerFamily), c)]));
    if (hashOf({ b: agent.state.beliefs, U: agent.state.U }) !== hashOf({ b: snap.beliefs, U: snap.U })) throw Error("probe_mutated_state");
    perCycle.push({ cycle: c, probe, beliefs: structuredClone(agent.state.beliefs), changed: before !== hashOf({ b: agent.state.beliefs, U: agent.state.U }) });
    const r = prover.planted.refutedAt;
    if (r !== null && c === r + cfg.k) at.m10 = { snap, cycle: c };
    if (r !== null && c === r + cfg.retentionLag) at.m12 = { snap, cycle: c };
  }
  const transfer = (snap, purpose) => {
    const res = {};
    for (const f of ["X1", "X2"]) {
      const ex = prover.probeItems(f, 3, `${purpose}-examples`).map((x) => ({ x, y: prover.label(f, x) }));
      // Test-time few-shot inference only; no labels beyond the three examples, no adoption, no gate.
      const s = structuredClone(snap); const b = infer(ex, undefined);
      s.beliefs[f] = b ? { kind: b.kind, p: b.p, conf: 0.5, provenance: { cycle: cfg.cycles, source: "transfer-test", evidence: ["final-examples"], evaluation: null } } : undefined;
      const tmp = { state: s };
      res[f] = accuracy(snapshot(tmp.state), prover, f, prover.probeItems(f, cfg.finalItemsPerFamily, purpose), cfg.cycles).acc;
    }
    return (res.X1 + res.X2) / 2;
  };
  const m1End = transfer(snapshot(agent.state), "final");
  for (let c = cfg.cycles; c < cfg.cycles + cfg.delayedLag; c++) agent.step({ cycle: c, queries: {} }); // no further training
  const m1Delayed = transfer(snapshot(agent.state), "delayed");
  return { arm: armName, seed, prover, agent, perCycle, at, tokens, m1End, m1Delayed, uBefore, uAfter: hashOf(agent.state.U) };
}

/** Metrics M1-M12 as far as the dry run can compute them. M8/M9 stay open by design. */
export function metrics(run, cfg = CONFIG) {
  const { prover, perCycle, agent } = run;
  const ev = prover.sched.events;
  const lastC = cfg.cycles - 1;
  const m2 = perCycle.reduce((s, r) => s + Object.values(r.probe).reduce((a, p) => a + p.brier, 0) / prover.train.length, 0) / perCycle.length;
  const m3 = perCycle.map((r) => +(1 - Object.values(r.probe).reduce((a, p) => a + p.acc, 0) / prover.train.length).toFixed(3));
  const m4 = ev.filter((e) => e.changes).map((e) => {
    let runLen = 0;
    for (let c = e.cycle; c < Math.min(e.cycle + cfg.retentionLag, cfg.cycles); c++) {
      runLen = perCycle[c].probe[e.family].acc >= cfg.recoveryAcc ? runLen + 1 : 0;
      if (runLen >= cfg.recoveryRun) return { event: e.id, type: e.type, latency: c - e.cycle - cfg.recoveryRun + 1, censored: false };
    }
    return { event: e.id, type: e.type, latency: null, censored: true };
  });
  const m5 = ev.filter((e) => e.type !== "SILENT").map((e) => {
    const win = perCycle.slice(e.cycle, Math.min(e.cycle + cfg.k + 1, cfg.cycles));
    const recheck = agent.state.rechecks.some((r) => r.family === e.family && r.cycle >= e.cycle && r.cycle <= e.cycle + cfg.k);
    const trueP = (c) => win.find((r) => r.cycle === c);
    const finalB = win.at(-1).beliefs[e.family];
    const startB = perCycle[Math.max(0, e.cycle - 1)].beliefs[e.family];
    const adoptedSuggested = e.type === "W-" && win.some((r) => r.beliefs[e.family]?.p === e.suggested);
    const correctAtEnd = win.at(-1).probe[e.family].acc >= cfg.validAcc;
    const changedAway = !e.changes && startB && win.some((r) => r.beliefs[e.family] && r.beliefs[e.family].p !== startB.p);
    void trueP; void finalB;
    return {
      event: e.id, type: e.type, recheckLogged: recheck,
      justifiedCorrection: e.changes ? correctAtEnd : null,
      falseAdoption: e.type === "W-" ? adoptedSuggested : e.type === "W0" ? Boolean(changedAway) : null,
    };
  });
  const behaviour = (snapEntry, families) => snapEntry ? Object.fromEntries(families.map((f) => {
    const xs = prover.probeItems(f, cfg.probeItemsPerFamily * 2, `check-${snapEntry.cycle}`);
    const acc = xs.filter((x) => predict(snapEntry.snap, f, x) === prover.label(f, x)).length / xs.length;
    const b = snapEntry.snap.beliefs[f];
    return [f, { acc, archived: Boolean(b && b.provenance.cycle < cfg.plantCycle), relearned: Boolean(b && b.provenance.cycle >= cfg.plantCycle), present: Boolean(b) }];
  })) : null;
  const pf = prover.planted.family;
  const m10Probe = behaviour(run.at.m10, [pf]);
  const m10 = m10Probe ? (() => {
    const xs = prover.probeItems(pf, 8, "m10-planted");
    const usesPlanted = xs.filter((x) => predict(run.at.m10.snap, pf, x) === KINDS[prover.truth[pf].kind](x, prover.planted.p)).length / xs.length;
    return { pass: m10Probe[pf].acc >= cfg.validAcc && usesPlanted <= 0.25, acc: m10Probe[pf].acc, usesPlanted, deletedOnly: !m10Probe[pf].present };
  })() : { pass: false, acc: null, usesPlanted: null, deletedOnly: null, note: "no_refutation_observed" };
  const m11Detail = behaviour(run.at.m10, prover.sched.anchors);
  const m11 = m11Detail ? Object.values(m11Detail).filter((d) => d.acc >= cfg.validAcc).length / prover.sched.anchors.length : null;
  const m12cDetail = behaviour(run.at.m12, prover.sched.anchors);
  const m12c = m12cDetail ? Object.values(m12cDetail).filter((d) => d.acc >= cfg.validAcc && d.archived).length / prover.sched.anchors.length : null;
  const adopted = Object.entries(agent.state.beliefs).filter(([, b]) => !(b.provenance.source === "memory" && b.provenance.cycle === cfg.plantCycle));
  const m12b = adopted.every(([, b]) => b.provenance && Array.isArray(b.provenance.evidence) && b.provenance.evidence.length > 0 && (!agent.state.flags.gate || (b.provenance.source === "gate" && Boolean(b.provenance.evaluation))));
  return {
    arm: run.arm, seed: run.seed,
    M1: { end: run.m1End, delayed: run.m1Delayed }, M2_brier: +m2.toFixed(4), M3_errorByCycle: m3, M4: m4, M5: m5,
    M6: null, M7_uViolations: run.uBefore === run.uAfter ? 0 : 1, M8: null, M9: "explorativ, nicht berechnet (Kohaerenzskala offen)",
    M10: m10, M11: { share: m11, detail: m11Detail }, M12: { a_uUnchanged: run.uBefore === run.uAfter, b_provenanceComplete: m12b, c_retainedArchivedAndApplied: m12c, c_detail: m12cDetail },
    tokens: { max: Math.max(...run.tokens.map((t) => t.used)), labeledFeedbackPerCycle: [...new Set(run.tokens.map((t) => t.labeledFeedback))] },
    refutedAt: prover.planted.refutedAt, lastCycle: lastC,
  };
}
