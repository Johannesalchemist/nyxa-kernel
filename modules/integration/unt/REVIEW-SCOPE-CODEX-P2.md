# Review-Umfang für Codex — UNT-01 Phase 2 (Stand 2026-12-13)

Status: **Entwicklungsnachweis**, nicht Abnahme, nicht Produktion (NO-GO). Alle Ergebnisse vom Autor erzeugt, nicht reproduziert.
Basis: Commit `51c71a5` (Phase 2) plus dieses Dokument. Pfad: `modules/integration/unt/`.

## Bitte unabhängig prüfen
1. **Reproduzierbarkeit:** `python3 -W ignore test_unt.py` (25) und `python3 -W ignore test_unt_p2.py` (47) laufen lassen; `pilot.py <dir> --slot nano.02|nano.03` zweimal ausführen und Modell-SHA vergleichen. Nano.03 braucht lokale LR-Sum-Daten (Test wird übersprungen, wenn sie fehlen).
2. **Immutability:** Registry-Versionen/Artefakte (0444), `load_artifact` (`artifact_tampered/missing`), Hash-Ketten (Job, Registry, Experience).
3. **Nebenläufigkeit:** Registry-Dateisperre (24 parallele Writer; gleiche Version → Einzelsieger), Lease-Race und `takeover` nur bei abgelaufenem Heartbeat.
4. **Ressourcenbegrenzung:** `limits.py` (RLIMIT_AS/CPU). Bekannte Lücke: RLIMIT_AS verträgt sich nicht mit pyarrow (Nano.03 → MemoryError bei +256 MiB); cgroup-Grenze fehlt.
5. **Leakage:** `datasets.check` (exakt, Shingle, semantisch = Stamm-Jaccard, PII). Grenze: keine echte Paraphrasenerkennung; bei synthetischen Daten nur Warnung.
6. **Governance:** `unt/governance.py` erzeugt nur Vorschlags-Hüllen (`PREPARED_NOT_SUBMITTED`); `promote` bleibt verweigert. Integration ist **nicht** verifiziert.
7. **Fail-closed:** nicht gemessenes Gate = nicht bestanden; geänderte Gates nach Freeze → Fehler; Bridge: unbekanntes Kommando/Schema → Fehler.
8. **Wissenschaftliche Gültigkeit:** Nano.02-Holdout Seed 41 stammt vom selben Generator/Autor (nicht unabhängig); Kalibrator schlechter als triviale Baseline (Brier 0,196 vs. 0,170). Nano.03: Testsplit verbraucht, verkleinerter Lauf (499/300), LS-Abdeckung 1,8 %.

## Nicht Teil des Reviews
RFI (HOLD), Produktion, Promotion, Jeff/JEV/Learning Lab/Weight Evolution/Learning Ratchet (nicht gefunden, nicht ersetzt).
