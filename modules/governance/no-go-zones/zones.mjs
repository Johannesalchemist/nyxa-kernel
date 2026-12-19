// Validiert das No-Go-Zonen-Register (Entwurf). Aktiviert nichts, liest nur zones.json.
import { readFileSync } from "node:fs";
const LAYERS = new Set(["policy", "identity", "gate", "data"]);
const TEST = new Set(["NOT_VERIFIED", "TESTED_LOCAL", "VERIFIED"]);
export function validate(reg) {
  const p = [];
  if (reg.schema !== "nyxa-nogo-zones-v1") p.push("schema");
  if (reg.activated !== false) p.push("activated_must_be_false_in_draft");
  const ids = new Set();
  for (const z of reg.zones || []) {
    if (!/^NGZ-\d{3}$/.test(z.id || "")) p.push(`${z.id}:id`);
    if (ids.has(z.id)) p.push(`${z.id}:duplicate`); ids.add(z.id);
    for (const k of ["title", "rule", "rationale", "scope"]) if (!z[k]) p.push(`${z.id}:${k}`);
    if (!Array.isArray(z.enforcement) || !z.enforcement.length) p.push(`${z.id}:enforcement`);
    for (const e of z.enforcement || []) if (!LAYERS.has(e.layer) || !e.ref) p.push(`${z.id}:layer`);
    if (!TEST.has(z.test_status)) p.push(`${z.id}:test_status`);
    if (z.test_status === "VERIFIED") p.push(`${z.id}:verified_requires_codex_not_in_draft`);
    if (!Array.isArray(z.gaps)) p.push(`${z.id}:gaps`);
    // Eine Zone nur mit organisatorischer Durchsetzung darf nie als TESTED_LOCAL gelten.
    if (z.test_status === "TESTED_LOCAL" && !z.enforcement.some((e) => e.kind === "technical")) p.push(`${z.id}:tested_without_technical_layer`);
  }
  return p;
}
export const load = (f = new URL("./zones.json", import.meta.url)) => JSON.parse(readFileSync(f, "utf8"));
