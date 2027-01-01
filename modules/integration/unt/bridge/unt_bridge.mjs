// UNT-01 JSON-Bruecke (Schema unt-bridge-v1) zu den bestehenden Modulen continuity und strategy-evolution. Keine eigene Governance:
// diese Datei ruft nur vorhandene, getestete Funktionen auf und gibt deren Ergebnis typisiert zurueck. stdin: {schema,cmd,input}; stdout: {schema,ok,output|error}.
import * as C from "../../../cognition/continuity/continuity.mjs";
import * as S from "../../../cognition/strategy-evolution/strategyEvolution.mjs";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
const SCHEMA = "unt-bridge-v1";
// Wiederverwendung der JEV-Komponenten (Repo nyxa-governed-memory-mcp, Branch jev-weight-evolution-v0, Commit gepinnt). Quelltext wird NUR geladen, wenn sein SHA-256 dem Pin entspricht (fail closed).
const JEV = { commit: "4fdfd049c84dd8ccc2a198912fd957dfba5f3fa1", files: {
  ratchet: ["src/organism/learningRatchet.ts", "1cabac9d4989065663598f4e396669933a0e08bb49de1e6f4d2de069ca9c0597"],
  weight: ["src/organism/jevWeightEvolution.ts", "8c1dd0641e2d183394a0696df999ca274ea1b5e52e9f488c5cca755e9ec8520e"],
  benchmark: ["src/organism/jevTrainingBenchmark.ts", "acee3c0519798d621e25be81e50c678c9e728513ef21defa1696502273a62bb3"] } };
async function jev(which) {
  const root = process.env.UNT_JEV_SRC; if (!root) throw Error("jev_component_unavailable:UNT_JEV_SRC_not_set");
  const [rel, pin] = JEV.files[which]; let buf; try { buf = readFileSync(`${root}/${rel}`); } catch { throw Error(`jev_component_unavailable:${rel}`); }
  const h = createHash("sha256").update(buf).digest("hex"); if (h !== pin) throw Error(`jev_component_hash_mismatch:${rel}`);
  return import(pathToFileURL(`${root}/${rel}`).href);
}
const CMDS = {
  capture: (i) => C.captureEvent(i),                                   // Observation → Record (Provenienz Pflicht, Trust, Quarantaene)
  validate: (i) => C.validate(i.record, i.validation),                 // Validierung nur durch Nicht-Autoren (human/test_run/independent_evaluator)
  proposal: (i) => C.toCandidateProposal(i.record, i.ctx),             // Gamma-Vorschlag ueber den vorhandenen Kandidatenpfad
  consolidate: (i) => C.consolidate(i.records, i.opts),
  strategy_digest: (i) => ({ digest: S.digest(i.value) }),
  governance_digest: () => ({ digest: S.GOVERNANCE_DIGEST, invariants: S.GOVERNANCE_INVARIANTS }),
  promotion_decision: (i) => S.promotionDecision(i.profile),           // Regret-Profil → Entscheid (maxHurtOnRetained = 0)
  regret_profile: (i) => S.regretProfile(i.rows),
  jev_pins: () => JEV,
  jev_ratchet: async (i) => (await jev("ratchet")).evaluateLearningRatchet(i),                       // Learning Ratchet: HOLD/RETAIN_CANDIDATE, authorityEffect NONE
  jev_weight_candidate: async (i) => (await jev("weight")).evaluateJevWeightCandidate(i),             // Gewichts-Kandidat nur Shadow/Evidenz
  jev_compare_arms: async (i) => (await jev("weight")).compareJevArms(i.candidates),
  jev_training_score: async (i) => (await jev("benchmark")).scoreTrainingRun(i),
  jev_training_summary: async (i) => (await jev("benchmark")).summarizeTrainingMethods(i.runs),
};
let buf = ""; process.stdin.setEncoding("utf8"); process.stdin.on("data", (d) => (buf += d));
process.stdin.on("end", async () => {
  let out;
  try {
    const req = JSON.parse(buf);
    if (req.schema !== SCHEMA) throw Error(`schema_mismatch:${req.schema}`);
    if (typeof req.cmd !== "string" || !Object.hasOwn(CMDS, req.cmd)) throw Error(`unknown_cmd:${req.cmd}`);
    out = { schema: SCHEMA, ok: true, cmd: req.cmd, output: await CMDS[req.cmd](req.input ?? {}) };
  } catch (e) { out = { schema: SCHEMA, ok: false, error: String(e.message ?? e) }; }
  process.stdout.write(JSON.stringify(out));
});
