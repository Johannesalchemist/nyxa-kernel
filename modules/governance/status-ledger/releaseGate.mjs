#!/usr/bin/env node
// Release gate CLI for deploy bundle builders: exit 0 only if <subject>@<commit> is INDEPENDENTLY_VERIFIED (or <need>) and every
// claim re-verifies against fetched evidence. Evidence is passed as files the builder fetched through the governed read tools
// (inbox message JSON, receipt JSON) — the gate never trusts the ledger alone. Usage:
//   node releaseGate.mjs <ledger.jsonl> <subject> <commit> <evidence-dir> [need]
// evidence-dir holds <message_id>.json and <receipt_id>.json as returned by nyxa.agent.inbox / nyxa.admin.receipt.status.
import fs from "node:fs"; import path from "node:path";
import { loadLedger, releaseGate } from "./evidenceVerifiers.mjs";
const [ledger, subject, commit, dir, need = "INDEPENDENTLY_VERIFIED"] = process.argv.slice(2);
const read = async (id) => JSON.parse(fs.readFileSync(path.join(dir, `${String(id).replace(/[^\w-]/g, "")}.json`), "utf8"));
let r; try { r = await releaseGate(loadLedger(ledger), { subject, commit, need }, { fetchMessage: read, fetchReceipt: read }); } catch (e) { r = { ok: false, why: e.code ?? "ledger_invalid" }; }
process.stdout.write(JSON.stringify({ gate: r.ok ? "PASS" : "BLOCK", subject, commit, need, ...r }) + "\n"); process.exit(r.ok ? 0 : 1);
