#!/usr/bin/env node
// Release gate for deploy bundles (run as root INSIDE the bundle's --apply, before any change). Exit 0 only if <subject>@<commit>
// reached <need> in the persisted ledger AND every claim re-verifies against the systems of record at their FIXED paths
// (mailbox, admin receipts). No evidence argument exists: a caller cannot supply evidence. Usage:
//   node releaseGate.mjs <subject> <commit> [need]
import { loadLedger, releaseGate, diskSources, SOURCES } from "./evidenceVerifiers.mjs";
const [subject, commit, need = "INDEPENDENTLY_VERIFIED"] = process.argv.slice(2);
let r; try { r = await releaseGate(loadLedger(SOURCES.ledger), { subject, commit, need }, diskSources()); } catch (e) { r = { ok: false, why: e.code ?? "ledger_invalid" }; }
process.stdout.write(JSON.stringify({ gate: r.ok ? "PASS" : "BLOCK", subject, commit, need, ...r }) + "\n"); process.exit(r.ok ? 0 : 1);
