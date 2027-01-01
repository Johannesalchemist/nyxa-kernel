# NYXA Director Intelligence v0

Provenienz: Claude, 2026-12-05, Handoff „Director Intelligence“ (Johannes). Status: KERN, nicht produktiv angeschlossen.

## Bestand (geprüft)
- Server B: `nyxa-movie-director-api` (FastAPI, Juni 2026): Projekte, Shotlist-Generierung, Freigabe, **Stub**-Produktion, SQLite (12 Projekte). Läuft derzeit nicht. Kein Regie-/Kritikwissen enthalten.
- Server B: fertige NYXA-Dialogfilm-Episoden (S1), `ffmpeg`, `ffprobe`, `blender` vorhanden.
- Hilarion-Material: auf Server B nur ein Kontaktbogen (1920×540) und Persona-Templates; Pantheon-, Drachen- und Aisha-Medien wurden weder auf Server B noch in Google Drive gefunden. Poimandres-Vorschau (832×480, 3,3 s) liegt auf dem gestoppten Runpod-Pod.

## Enthalten
- `rules.json`: 15 operationalisierte Regeln mit Bereich, Geltung (general/project/hypothesis), Prüfart (auto/manual), Quelle und Ausnahme. Eigene Paraphrasen, keine Textübernahme; Quelle vor Verwendung als Autorität gegenprüfen.
- `director.mjs`:
  - `checkPlan` – unabhängige Planprüfung (Achse, Bewegungsrichtung, Jump-Cut, Etablierung, Schnittmotivation, Kamerabewegung, spielbare Anweisungen, Identitätsreferenzen, Farbraum, Intensitätsprogression); bewusste Regelverletzungen über `intended_violation`.
  - `checkMedia` – technische QC aus Messwerten (Auflösung, fps, ungeplantes Schwarz, Standbild, Audio).
  - `correction` – Regiekorrekturen als Lernkandidaten (Status VORSCHLAG, nie automatisch angewendet), getrennt nach general/project/hypothesis.
- Tests: 6/6.

## Realer Messlauf
Episode 02 (S1) auf Server B gemessen (ffprobe, blackdetect, freezedetect): 1890×1080, 24 fps, 12,25 s, Audio vorhanden, kein Schwarz/Standbild. `checkMedia` gegen 1920×1080-Erwartung: 1 Befund (Auflösung 1890 statt 1920). Das ist ein QC-Nachweis an echtem Material, KEINE vollständig verarbeitete Hilarion-Szene.

## Offen (nicht erfüllt)
Rollen Director/Technical Director als Agenten, n8n-Workflow, Modellauswahl/Rendering, VFX/Schnitt/Audio, Pilot Pantheon, Vergleich generativ vs. 3D, Kosten. Blocker: Hilarion-Ausgangsmaterial und freigegebene Charakterreferenzen nicht auffindbar.

## Stand 2026-12-05 (VFX-Integration)
- Kette `chain.mjs`: Director (checkPlan) → Technical Director (Engine-Messung) → Rendering mit Preflight (`render_vfx.sh`) → technische QC (`../qc/qc_media.py`) → Film Critic (Auto-Check + unabhängiges Urteil PENDING) → Reflective Learning (nur VORSCHLAG) → Archiv/Registrierung (`finalize_vfx.sh`, `../media-bridge/`). Zustand je Job in `chain.json`.
- Tests: `chain.test.sh` 5/5 (Mock-Engine: gut / schwarz → Preflight-Abbruch / Standbild → QC-FAIL), `../qc/test_qc_media.py` 14/14, `../media-bridge/test_bridge.py` 20/20, `director.test.mjs` 6/6.
- Szenen: `shots.hilarion.json` aus m-7ebc80ae (Status canon_brief, Referenzen abgerufen, inhaltlich noch nicht verifiziert). Pantheon-Einsturz = technical_test.
- Lernfall: `../learning/LC-0001-blender-black-render.md`.
- Bestehende FastAPI `nyxa-movie-director-api` (/opt, Eigentümer deploy, läuft nicht; Produktion = Stub) ist noch NICHT angebunden: Änderung dort braucht Deploy-Rechte bzw. Freigabe.
