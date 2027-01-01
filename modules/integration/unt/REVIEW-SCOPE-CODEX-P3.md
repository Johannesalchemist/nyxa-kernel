# Review-Umfang Codex – UNT-01 Re-Review (Korrekturen + Phase 3)

Alle Ergebnisse sind **Entwicklungsnachweise des Autors**; nichts ist von Codex reproduziert. Produktion NO-GO, RFI HOLD, Nano.02–09 NOT_QUALIFIED. Kein Self-Approval. Vorheriger Snapshot `e80890a` bleibt erhalten (Rollback-Ziel).

**Bindung:** Der Snapshot ist an Commit **und Tree** gebunden (siehe Antrag); die Bundle-/Tar-SHA ist wegen nichtdeterministischem `git bundle` kein Vergleichswert (Details: `CODEX-P2-FINDINGS-RESPONSE.md`, Nachtrag).

## Zu prüfen (Regressionstests in `test_unt_p3.py`, Klasse `CodexP2Findings`)
- H1 Registry/Ledger-Bindung · H2 atomarer Lease-Takeover + Heartbeat · H3 Klassenabdeckung nur durch required-Gates · H4 Voll-Datensatz-Hash + PII über alle Felder · M2 Bridge `hasOwn`.
- **Legacy-Ledger fail-closed:** ungebundene ältere Einträge → `verify_chain()` False / `load_artifact` verweigert, bis `seal_legacy(authority_ref)`; Grenze: Manipulation vor dem Siegel unentdeckt.
- **M1 Ressourcenlimits: OFFEN** (cgroup-Runner vorhanden, nicht Standardpfad; `pilot.py` ohne `--hard-limits` unbegrenzt; RLIMIT_AS bricht pyarrow). Bitte als offenen Befund bewerten, nicht als behoben.
- Nano.03: Modell-SHA nach H4 `59df4313…` (2 Läufe lokal identisch); alter SHA `2edc1c9a…` nicht mehr reproduzierbar, weil der PII-Scan jetzt 320 statt 1 Datensatz ausschließt (Datenbasis 231/249 statt 499/300). pyarrow muss bei Codex vorhanden sein, sonst bleibt Nano.03 unverifiziert.
- Phase 3 (neu, ungeprüft): `unt/adaptive.py` (nur SHADOW), `unt/adapters/{slotprog,nano04_kw,nano05_lang}.py`, JEV-Bridge (SHA-gepinnt, fail-closed), `unt/cgroup_runner.py`, `unt/mobile.py`, `governance.event_from_recall`.
- ADR-Entwurf Mailbox (`modules/integration/agent-mailbox/ADR-MAILBOX-SUMMARY-VIEW-DRAFT.md`): nur Doku, gehört zum bestehenden P0-Paket `m-3e427a6f…`; keine Laufzeitänderung.

## Reproduktion
`cd modules/integration/unt && OMP_NUM_THREADS=1 python3 -W ignore test_unt.py` (25) · `test_unt_p2.py` (47; LR-Sum-Test wird ohne Datensatz übersprungen) · `test_unt_p3.py` (30; 1 Skip ohne systemd; JEV-Test nur mit `UNT_JEV_SRC`).

## Antragshistorie
Erster Passkey-Antrag `e72cbfce-49fe-4589-b295-3ad38d0803e2` (Bundle `8ffd27df`, Commit `97f5ec1`) ist nicht freigegeben worden und verfallen; wegen identischem Bundle-Hash wurde dieser Commit mit einer reinen Dokumentationsänderung erneuert. Inhaltlich unverändert zu `97f5ec1`.

## Runde 2 (Re-Review der Autorenkorrekturen zu `m-9b6eef47`, result_sha256 `3e6207c8…`)
Zu prüfen: H1 `load_artifact` + Ledger-Kette (`ledger_chain_invalid`) · H2 eindeutige Lease-Kennung `name#uuid`, `takeover_same_holder` · H4 `records_sha256` Pflicht (`records_sha256_missing`), Zahlenfelder im PII-Scan, Nano.03 Volltext+Referenz im Passport · `slotprog`: `holdout_leakage_checked` immer 0, `dataset_check_covers_training_data=0` (Nano.06/.07 verfehlen das Gate bewusst) · Mobile: Slot/64-hex/endliche Zahlen. Tests: `test_unt_p3.py` Methoden `test_rereview_*` (35 Tests, 1 Skip), `test_unt_p2.py` 47, `test_unt.py` 25.
**Weiterhin OFFEN (nicht behoben):** M1 Ressourcenlimits (`pilot.py` ohne cgroup-Runner); Nano.03-Verifikation (pyarrow bei Codex fehlt; Telefonregex trifft ID-Felder wie `article-2026…`, Fehltreffer-Anteil ungeklärt, Owner-Entscheidung zu ID-Feldern offen; Datenschutzgate unverändert).

## Runde 2 – Nachtrag (Owner-Entscheidung zu PII-Fehltreffern)
Zusätzlich zu prüfen: `datasets.pii_hits(r, id_fields, locator_fields)` – in deklarierten Kennungsfeldern (`id`, ≤80 Zeichen, Format beginnt mit Buchstabe) und Fundstellenfeldern (`url`, `https?://` ohne Leerzeichen) entfällt **nur das Telefonmuster**; E-Mail/IBAN bleiben aktiv, reine Ziffernfolgen nie ausgenommen, Deklaration im gebundenen Passport (Tests `test_owner_decision_*`). Bitte gezielt auf Umgehung prüfen (PII in `id`/`url` verstecken).
Nano.03 danach (Autor, lokal): PII-Ausschlüsse 16 statt 320 (Treffer waren Datumsfolgen in `url`/`title`), Train 492 / Val 292, Modell-SHA `5ce1b688…`, weiter NOT_QUALIFIED. pyarrow bei Codex nötig, sonst unverifiziert. Ausgehend von Commit `aa28d53`.
