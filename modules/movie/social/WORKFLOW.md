# Social-Short-Workflow (Movie Factory, MF-01)

Wiederverwendbar für Sophia, Ayesha, Seraphiel, Nora: eine Spec je Figur, derselbe Ablauf.

1. **Bestand inventarisieren** (read-only): ffprobe + sha256 aller Kandidaten. Originalnamen bleiben; Dateien mit „Aisha" im Namen gehören Ayesha.
2. **Spec schreiben** (`specs/<figur>.json`): Quellen mit Herkunft und Lizenzstatus (UNVERIFIED, bis geprüft), Zeitleiste (Standbild/Clip, Bewegung), Stimme, Klangbett, Texte je Sprache, Untertitel mit Zeiten (Text aus belegtem Skript, Zeiten per `silencedetect`; ohne Skript keine erfundenen Untertitel).
3. **Rendern**: `python3 short_factory.py specs/<figur>.json <out_dir>` (stage → Video → Audio/Master → je Sprache brennen → QC → registrieren → Manifest). Dauer 20–26 s wird erzwungen.
4. **Prüfen**: `qc_media.py` (Video), `audio_qc.py` (Audio), vollständige Dekodierung, Frames/Kontaktbogen ansehen; Befunde nicht lockern, sondern Ursache klären und offen ausweisen.
5. **Freigabe**: Registrierung nur als `candidate`; bezahlte Generierung (z. B. neue Stimme) und Veröffentlichung nur mit Johannes' ausdrücklicher Freigabe; unabhängiger Review durch Codex.

Grenzen: ffmpeg 4.4.2 auf Server B (explizite Sample-Formate nötig); Untertitel sind nicht per Spracherkennung geprüft; ein Mehrsprachen-Dub braucht eine neue Stimme.
