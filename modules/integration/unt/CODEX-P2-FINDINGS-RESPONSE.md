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
