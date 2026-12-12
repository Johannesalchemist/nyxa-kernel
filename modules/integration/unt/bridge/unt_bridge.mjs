// UNT-01 JSON-Bruecke (Schema unt-bridge-v1) zu den bestehenden Modulen continuity und strategy-evolution. Keine eigene Governance:
// diese Datei ruft nur vorhandene, getestete Funktionen auf und gibt deren Ergebnis typisiert zurueck. stdin: {schema,cmd,input}; stdout: {schema,ok,output|error}.
import * as C from "../../../cognition/continuity/continuity.mjs";
import * as S from "../../../cognition/strategy-evolution/strategyEvolution.mjs";
const SCHEMA = "unt-bridge-v1";
const CMDS = {
  capture: (i) => C.captureEvent(i),                                   // Observation → Record (Provenienz Pflicht, Trust, Quarantaene)
  validate: (i) => C.validate(i.record, i.validation),                 // Validierung nur durch Nicht-Autoren (human/test_run/independent_evaluator)
  proposal: (i) => C.toCandidateProposal(i.record, i.ctx),             // Gamma-Vorschlag ueber den vorhandenen Kandidatenpfad
  consolidate: (i) => C.consolidate(i.records, i.opts),
  strategy_digest: (i) => ({ digest: S.digest(i.value) }),
  governance_digest: () => ({ digest: S.GOVERNANCE_DIGEST, invariants: S.GOVERNANCE_INVARIANTS }),
  promotion_decision: (i) => S.promotionDecision(i.profile),           // Regret-Profil → Entscheid (maxHurtOnRetained = 0)
  regret_profile: (i) => S.regretProfile(i.rows),
};
let buf = ""; process.stdin.setEncoding("utf8"); process.stdin.on("data", (d) => (buf += d));
process.stdin.on("end", () => {
  let out;
  try {
    const req = JSON.parse(buf);
    if (req.schema !== SCHEMA) throw Error(`schema_mismatch:${req.schema}`);
    if (!CMDS[req.cmd]) throw Error(`unknown_cmd:${req.cmd}`);
    out = { schema: SCHEMA, ok: true, cmd: req.cmd, output: CMDS[req.cmd](req.input ?? {}) };
  } catch (e) { out = { schema: SCHEMA, ok: false, error: String(e.message ?? e) }; }
  process.stdout.write(JSON.stringify(out));
});
