# MF-01 Meet SOPHIA — The Space Between Minds: Produktionsnachweis

Stand 2026-12-10. Fabrik: `modules/movie/social/short_factory.py` (Commit 805d745), Spec `specs/meet-sophia.json`.
Gerendert auf Server B (`ffmpeg 4.4.2`), Renderzeit 128 s, Ausgabe unter `/home/jo/mf01-sophia-20261210/out/`. **Nicht veröffentlicht.**

## Ergebnisdateien
| Sprache | Datei | sha256 | Größe |
|---|---|---|---|
| EN | `mf01-meet-sophia_en_9x16.mp4` | `60dbfd715f26a187173756332449f7106e7019e8a052a107785c7026022c80d7` | 32 568 326 B |
| DE | `mf01-meet-sophia_de_9x16.mp4` | `9b4d95f19968e1f0eb136cf94fcd802495448d334310fa9e781e45391095a1bb` | 32 578 735 B |

Begleitdateien (Präfixe): `manifest.json` ce7970e0…, `subs_en.ass` 6cbb1011…, `subs_de.ass` 3e25f758…, `mix_master.wav` 46f15d76….
Registriert als `candidate` (nicht `canonical`) in `out/media-registry.jsonl` über `media_register.py`; die gemeinsame Registry wurde nicht beschrieben.

## Technik (ffprobe, vollständige Dekodierung ohne Fehler)
H.264 High, yuv420p, 1080×1920 (9:16), 25 fps, 608 Frames, 24,32 s; AAC-LC 48 kHz Stereo; faststart. Die 720p-Videoquelle ist auf 1080×1920 hochskaliert (Lanczos).
Zeitleiste: Titel 0,0–2,5 s (Standbild mit Push-in) → Überblendung 0,6 s → Sophia-Clip 1,9–22,4 s (echte Bewegung, langsamer Push-in) → Überblendung 0,6 s → Endkarte 21,8–24,3 s (Pull-out).

## QC (vorhandene Werkzeuge)
- **Video `qc_media.py`: PASS** für beide (kein Schwarz, kein Standbild, kein Glitch, Auflösung/fps/Dauer/Codec wie erwartet).
- **Audio `audio_qc.py` (Profil mobile): FAIL** für beide, ausschließlich `LEVEL_JUMP` (11 Befunde, 4,1–12,0 dB). Lautheit −14,1 LUFS, True Peak −2,0 dBTP, LRA 2,6, keine Stille, kein Clipping: im Profil.
- **Ursachenanalyse:** Das unveränderte Original `sophia_corner_intro_20261112.mp4` besteht denselben Gate ebenfalls nicht (14 `LEVEL_JUMP`, bis −10,6 dB). 10 der 11 Befunde im Mix liegen höchstens 0,25 s neben einem Sprung des Originals (+1,9 s Versatz), der elfte (17,2 s, +12 dB) liegt 0,05 s neben dem Wiedereinsatz der Sprache nach der 0,9-s-Pause. Ein lauteres Klangbett mit schwächerem Ducking senkte die Zahl nur auf 9 bzw. 6 (max. 8,6 dB), auf Kosten der Verständlichkeit. Der Gate wurde nicht gelockert und der Mix nicht verbogen; die Befunde bleiben offen (siehe unten).

## Wiedergabeprüfung
Frames bei 0,8 s, 2,5 s, 5,0 s, 12,0 s, 20,0 s, 23,6 s: `frames_en.jpg`, `frames_de.jpg`. Titelkarte, Untertitel im sicheren Bereich (unteres Drittel frei für Plattform-UI), konsistente Identität (dunkle Wellen mit blonden Strähnen, Zopf mit Perlen, schwarzer Rollkragen, warmes Gegenlicht), Endkarte. Gehörprüfung durch einen Menschen steht aus; Lippensynchronität der Untertitel ist nicht per Spracherkennung geprüft.

## Herkunft und Lizenz
| Quelle (Originalname unverändert) | sha256 | Herkunft | Lizenz |
|---|---|---|---|
| `sophia_original_liveavatar_1080x1920.jpg` | 517ae9e138ee1656… | Sophia-Referenzportrait, Avatarquelle für das HeyGen-Intro (2026-11-12) | UNVERIFIED: eigenes NYXA-Asset, Drittbedingungen nicht geprüft |
| `sophia_corner_intro_20261112.mp4` | 4514339c4e78e616… | HeyGen image-to-video 720p 9:16, englische Stock-Stimme, Skript in `heygen_produce.py` | UNVERIFIED: Planbedingungen/kommerzielle Nutzung und Stimmenlizenz nicht geprüft |
| Klangbett | — | selbst erzeugt (`aevalsrc`), keine Drittrechte | frei |
| Schrift DejaVu Sans | — | System-Font | freie Lizenz |
Nicht verwendet: `Sophia_Sofia_mein_Herz_40s_Reel.mp4` (anderer Bühnen-Look), `sophia-aisha-preview-20261205.mp4` (Ayesha-Asset, nicht anfassen).

## Kosten
Neue bezahlte Generierung: **0 €**. Lokales ffmpeg auf Server B. Die Kosten der ursprünglichen HeyGen-Erzeugung vom 2026-11-12 sind hier nicht erfasst.

## Offen
1. Audio-Gate `LEVEL_JUMP` bei Dialog: Entscheidung nötig (Gate-Profil für Sprache mit begründeter Schwelle = Änderung am QC-Werkzeug, braucht unabhängige Prüfung) oder Quellmaterial mit geglätteter Sprachdynamik.
2. Juno's fünf Konzepttexte lagen nicht vor: Titel/Untertitel/Endkarte sind Entwurf; DE-Titel „Der Raum zwischen zwei Köpfen" ist ein Übersetzungsvorschlag.
3. Deutsche Stimme: braucht eine neue bezahlte Generierung (HeyGen/TTS) und Johannes' Freigabe; jetzt: englische Stimme + deutsche Untertitel.
4. Unabhängiger Technik-Review durch Codex steht aus; Veröffentlichung nur mit Johannes' Freigabe.
