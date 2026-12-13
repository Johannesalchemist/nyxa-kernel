# Umgang mit den Codex-Befunden (Review m-2de7d346…, Snapshot e80890a)

Alle Aussagen: Entwicklungsnachweis des Autors; Codex hat die Korrekturen noch nicht erneut reproduziert. Kein Status ändert sich (Produktion NO-GO, RFI HOLD).

| # | Codex | Korrektur (Branch `unt01-phase3`) | Regressionstest |
|---|---|---|---|
| H1 | Versionsdatei nicht ans Ledger gebunden | Ledger-Eintrag enthält `version_record_sha256`; `verify_chain` und `load_artifact` prüfen die Versionsdatei (`version_record_tampered`). Ältere Einträge ohne Feld gelten als Legacy. | `test_h1_…` |
| H2 | Doppelte Lease-Übernahme | `takeover`/`heartbeat` atomar unter `flock`, Schreiben per `os.replace`; Heartbeat-Thread (ttl/3) in `run_job`; Lease-Verlust bricht den Lauf an der nächsten Prüfstelle ab. | `test_h2_…` |
| H3 | Qualifikation ohne Messwerte | Gate-Klassen werden nur durch `required`-Gates abgedeckt. | `test_h3_…` |
| H4 | Dataset-Pass bindet Labels nicht, PII nur im Text | Passport enthält `records_sha256` über den ganzen Datensatz (`checksum_full_record`); PII-Scan über alle String-Felder; Adapter-Ausschlüsse und `pii_findings` ebenso. Semantische Paraphrasen bleiben unerkannt (Grenze unverändert). | `test_h4_…` |
| M1 | Ressourcenlimits | Unverändert: `pilot.py` setzt Limits nur mit `--hard-limits`; RLIMIT_AS bricht pyarrow. cgroup-Runner existiert (`unt/cgroup_runner.py`), ist aber noch nicht Standardpfad. Offen. | – |
| M2 | Bridge akzeptiert `toString` | `Object.hasOwn`-Prüfung. | `test_m_bridge_…` |

Nicht verifiziert: Nano.03-Modell-SHA und pyarrow-Verhalten bei Codex (pyarrow fehlt dort, LR-Sum außerhalb des Scratch); Bundle-SHA-Abweichung `01d44dd6` vs. `b6477d8d` (Codex' lokales Bundle, nicht der Admin-Bundle-Hash).

## Nachtrag Re-Review-Vorbereitung (13.12.2026)
- **Commit-Abstimmung:** `4f7155b` (HEAD, ADR-Drift-Nachtrag) ⊃ `b37be22` (ADR-Entwurf) ⊃ `dd43e89` (H1–H4/M2-Korrekturen) ⊃ `99cbe1d` (Phase 3); linear, kein Widerspruch. Gebunden wird der finale, unveränderliche Commit des Re-Review-Snapshots (siehe Antrag).
- **Legacy-Ledger fail-closed:** Register-Einträge ohne `version_record_sha256` (vor dem H1-Fix) machen `verify_chain()` zu `False` und `load_artifact` verweigert (`legacy_version_unbound`), bis `seal_legacy(authority_ref)` den Ist-Zustand explizit als `legacy_seal`-Ledgereintrag bindet. Grenze: Manipulation vor dem Siegel bleibt unentdeckt. Die committeten `evidence/p2/*_ledger.jsonl` sind Legacy-Archive ohne Versionsdateien.
- **Bundle-SHA-Abweichung `01d44dd6` vs `b6477d8d`:** `git bundle create` ist nicht deterministisch (zwei Läufe auf demselben Commit: `883194d7…` vs `91164e42…`; `git archive` allein ist deterministisch `d5101c88…`). Da der Generator das Git-Bundle in den Tarball und dessen SHA in das Bundle-Skript einbettet, liefert jede Neuerzeugung andere Tar-/Bundle-SHAs. Bindend sind Commit, Tree und der Datei-Fingerprint (`files_sha256`), nicht die Bundle-SHA. Beleg lokal, git 2.43.0; Server-A-Verhalten nicht erneut gemessen.
- **Nano.03 nach H4-Fix (gemessen, 2 Läufe):** Modell-SHA `59df43134abec84e5369f6def7db220c2542f140e3dd684500a3d4cad621ae49` in beiden Läufen identisch (lokal, pyarrow 26.0.1, 1 Thread), Verdikt NOT_QUALIFIED. Der frühere SHA `2edc1c9a…` (`evidence/p2`) ist mit dem korrigierten Code **nicht** reproduzierbar: der PII-Scan über alle String-Felder schließt jetzt 320 statt 1 Datensatz aus (Train 231 statt 499 Dokumente, Val 249 statt 300); die Muster-Treffer stammen aus Nicht-Text-Feldern und sind teils vermutlich Fehltreffer (lange Ziffernfolgen). Die Ergebnisse gelten daher für eine kleinere Datenbasis; das alte Passport bleibt historisch. Neuer Nachweis: `evidence/p3/pilot_nano03_after_h4_passport.json`. pyarrow-Verhalten bei Codex (fehlendes pyarrow, RLIMIT_AS-MemoryError) bleibt **unverifiziert**; M1 bleibt **OFFEN**.
