# Lernfall LC-0001: Schwarzer Render trotz „erfolgreicher“ Pipeline

Status: **belegt unter den getesteten Bedingungen** · Movie Factory · 2026-12-05 · Job `nyxa-vfx-pilot-20261205` → `nyxa-vfx-pantheon-r2-20261205`

## Ausgangsbedingungen
- Server B (Hetzner, AMD EPYC-Genoa, 4 vCPU, 7 GB RAM, AVX2), headless, keine GPU.
- Renderer: Ubuntu-Paket `blender` 3.0.1, Cycles CPU, 16 Samples, 640×360, 48 Frames, Ausgabe direkt als MP4 (FFMPEG).
- Startmeldungen: `Color management: using fallback mode`, `could not find role data role`, `view "Filmic" not found`. Wurden zunächst als harmlos eingestuft.

## Fehlerbild
- Blender beendet mit Exit 0, 7:28 min, MP4 vollständig dekodierbar, 48 Frames, korrekte fps/Auflösung.
- Erster Export-Lauf meldete „OK“. **Jedes Frame hatte Luma-Mittel 0** (vollständig schwarz).
- Lehre 1: Exit-Code, Dekodierbarkeit und Formatprüfung beweisen keinen erfolgreichen Render.

## Diagnose (Ausschlussverfahren)
| Hypothese | Test | Ergebnis |
|---|---|---|
| Video-Export/Encoder | Einzelframe als PNG statt MP4 | weiter schwarz → verworfen |
| View-Transform/Farbmanagement 8 bit | Ausgabe als lineares OpenEXR, Pixel in Blender gelesen | RGB = 0, nur Alpha = 1 → Radiance selbst ist 0 |
| Szene zu dunkel | World-Strength 0.3 → 5.0 | weiter 0 → verworfen |
| Kamera/Licht falsch | Kamera-/Lichtwerte geloggt | plausibel; mit anderem Build später korrekt → verworfen |
| Defekter Renderer-Build | identische .blend-Szene mit offiziellem Blender 3.6.23 | Luma 141–146, Bild korrekt → **bestätigt** |
Workbench als Gegenprobe scheiterte headless (`Unable to open a display`) und ist deshalb kein geeignetes Diagnosewerkzeug auf diesem Host.

## Reparatur
- Offizieller Build `blender-3.6.23-linux-x64` nach `/home/jo/opt/` (SHA-256 gegen offizielle Prüfsummendatei: OK).
- Fehlende Laufzeitbibliotheken (u. a. libSM, libICE, libXi, libxkbcommon) per `apt-get download` + `dpkg -x` nach `/home/jo/opt/libs/`, Nutzung über `LD_LIBRARY_PATH`. Keine Systemänderung, kein root.
- Ausgabe als PNG-Sequenz statt Direkt-MP4 (Einzelbilder bleiben Primärartefakt).

## Ressourcen
| Lauf | Wall | CPU-User | Peak-RSS | Ergebnis |
|---|---|---|---|---|
| r1, Blender 3.0.1 | 7:28 | 1308 s | 283 MB | schwarz |
| Diagnose (3 Einzelframes, halbe Auflösung) | < 2 min | – | – | schwarz |
| r2, Blender 3.6.23 | 2:22 | – | 400 MB | korrekt |
Kosten: keine zusätzlichen (vorhandener Server), keine GPU. Download ~300 MB, Disk danach 12 GB frei.

## Verifikation
- `qc_media.py`: PASS (Decode, 640×360, 24 fps, 48 Frames, Faststart, keine Schwarz-/Standbild-/Glitch-Befunde).
- MP4 SHA-256 `2adcce5188a427a353622a1371935740886b83db2d5fda5fd2b80de50ec6be2a`, registriert als Media-ID `2adcce5188a427a3` (canon: technical_test).
- Sichtprüfung Kontaktbogen Frame 1/25/48: Säulenring, Oculus-Licht, fallende Trümmer.

## Abgeleitete Strategie (engine-unabhängig)
1. **Preflight vor Vollrender**: ein repräsentativer Einzelframe, Inhaltsprüfung (`qc_media.py frame`), Abbruch bei FAIL (`render_vfx.sh`, Exit 10). Hätte hier 7 min gespart.
2. **Inhalt prüfen, nicht nur Format**: Schwarz, Standbild, Glitch, Framezahl, Dauer; dramaturgische Absicht nur über explizite Spezifikation (`intended_black`, `intended_freeze`).
3. **Warnungen der Engine beim Start sind Befunde**: fehlende Farbmanagement-/Kernel-/Display-Ressourcen werden geloggt und im Preflight bewertet.
4. **Ausschluss in der Reihenfolge Export → Farbtransformation (linearer Dump) → Szenenparameter → Engine-Build**; jeder Schritt mit kleinstem möglichen Test.
5. **Primärartefakte verlustfrei** (PNG/EXR-Sequenz), Video nur als Ableitung.
6. **Engine-Version ist ein Messwert, keine Vorgabe**: 3.6.23 ist eine erfolgreiche Reparatur auf diesem Host, keine universelle Version. Jede Engine (Blender, generative Video-Modelle, WorldSplat) durchläuft denselben Preflight.

## Offene Punkte
- Ursache im Ubuntu-Build 3.0.1 nicht weiter eingegrenzt (Distributionspaket/Kernel), da Reparatur belegt.
- Lernfall ist **VORSCHLAG** für die Director-Regeln (Kandidat `QC-PREFLIGHT`), nicht automatisch übernommen.
