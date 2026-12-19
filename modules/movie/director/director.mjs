// NYXA Director Intelligence v0 — plan checks, scene register, independent critic, learning log. No network, no GPU.
import { readFileSync } from "node:fs";
export const RULES = JSON.parse(readFileSync(new URL("./rules.json", import.meta.url), "utf8")).rules;
const SIZES = ["EWS","WS","MS","MCU","CU","ECU"];
const RESULT_WORDS = /\b(sad|happy|angry|scared|nervous|emotional|traurig|glücklich|wütend|ängstlich)\b/i;

// side: which side of the axis the camera sits ("A"|"B"); dir: screen direction "L2R"|"R2L"; angle in degrees.
export function checkPlan(scene, register) {
  const f = []; const S = scene.shots || [];
  const flag = (rule, shot, msg) => { if (!(shot?.intended_violation || []).includes(rule)) f.push({ rule, shot: shot?.id, msg }); };
  if (S.length && !["EWS","WS"].includes(S[0].size) && !S[0].orienting_move && !scene.new_location_withheld && scene.new_location) flag("ESTAB", S[0], "neuer Ort ohne Etablierung");
  for (let i = 0; i < S.length; i++) {
    const s = S[i], p = S[i - 1];
    if (!SIZES.includes(s.size)) f.push({ rule: "PLAN", shot: s.id, msg: "unbekannte Einstellungsgröße" });
    if (i > 0 && !s.cut_motivation) flag("CUT-MOT", s, "Schnitt ohne Motivation");
    if (s.camera_move && (!s.move_motivation || !s.start_frame || !s.end_frame)) flag("MOVE-MOT", s, "Kamerabewegung ohne Motivation/Start-/Endframe");
    for (const d of s.performance || []) if (RESULT_WORDS.test(d)) flag("ACT-VERB", s, `Ergebnis-Anweisung: "${d}"`);
    for (const c of s.characters || []) {
      const r = register?.characters?.[c.id];
      if (!r) flag("ID-REF", s, `Figur ${c.id} nicht im Register`);
      else if (!r.approved_refs?.length) flag("ID-REF", s, `Figur ${c.id} ohne freigegebene Referenz`);
      else if (c.state && !(r.states || []).includes(c.state)) flag("ID-REF", s, `Figur ${c.id}: Zustand ${c.state} unbekannt`);
    }
    if (!s.color_space) flag("COLOR-ACES", s, "Farbraum fehlt");
    if (p) {
      if (p.side && s.side && p.side !== s.side && !s.axis_cross_shown) flag("AX-180", s, "Achsensprung");
      if (p.movement_id && p.movement_id === s.movement_id && p.dir && s.dir && p.dir !== s.dir) flag("SD-DIR", s, "Bewegungsrichtung wechselt");
      if (p.subject && p.subject === s.subject && p.size === s.size && Math.abs((s.angle ?? 0) - (p.angle ?? 0)) < 30) flag("SZ-30", s, "Jump-Cut-Gefahr (<30°, gleiche Größe)");
      if (s.intensity != null && p.intensity != null && s.intensity > p.intensity && SIZES.indexOf(s.size) < SIZES.indexOf(p.size) && !s.isolation_beat) flag("PROG", s, "Intensität steigt, Einstellung wird weiter");
    }
  }
  return { scene: scene.id, findings: f, pass: f.length === 0 };
}

// Technical QC from measured media facts (ffprobe/ffmpeg output parsed by the caller); plan supplies expectations.
export function checkMedia(meas, expect) {
  const f = [];
  if (expect.width && (meas.width !== expect.width || meas.height !== expect.height)) f.push({ rule: "QC-TECH", msg: `Auflösung ${meas.width}x${meas.height} statt ${expect.width}x${expect.height}` });
  if (expect.fps && Math.abs(meas.fps - expect.fps) > 0.01) f.push({ rule: "QC-TECH", msg: `fps ${meas.fps} statt ${expect.fps}` });
  for (const b of meas.black || []) if (!(expect.intended_black || []).some(([a, z]) => b[0] >= a && b[1] <= z)) f.push({ rule: "QC-TECH", msg: `Schwarzbild ${b[0]}–${b[1]}s` });
  for (const z of meas.freeze || []) f.push({ rule: "QC-TECH", msg: `Standbild ${z[0]}–${z[1]}s` });
  if (expect.audio && !meas.audio) f.push({ rule: "QC-TECH", msg: "Audio fehlt" });
  return { findings: f, pass: f.length === 0 };
}

// Learning log: corrections are candidates, never auto-applied; class separates general rule / project preference / hypothesis.
export function correction({ by, scene, shot, text, cls, rule }) {
  if (!["general","project","hypothesis"].includes(cls)) throw new Error("class_invalid");
  if (!by || !text) throw new Error("fields_missing");
  return { schema: "nyxa-director-correction-v1", by, scene, shot, text, class: cls, rule: rule ?? null, status: "VORSCHLAG", applied: false, at: new Date().toISOString() };
}
