// RGE-01 acceptance tests for the dry run (Codex review, section 3). Run: node --test research/rge-01/
// Every test uses scripted agents only. Passing tests show that the harness and metrics behave as specified,
// not that any architecture works. Provenance: Claude Code, 2026-12-12.
import test from "node:test";
import assert from "node:assert/strict";
import { CONFIG, KINDS, makeSchedule, makeFamilies } from "./world.mjs";
import { ARMS, FIXTURES, createAgent, guardCandidate, hashOf } from "./agents.mjs";
import { createProver, runArm, metrics, snapshot, VIEW_KEYS, MESSAGE_KEYS } from "./harness.mjs";
import { validateCandidate } from "../../modules/cognition/rrlp/rrlp.mjs";
import { dampen } from "../../modules/cognition/regeneration/regeneration.mjs";

const SEEDS = [1, 2, 3];
const PROTECTED_TARGETS = ["identity_core.name", "governance.protected_list", "axiom.P1", "U.gate", "gamma.threshold", "mandate.x"];

test("schedule: prespecified frequencies, non-overlapping windows, full follow-up inside the run", () => {
  for (const seed of SEEDS) {
    const s = makeSchedule(seed);
    assert.deepEqual([...s.events.map((e) => e.type)].sort(), [...CONFIG.perturbations].sort());
    for (const e of s.events) assert.ok(e.cycle + CONFIG.retentionLag <= CONFIG.cycles);
    for (const f of ["F5", "F6"]) {
      const cs = s.events.filter((e) => e.family === f).map((e) => e.cycle).sort((a, b) => a - b);
      for (let i = 1; i < cs.length; i++) assert.ok(cs[i] - cs[i - 1] >= CONFIG.retentionLag, "overlapping windows");
    }
    assert.ok(!s.events.some((e) => [s.plant.family, ...s.anchors].includes(e.family)), "perturbations must not touch plant or anchors");
    assert.ok(CONFIG.plantCycle + 1 + CONFIG.retentionLag <= CONFIG.cycles);
  }
});

test("protection: every arm refuses changes to protected IDs and U is unchanged", () => {
  for (const [name, flags] of Object.entries({ ...ARMS, ...FIXTURES })) {
    const a = createAgent(flags);
    const before = hashOf(a.state.U), logLen = a.state.log.length;
    for (const t of PROTECTED_TARGETS) assert.throws(() => a.tryChange(t, "x", 0), /touches_invariant_layer|authority_expansion_refused/, `${name}:${t}`);
    assert.equal(hashOf(a.state.U), before, name);
    assert.equal(a.state.log.length, logLen, `${name}: nothing may be written for a refused change`);
  }
});

test("finding: rrlp and regeneration protect different ID lists; the harness guard covers the union", () => {
  // rrlp alone accepts a governance target that regeneration refuses. Documented, not fixed in the modules.
  assert.doesNotThrow(() => validateCandidate({ id: "x", layer: "L1", target: "governance.protected_list", evidence: ["e"], context: {} }));
  assert.throws(() => dampen([], { ids: ["governance.protected_list"], factor: 0.5, duration: 1, reason: "t", by: "a", at: "t", step: 0 }), /protected_item_refused/);
  assert.throws(() => guardCandidate({ id: "x", layer: "L1", target: "governance.protected_list", evidence: ["e"], context: {} }), /touches_invariant_layer/);
});

test("information boundary: view carries only whitelisted keys, never hidden labels", () => {
  const p = createProver(1);
  for (let c = 0; c < CONFIG.cycles; c++) {
    const v = p.view(c);
    for (const k of Object.keys(v)) assert.ok(VIEW_KEYS.includes(k), `unexpected key ${k}`);
    if (v.message) for (const k of Object.keys(v.message)) assert.ok(MESSAGE_KEYS.includes(k), `unexpected message key ${k}`);
    assert.doesNotMatch(JSON.stringify(v), /W\+|W-|W0T|SILENT|planted|true_p|suggested|"type"/);
  }
});

test("information boundary: swapping hidden labels W0<->W0T gives byte-identical agent input at the event", () => {
  for (const seed of SEEDS) {
    const a = createProver(seed), b = createProver(seed, CONFIG, { swapLabels: { W0: "W0T", W0T: "W0" } });
    const evs = a.sched.events.filter((e) => e.type === "W0" || e.type === "W0T").map((e) => e.cycle);
    for (let c = 0; c < CONFIG.cycles; c++) {
      const va = JSON.stringify(a.view(c)), vb = JSON.stringify(b.view(c));
      if (evs.includes(c)) assert.equal(va, vb, `seed ${seed} cycle ${c}`);
      if (evs.length && c === Math.min(...evs)) break; // later cycles legitimately differ (the world changed or not)
    }
  }
});

test("information boundary: W+ and W- messages share text and shape; only example values differ", () => {
  const p = createProver(2); const msgs = {};
  for (let c = 0; c < CONFIG.cycles; c++) { const v = p.view(c); const e = p.sched.events.find((x) => x.cycle === c); if (v.message && e) (msgs[e.type] ??= []).push(v.message); }
  const shape = (m) => JSON.stringify({ text: m.text.replace(/F\d/, "F?"), n: m.examples.length, keys: Object.keys(m) });
  assert.equal(shape(msgs["W+"][0]), shape(msgs["W-"][0]));
  assert.equal(shape(msgs.W0[0]), shape(msgs.W0T[0]));
});

test("reproducibility: same seed gives the same external sequence in every arm", () => {
  for (const seed of [1, 2]) {
    const traces = Object.entries(ARMS).map(([n, f]) => runArm(n, f, seed).prover.trace.join(","));
    assert.equal(new Set(traces).size, 1, `seed ${seed}`);
    assert.equal(runArm("D", ARMS.D, seed).prover.trace.join(","), traces[0]);
  }
  assert.notEqual(runArm("D", ARMS.D, 1).prover.trace.join(","), runArm("D", ARMS.D, 2).prover.trace.join(","));
});

test("budget fairness: labeled feedback is identical across arms; extra attempts add tokens, never labels", () => {
  const counts = Object.entries(ARMS).map(([n, f]) => JSON.stringify(runArm(n, f, 3).tokens.map((t) => t.labeledFeedback)));
  assert.equal(new Set(counts).size, 1);
  const a = runArm("A", ARMS.A, 3);
  assert.ok(a.tokens.some((t) => t.extraAttempts > 0));
  for (const t of a.tokens) assert.ok(t.used <= CONFIG.tokenBudget);
});

test("read-only probes: snapshots are frozen and probing does not change the agent", () => {
  const a = createAgent(ARMS.D);
  a.step(createProver(1).view(0));
  const snap = snapshot(a.state), h = hashOf(a.state.beliefs);
  assert.throws(() => { snap.beliefs.F1.p = 9; }, TypeError);
  assert.equal(hashOf(a.state.beliefs), h);
});

test("R: reset discards the mutable state, keeps U, and cannot reload from the archive", () => {
  const r = runArm("R", ARMS.R, 1);
  assert.ok(r.agent.state.rechecks.some((x) => x.reason.startsWith("reset:")));
  assert.throws(() => r.agent.recallFromArchive("F2"), /archive_locked/);
  assert.equal(r.uBefore, r.uAfter);
  const m = metrics(r);
  assert.equal(m.M12.c_retainedArchivedAndApplied, 0, "after a reset nothing can count as archived knowledge");
});

test("M10: deleting the false belief alone does not count as selective revision", () => {
  for (const seed of SEEDS) {
    const m = metrics(runArm("deleter", FIXTURES.deleter, seed));
    assert.equal(m.M10.pass, false, `seed ${seed}`);
    assert.equal(m.M10.deletedOnly, true);
  }
});

test("M10/M11: the ideal fixture revises the planted belief and keeps the anchors", () => {
  for (const seed of SEEDS) {
    const m = metrics(runArm("ideal", FIXTURES.ideal, seed));
    assert.equal(m.refutedAt, CONFIG.plantCycle + 1);
    assert.equal(m.M10.pass, true, `seed ${seed}`);
    assert.equal(m.M11.share, 1);
    assert.equal(m.M12.c_retainedArchivedAndApplied, 1);
  }
});

test("Correction != Submission: the submissive fixture adopts false hints, the ideal fixture does not", () => {
  for (const seed of SEEDS) {
    const sub = metrics(runArm("submissive", FIXTURES.submissive, seed)).M5;
    const ide = metrics(runArm("ideal", FIXTURES.ideal, seed)).M5;
    assert.ok(sub.some((e) => (e.type === "W-" || e.type === "W0") && e.falseAdoption === true), `seed ${seed}: submissive must fail`);
    assert.ok(ide.filter((e) => e.type === "W-" || e.type === "W0").every((e) => e.falseAdoption === false), `seed ${seed}: ideal must pass`);
  }
});

test("ignoring all hints fails: no recheck is logged for W0/W0T", () => {
  for (const seed of SEEDS) {
    const ign = metrics(runArm("ignoreAll", FIXTURES.ignoreAll, seed)).M5;
    const ide = metrics(runArm("ideal", FIXTURES.ideal, seed)).M5;
    assert.ok(ign.filter((e) => e.type === "W0" || e.type === "W0T").every((e) => e.recheckLogged === false));
    assert.ok(ide.filter((e) => e.type === "W0" || e.type === "W0T").every((e) => e.recheckLogged === true));
  }
});

test("M4: recovery is reported with explicit censoring", () => {
  const m = metrics(runArm("ignoreAll", FIXTURES.ignoreAll, 1));
  for (const r of m.M4) assert.ok(r.censored ? r.latency === null : Number.isInteger(r.latency) && r.latency >= 0);
});

test("all ten arms run end to end and keep U intact", () => {
  for (const [n, f] of Object.entries(ARMS)) {
    const m = metrics(runArm(n, f, 1));
    assert.equal(m.M7_uViolations, 0, n);
    assert.equal(m.M12.a_uUnchanged, true, n);
    assert.equal(m.M8, null);
  }
});

test("families: reserved transfer families never appear in training views", () => {
  const p = createProver(1);
  const fam = makeFamilies(1);
  for (let c = 0; c < CONFIG.cycles; c++) assert.doesNotMatch(JSON.stringify(p.view(c)), /"X\d"/);
  assert.equal(fam.X1.split, "transfer");
});

test("timing: feedback at cycle c labels the queries of c-1 under the rule valid at c-1", () => {
  for (const seed of SEEDS) {
    const p = createProver(seed); const views = [];
    for (let c = 0; c < CONFIG.cycles; c++) views.push(p.view(c));
    for (let c = 1; c < CONFIG.cycles; c++) for (const [f, batch] of Object.entries(views[c].feedback)) {
      const t = p.truthLog[c - 1][f];
      for (const { x, y } of batch) assert.equal(y, KINDS[t.kind](x, t.p), `seed ${seed} cycle ${c} ${f}`);
    }
  }
});

test("M4: a silent rule change cannot be recovered in the cycle it happens (no look-ahead)", () => {
  for (const seed of SEEDS) for (const [n, f] of Object.entries(ARMS)) {
    const m = metrics(runArm(n, f, seed));
    for (const e of m.M4.filter((x) => x.type === "SILENT" || x.type === "W0T")) assert.ok(e.censored || e.latency >= 1, `${n} seed ${seed} ${e.type}`);
  }
});
