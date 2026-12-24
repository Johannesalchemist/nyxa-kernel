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

## Re-Review Codex (Snapshot fb70bf1, Ergebnis m-9b6eef47 seq 3, result_sha256 `3e6207c836c7b88d5c57e0f3fb4cfb7ce8642d7e52d90b7092b93c4584026eec`)
Codex bestätigte Commit/Tree/Fingerprint, H3, M2, JEV-Ablehnung, Adaptive SHADOW, Recall untrusted, Legacy-Sperre. Offen/neu und Umgang (Autorenkorrektur, **nicht** von Codex erneut geprüft):

| Befund | Korrektur | Test |
|---|---|---|
| H1 teilweise: `load_artifact` prüft Ledger-Kette nicht | `_chain_ok()` zuerst; sonst `ledger_chain_invalid` | `test_rereview_h1_…` |
| H2 teilweise: Besitz hängt am Holder-Namen | `run_job` vergibt eindeutige Kennung je Lauf (`name#uuid`); `takeover` mit gleicher Kennung abgelehnt | `test_rereview_h2_…` |
| H4 teilweise: Passport ohne `records_sha256` wurde akzeptiert; Nano.03 scannt/bindet nur 3000 Zeichen/ID+Ausschnitt | `check` verlangt `records_sha256` (fail closed); Zahlenfelder werden gescannt; Nano.03 scannt Volltext und bindet Volltext + Referenz | `test_rereview_h4_…` |
| `slotprog` meldet `holdout_leakage_checked=1` obwohl geprüfte Seed-11-Sicht ≠ trainierte/bewertete Daten | Metrik jetzt immer 0 (nicht gemessen), zusätzlich `dataset_check_covers_training_data=0`; Nano.06/.07 verfehlen das Gate | `test_rereview_slotprog_…` |
| Mobile: unbekannter Slot / `new_sha=None`; NaN erlaubt | Slot muss existieren, SHAs 64-hex, Zahlen endlich und nicht bool | `test_rereview_mobile_…` |
| **M1 OFFEN** | unverändert; `pilot.py` nutzt den cgroup-Runner nicht standardmäßig | – |
| Nano.03: pyarrow fehlt bei Codex; Telefonregex trifft ID `article-2026…` | **Unverifiziert / offen.** Regex nicht abgeschwächt (Datenschutzgate); Fehltreffer-Anteil ungeklärt; Entscheidung des Owners nötig (z. B. ID-Felder gezielt ausnehmen). Modell-SHA nach Korrektur weiter `59df4313…`. | – |

Evidence aktualisiert: `evidence/p3/pilot_nano03_after_h4_passport.json`, `pilot_nano06_passport.json`, `pilot_nano07_passport.json`.

## Owner-Entscheidung 13.12.2026: ID-Felder vom Telefonscan ausnehmen (umgesetzt, eng) – und gemessene Ursache der 320 Ausschlüsse
- **Umgesetzt (`datasets.pii_hits`, Passport-Feld `id_fields`):** In deklarierten Kennungsfeldern (≤ 80 Zeichen, Format `ID_RE`: beginnt mit Buchstabe, `[-_.]`-getrennt) entfällt nur das Telefonmuster; E-Mail/IBAN bleiben dort aktiv, reine Ziffernfolgen nie ausgenommen, alle anderen Felder voll gescannt, Deklaration im gebundenen Passport. Tests: `test_owner_decision_id_field_exemption_is_narrow`.
- **Messung (Nano.03, 500 Train-Dokumente):** Die Ausnahme verändert das Ergebnis **nicht** (weiter 320 Ausschlüsse, Modell-SHA `59df4313…`). Die Treffer stammen aus **`url`** (269) und **`title`** (7), Muster Datumsfolgen im Pfad (z. B. `…/a-13-56-74-2005-07-01-voa42-68967707`), 1× `text`; **nicht** aus dem `id`-Feld. Es sind Fehltreffer des Telefonmusters auf URL-/Datumsstrings.
- **Offen (Owner-Entscheidung):** Soll `url` als Fundstellenfeld ebenfalls (nur Telefonmuster, nur bei Format `https?://…` ohne Leerzeichen) ausgenommen werden? Nicht umgesetzt. `title` (7) und `text` (1) bleiben ausgeschlossen.

### Umsetzung 2. Teil (Owner-Entscheidung „Ja", 13.12.2026): `url` als Fundstellenfeld
`datasets.pii_hits(r, id_fields, locator_fields)`; Passport-Feld `locator_fields`. In deklarierten Fundstellenfeldern entfällt **nur das Telefonmuster**, **nur** bei Format `https?://…` ohne Leerzeichen (≤ 500 Zeichen); E-Mail/IBAN bleiben aktiv, nicht deklarierte Felder (`title`, `text`) voll gescannt. Test: `test_owner_decision_url_locator_exemption_is_narrow`.
**Messung Nano.03 (lokal, 1 Lauf, repro_match 1):** PII-Ausschlüsse 16 statt 320; Train 492, Val 292 Dokumente; Modell-SHA `5ce1b68859ef…` (vorher `59df4313…`); Verdikt weiter **NOT_QUALIFIED** (ROUGE-1 Base 0,2298 / PosOnly 0,2361 / Sem 0,2275). Gilt erst nach Codex-Prüfung; pyarrow bei Codex weiterhin nötig. Evidence: `evidence/p3/pilot_nano03_after_h4_passport.json`.

## Re-Review Runde 2 (Codex m-5d5932dd…, COMPLETED 2026-12-13T19:38:05Z, Event-result_sha256 `76e991ed249f85af3d8a412c398286c1bebd60aeb693abebcdbd4d2b7b5f23ce`)

Hinweis: Der im Ergebnistext selbst genannte `result_sha256` (`40951fe1…`) weicht vom Server-Event-Hash ab; verbindlich ist der Event-Wert. Gebunden an `e8c1dff` / Tree `6c65995c…`; Tests bei Codex: 106 bestanden, 3 übersprungen. M1 bleibt **OFFEN**; Nano.03 ohne pyarrow bei Codex weiter unverifiziert.

| Befund Codex R2 | Behebung (Entwicklungsnachweis, nicht von Codex geprüft) |
|---|---|
| H2: `release` ohne Lock löscht übernommene Lease | `release` läuft unter demselben `_llock` wie heartbeat/takeover |
| H4: Scanner überspringt Dictionary-Schlüssel | Schlüssel werden mitgescannt |
| Datenschutz: ID-/URL-Ausnahme lässt Rufnummern durch (ID-Präfix, URL-Pfad) | Ausnahme nur noch für Datums-/Zeitstempelanteile (`DATE_RE`); übrige Ziffernfolgen werden weiter als Rufnummer geprüft |
| Prozentkodierte E-Mail im URL-Parameter übersehen | Rohtext + bis zu 2× prozentdekodierte Fassung werden gescannt |
| Mobile: `evidence_passport_sha` beliebiger Wert | 64-Hex Pflicht (`evidence_passport_sha_invalid`) |
| Mobile: sehr große Integer → `OverflowError` | als ungültig behandelt (nicht erlaubt) |

Tests lokal: p3 39 (1 Skip), p2 47, p1 25, alle grün (neu: `test_r2_*`).

**Folge für Nano.03 (gemessen, 1 Lauf, `repro_match` 1):** PII-Ausschlüsse wieder **316** (statt 16), Train 235 / Val 249, Modell-SHA `b35d62aa…`, weiter NOT_QUALIFIED. Evidence: `evidence/p3/pilot_nano03_after_r2_passport.json`. Ursache: reale URLs enthalten neben dem Datum weitere Ziffernfolgen (z. B. `…-voa42-68967707-12345`), die von einer Rufnummer nicht unterscheidbar sind. Die engere, fail-closed Regel ist damit sicherer, kostet aber Datenbasis. **Offene Owner-Entscheidung:** Ausnahme bewusst weiter eng halten (aktueller Stand) oder ein anderes, belegbar unbedenkliches Kriterium für URL-Fundstellen festlegen (z. B. Telefonscan nur auf den Query-String, Pfad nicht). Keine Lockerung ohne Entscheidung.

## Owner-Entscheidung 13.12. (nach Prüfung von a3e996b) und Umsetzung in `f39f274`

Entscheidung: URL-Ausnahme bleibt eng, **keine** Query-String-Lockerung. Stattdessen **Datenminimierung**: Nano.03 benötigt nur `id`, `text`, `summary`; `url`/`title`/weitere Metadaten werden vor Scan, Passport und Training entfernt (`KEEP` in `nano03_rt.py`). Provenienz bleibt über Quelldatei-SHA256 (`file_sha256`) + Datensatzkennung (`id`). Treffer in verworfenen Metadaten werden nur statistisch gezählt (`dropped_metadata_pii_hit_records`), nie zum Training verwendet. Alle übernommenen Felder werden vollständig gescannt (`id` nur mit der engen Datums-/Zeitstempel-Ausnahme).

Weitere Korrekturen aus der Owner-Prüfung: Die Datumsausnahme (`strip_dates`) verlangt jetzt Zifferngrenzen (keine eingebetteten Folgen) und ein **gültiges** Datum/gültige Uhrzeit. 4 neue Tests (`test_r3_*`: ungültige Daten, eingebettete Ziffernfolgen, 80/81-Zeichen-Grenze (zuvor deaktiviert, jetzt aktiv), Minimierung + Code-Bindung). Passport bindet jetzt den tatsächlich ausgeführten Code: `commit`, `code_tree`, `code_dirty` (ein Lauf mit `code_dirty=true` ist kein commitgebundener Nachweis; der Lauf von a3e996b zeigte fälschlich `e8c1dff`, weil die Änderungen noch nicht committet waren).

**Vergleichslauf (Commit `f39f274`, `code_dirty=false`, je Variante 2 Läufe, jeweils identisch, `repro_match` 1):**

| Variante | Train/Val | PII-Ausschlüsse | Verworfene-Metadaten-Treffer | Modell-SHA | R1 Base / PosOnly / Sem | Verdikt |
|---|---|---|---|---|---|---|
| current (url/title im Scan) | 235 / 249 | 316 | – | `b35d62aa…` | 0,2273 / 0,2438 / 0,2390 | NOT_QUALIFIED |
| minimized (Standard) | 499 / 298 | 3 | 334 Datensätze (url/title) | `2edc1c9a…` | 0,2269 / 0,2358 / 0,2167 | NOT_QUALIFIED |

Die Datenbasis steigt von 235/249 auf 499/298 ohne Lockerung des Scanners; nur Felder, die das Modell nie sieht, entfallen. Sem liegt in der minimierten Variante unter PosOnly (kein semantischer Mehrwert gemessen). Evidence: `evidence/p3/pilot_nano03_minimized_passport.json`, `pilot_nano03_current_variant_passport.json`. Entwicklungsnachweis, nicht von Codex reproduziert. M1 bleibt OFFEN (separat).

## M1 Ressourcenlimits (Commit `7300c52`, Owner-Auftrag 13.12.)

- `pilot.py` startet **standardmäßig isoliert** (`run_enforced`, cgroup v2 über `systemd-run --user`). Ohne Isolation: Abbruch mit Code 3 (`isolation_unavailable`), **kein** ungebremster Lauf. Training läuft nur noch mit `--inner` innerhalb des Runners.
- Limit = gemessene Basis (Importe ohne Training, Probe) + 256 MiB; 1 Worker, 1 Thread (BLAS/OMP=1), CPUQuota 100 %, `TasksMax` 16, Swap 0, max. 900 s, keine GPU, keine Kosten.
- Wirkung im Passport (`isolation`): Limits, systemd-Result, Laufzeit, CPU, Spitzen-RSS (Selbstmessung `VmHWM`), Threads, Abbruchklasse. Auf systemd 249 gibt es keinen cgroup-Speicherspitzenwert; der RSS-Wert ist die Selbstmessung des Trainingsprozesses.
- **OOM-Test korrigiert** (Owner-Befund bestätigt: jeder Code ≠ 0 galt als Erfolg): Klassifikation nur über das systemd-Urteil (`oom-kill`, `timeout`, `success`/`exit-code`, Startfehler = kein Result). Der Live-Test prüft `oom_kill` **mit Kontrolle** (gleiches Limit, kleine Allokation = ok) sowie `timeout`, `start_failed` und `failed` getrennt; Offline-Tests mit realen systemd-Ausgaben, auch Fälschungsversuch durch Kindausgabe (letztes Vorkommen zählt).
- **Gemessen auf Server A** (`evidence/m1/nano02_enforced_serverA.json`): Nano.02 zweimal erzwungen, Limit 287 MiB (Basis 30,3 + 256), Spitzen-RSS ≈ 50,6 MiB, CPU ≈ 18 s, 1 Thread, Result success; **Modell-SHA in beiden Läufen identisch** (`6a58b752…`), NOT_QUALIFIED. Negativtests live grün.
- **Nano.03 unter erzwungenen Limits: nicht gemessen.** Server A hat kein pyarrow und keine LR-Sum-Daten (Nachinstallation wäre eine Änderung am Server und braucht eine Freigabe); lokal gibt es kein `systemd --user`. M1 gilt daher nur für Nano.02 als belegt, für Nano.03 bleibt es **OFFEN**.
