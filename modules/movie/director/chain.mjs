#!/usr/bin/env node
// chain.mjs — Produktionskette der Movie Factory:
// Director → Technical Director → Rendering → technische QC → Film Critic → Reflective Learning → Medienarchiv
// Jede Stufe schreibt ihren Zustand nach <job_dir>/chain.json (für n8n/Director-API abfragbar).
// Rendering/QC/Archiv laufen über render_vfx.sh (Preflight + finalize_vfx.sh). Critic ist zweistufig:
// automatischer Regelcheck (checkMedia) + ausstehendes unabhängiges Urteil (Ari/Mensch), nie automatisch "abgenommen".
// Reflective Learning erzeugt nur VORSCHLÄGE (correction), keine Selbstmodifikation.
//   node chain.mjs <job.json>
// job.json: { job_dir, shot_id, scene_script, plan: {…checkPlan scene…}, expect: {width,height,fps,frames},
//            canon: "technical_test"|"candidate", provenance }
import { readFileSync, writeFileSync, existsSync, mkdirSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { checkPlan, checkMedia, correction } from "./director.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const job = JSON.parse(readFileSync(process.argv[2], "utf8"));
mkdirSync(job.job_dir, { recursive: true });
const statePath = join(job.job_dir, "chain.json");
const state = { shot: job.shot_id, started_at: new Date().toISOString(), stages: [], learning: [] };
const save = () => writeFileSync(statePath, JSON.stringify(state, null, 1));
const stage = (name, status, detail = {}) => { state.stages.push({ name, status, at: new Date().toISOString(), ...detail }); save(); };
const finish = (verdict, code) => { state.verdict = verdict; state.finished_at = new Date().toISOString(); save(); console.log(JSON.stringify(state, null, 1)); process.exit(code); };

// 1) Director: Plan gegen Regelwerk prüfen (bewusste Verstöße nur über intended_violation)
const shots = JSON.parse(readFileSync(join(HERE, "shots.hilarion.json"), "utf8")).shots;
const shot = shots.find(s => s.id === job.shot_id);
if (!shot && job.shot_id !== "TECHTEST") { stage("director", "FAIL", { reason: "unknown_shot" }); finish("FAIL", 2); }
const plan = job.plan ? checkPlan(job.plan, job.register || {}) : { findings: [], pass: true };
stage("director", plan.pass ? "PASS" : "FAIL", { findings: plan.findings, canon_status: shot?.status ?? "technical_test" });
if (!plan.pass) finish("FAIL", 3);

// 2) Technical Director: Engine/Parameter festhalten (Version ist Messwert, keine Vorgabe)
const eng = spawnSync(process.env.BLENDER || "blender", ["--version"], { encoding: "utf8" });
stage("technical_director", eng.status === 0 ? "PASS" : "FAIL", { engine: (eng.stdout || "").split("\n")[0], expect: job.expect });
if (eng.status !== 0) finish("FAIL", 4);

// 3+4+7) Rendering mit Preflight, technische QC, Archiv/Registrierung
const r = spawnSync("bash", [join(HERE, "render_vfx.sh"), job.job_dir, job.scene_script, String(job.preflight_frame ?? 1)], {
  encoding: "utf8", env: { ...process.env, SCENE: job.shot_id, CANON: job.canon || "technical_test", PROVENANCE: job.provenance || "chain" } });
const out = (r.stdout || "") + (r.stderr || "");
if (r.status === 10) {
  stage("rendering", "ABORTED_PREFLIGHT", { log: out.slice(-600) });
  state.learning.push(correction({ by: "pipeline", scene: job.shot_id, shot: job.shot_id, cls: "general", rule: "QC-PREFLIGHT",
    text: "Preflight-Frame ohne Bildinhalt: Vollrender abgebrochen; Engine-Build/Farbmanagement/Licht prüfen (siehe LC-0001)." }));
  finish("FAIL", 10);
}
if (r.status === 5) { stage("technical_qc", "FAIL", { log: out.slice(-600) }); finish("FAIL", 5); }
if (r.status !== 0) { stage("rendering", "FAIL", { code: r.status, log: out.slice(-600) }); finish("FAIL", 11); }
stage("rendering", "PASS");
const qc = JSON.parse(readFileSync(join(job.job_dir, "final", "qc.json"), "utf8"));
stage("technical_qc", qc.verdict, { meta: qc.meta });
const ok = /OK frames=(\d+) mp4=(\S+) sha256=(\w+)/.exec(out);

// 5) Film Critic: automatischer Regelcheck + unabhängiges Urteil ausstehend
const m = qc.meta;
const critic = checkMedia({ width: m.width, height: m.height, fps: m.fps, black: [], freeze: [], audio: false },
  { ...job.expect, audio: false }).findings;
stage("film_critic", "PENDING_INDEPENDENT_REVIEW", { auto_findings: critic, reviewer: "ari", note: "keine automatische Abnahme" });

// 6) Reflective Learning: nur Vorschläge
for (const f of critic) state.learning.push(correction({ by: "critic-auto", scene: job.shot_id, shot: job.shot_id, cls: "project", rule: f.rule, text: f.msg || f.rule }));
stage("reflective_learning", "RECORDED", { proposals: state.learning.length });

// 7) Archiv (in finalize_vfx.sh erledigt) – Nachweis
stage("media_archive", ok ? "PASS" : "UNKNOWN", ok ? { frames: +ok[1], mp4: ok[2], sha256: ok[3], registered: out.includes("REGISTERED") } : {});
finish("PASS_TECHNICAL", 0);
