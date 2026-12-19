# Nano.01–12: Bestandsmatrix, Nano.03-Testweg, Nano.02-Plan (Stand 2026-12-14)

Auftrag: Ari/Johannes P0 vom 14.12.2026. Quelle ist ausschließlich der **geprüfte Repo-/Messstand** (Branch `unt01-phase3`, `76c2084`; Evidence `evidence/p3`, `evidence/m1`; `app-factory/nano-slots-registry.json` Stand 11.12.). Alles Lokale ist Entwicklungsnachweis, von Codex nicht reproduziert. **n.v.** = nicht verifiziert. Produktion NO-GO, RFI HOLD.

## 1. Nano.03 – belegter Status und zulässiger Testweg
**Belegt:** Datenherkunft LR-Sum eng (`bltlab/lr-sum`), CC BY 4.0 laut Datensatzkarte, SHA-256 = HF-LFS-oid (train `2df16925…`, validation `a1952d57…`, test `28ecfe90…`; Passport `app-factory/NANO03-CORPUS-PASSPORT-20261211.md`). Test-Split verbraucht, nur Train/Validation nutzbar. Lokal (Sandbox, **ohne** cgroup): 2 identische Läufe, minimierte Variante 499/298 Dokumente, Modell-SHA `2edc1c9a…`, NOT_QUALIFIED (`fresh_independent_holdout`, `calibration_ece`, `base_beats_lead2`, `sem_*` verfehlt; Sem 0,2167 < PosOnly 0,2358).
**Nicht belegt:** Lauf unter erzwungenen cgroup-Limits (M1 für Nano.03 OFFEN).
**Prüfung Server A (nur lesend, nichts installiert):** Python 3.10.12, `venv`+`ensurepip` vorhanden, 9,1 GB frei, PyPI und HuggingFace erreichbar, `pyarrow` fehlt, Daten fehlen, `systemd --user` degraded aber nutzbar (Nano.02 lief dort).
**Zulässiger isolierter Weg (braucht Freigabe, ich führe nichts aus):**
1. Eigene venv nur für diesen Lauf, z. B. `~/unt-nano03-venv` (keine globale/Benutzer-Installation), `pyarrow` + `numpy` gepinnt mit `--require-hashes` (Hashes vorab aus PyPI-Metadaten festhalten).
2. Daten nur `train`+`validation` (kein `test`) in ein eigenes Verzeichnis `~/unt-nano03-data/`, Modus 0700, Download von der Original-URL, SHA-256 gegen die obigen Werte prüfen, sonst Abbruch.
3. Lauf unverändert über `pilot.py` (cgroup v2: Basis + 256 MiB, 1 Worker/1 Thread, CPUQuota 100 %, Swap 0, 900 s, keine GPU, keine Kosten), zweimal, Modell-SHA vergleichen; Passport mit `isolation`-Block.
4. Rückbau: venv und Datenverzeichnis löschen (auf Wunsch).
**Freigabe nötig von Johannes/Ari:** (a) venv + gepinnte Installation auf Server A, (b) Datendownload dorthin. Alternativ: autorisierter anderer Host mit systemd-User (derzeit keiner benannt).

## 2. Nano.02 – Qualitätslücke und kleinster Schritt
Gemessen (lokal, `f39f274`/`7300c52`; Server A zweimal erzwungen, Modell-SHA gleich): NOT_QUALIFIED, 8 Gates verfehlt.
| Lücke | Messwert | Ursache (aus Metriken) |
|---|---|---|
| OOD-Abstention | `ood_abstain_rate` 0,0; Genauigkeit F4/F6 0,0 | Modell antwortet immer; Regelbaseline N1 erreicht dort 0,49/0,27 |
| Kalibrierung | ECE 0,183 (>0,10); Brier 0,196 > triviale Basis 0,170; Logloss 0,686 ≈ ln 2 | Konfidenzen ≈ 0,5 bei Genauigkeit 1,0 (Unterkonfidenz; Platt auf Validation mit Acc 1,0 degeneriert) |
| Selektive Genauigkeit | 0,783 | Folge der Kalibrierung |
| Baseline-Marge | F3a/b/c: Modell 1,0 gegen beste Baseline 1,0, Gate verlangt +0,10 | **Gate rechnerisch unerreichbar** (Deckeneffekt), kein Modellfehler |
**Kleinster sinnvoller Schritt (eine Iteration, deterministisch, 3 Seeds, ≤1 h CPU):** (1) Abdeckungsbasierte Abstention/Fallback: ohne Lexikon-/Cue-Treffer abstinieren bzw. auf die Regel-Untergrenze N1 zurückfallen; (2) ein Temperatur-Parameter, auf einem **eigenen Kalibrierungs-Split gemischter Familien** gefittet (nicht Holdout, nicht Validation). Kein neues Training, keine Schleife. **Abbruchregel:** Erfüllt eine Iteration `abstain_on_ood`, `calibration_*` und `selective_acc` nicht, wird gestoppt und berichtet. **Entscheidung für Ari/Johannes (Gates sind eingefroren, ich ändere sie nicht):** Marge-Gate durch ein Nicht-Unterlegenheits-Kriterium mit Konfidenzintervall ersetzen, wenn die Baseline ≥ 0,95 liegt (neues versioniertes Gate-Set). Unabhängiger Holdout bleibt Codex-Aufgabe.

## 3. Bestandsmatrix
Spalten: Typ | Implementierung/Training | Qualifikation (Evidenz) | Installation | API/Gateway | Android-App | Blocker → nächster Schritt.
| # | Zweck | Typ | Impl./Training | Qualifikation | Install. | API/Gateway | Android | Blocker → nächster Schritt |
|---|---|---|---|---|---|---|---|---|
| 01 | Intent | Regeln, Modell optional | nur Spezifikation (`NANO01-SPEC.md`); Registry: Baseline-Messung (MASSIVE-Lauf), Regelbaseline nicht gebaut | keine | n.v. (kein Artefakt) | n.v. | n.v. | MASSIVE-Daten fehlen lokal, Download braucht Freigabe → Regelbaseline + Holdout |
| 02 | Sentiment | Hybrid/relationales Modell | implementiert, trainiert (CPU, Server A 2×, SHA `6a58b752…`) | NOT_QUALIFIED (8 Gates, s. §2) | Dev-Artefakt-Skript im Repo, Artefakte selbst nicht im Git: n.v. | n.v. | n.v. | OOD/Kalibrierung/Gate-Marge → §2 |
| 03 | Summary | Extraktiv + LR-Ranking | implementiert, trainiert (Realtext, lokal) | NOT_QUALIFIED (Evidenz `evidence/p3`; Test-Split einmalig verbraucht) | n.v. | n.v. | n.v. | kein Vorteil ggü. Lead-2, Holdout fehlt; Testweg §1 |
| 04 | Keywords | deterministisch | implementiert, Pilot gelaufen | NOT_QUALIFIED (`independent_holdout`, `calibration_ece`) | n.v. | n.v. | n.v. | unabhängige Annotation durch Codex, reale lizenzgeklärte Texte |
| 05 | Sprache | deterministisch/Naive Bayes | implementiert, Pilot gelaufen | NOT_QUALIFIED (unseen_vocab, short, holdout, ece) | Dev-Artefakt (Skript) n.v. | n.v. | n.v. | Realtexte (Wikipedia-Passport) statt Synthetikvokabular |
| 06 | Safety | Regelwerk + Modell darf nur verschärfen | implementiert (Floor), Dev-Modell | NOT_QUALIFIED (G3, Leakage-Check, Holdout, Kalibrierung) | n.v. | n.v. | n.v. | Policy-Katalog durch Owner, Beinahe-Treffer-Daten |
| 07 | Routing | Regeltabelle | implementiert | NOT_QUALIFIED (G3 Adversarial ~36 %, Holdout, Leakage) | n.v. | n.v. | n.v. | Modulliste der App (Build001) fehlt im Repo |
| 08 | Entitäten | Regeln + BIO-Modell | implementiert, trainiert (synthetisch) | NOT_QUALIFIED (Holdout, Leakage, Kalibrierung); Registry: synthetisch dev-qualifiziert | n.v. | n.v. | n.v. | NER-Datenpassport fehlt |
| 09 | Relationen | Muster + Modell | implementiert, trainiert (synthetisch) | NOT_QUALIFIED (G2 Passiv/Negation, Shortcut) | n.v. | n.v. | n.v. | hängt an 08, Gedächtnis-Governance |
| 10 | Memory-Recall | **kein Modell** (governter Abruf) | Registry: `REDEFINED_AS_GOVERNED_RETRIEVAL`; Tool `nyxa_memory_recall_candidates` existiert | n. a. (keine Modellqualifikation) | Dienstseitig vorhanden, App n.v. | n.v. | n.v. | **Scope-Entscheid:** zählt als „Modell"? |
| 11 | Planning | größer als Nano | nicht implementiert | keine | – | – | – | **Scope-Entscheid** (Thinking 2.0/PSL) |
| 12 | Reflection | größer als Nano | nicht implementiert | keine | – | – | – | **Scope-Entscheid** (Thinking 2.0 Evaluator) |
**Querschnitt:** `core/Build001.kt` (Slot-Zustand `NOT_CONFIGURED` ohne `nano/<id>.bin`) liegt **nicht** in diesem Repo; Gewichtsdateien und App-Integration sind damit nicht verifiziert. Gateway: `nyxa-mobile-gateway` läuft auf dem Host (Details/Credential nicht lesbar, nicht umgangen); `nyxa-android-adapter` ist dort `inactive`, `/ready` am Adapter-Endpunkt antwortet 503 (Voraussetzungen nicht erfüllt). Die UNT-Verträge `mobile.py` (Inferenz-/Update-Manifest, Trainingspolitik) sind reine Verträge ohne Laufzeit.

## 4. Priorisierter Fertigstellungsplan bis zur nutzbaren App
0. **Scope klären (blockiert „zwölf"):** Nano.10 (Abruf), 11, 12 sind laut Registry keine Nano-Modelle. Entscheid: Neudefinition der Abnahme (z. B. 9 Nano-Modelle + 10 als Dienst + 11/12 eigenes Programm) oder Nano-taugliche Verkleinerung.
1. **Laufzeit und Zielhardware binden** (ONNX Runtime oder TFLite, Mindest-RAM, ABI) und das Build001-Repo/`Build001.kt` zugänglich machen; ohne beides bleibt jede Android-Aussage n.v.
2. **Qualifikationsgrundlage:** unabhängige Holdouts durch Codex (Slots 02, 04, 05, 06, 07, 08), Gate-Set-Korrektur (Marge), Kalibrierung einheitlich.
3. **Slots nach Nutzen/Aufwand:** 05 und 04 (deterministisch, schnell) → 02 (§2) → 07/06 (Regelwerk, Policy durch Owner) → 08/09 → 03 → 01.
4. **Ausführungskette:** Artefakt (Hash, Lizenz) → Registry-Zustand SHADOW → Gateway-Endpunkt → App-Aufruf → Rückweg; erster End-to-End-Nachweis mit **einem** deterministischen Slot (05) als Pfadbeweis, dann Rest.
5. **Nachweis je Modell:** App-Aufruf bis Modell und zurück mit Hash-gebundenem Ergebnis; Trainingsläufe/grüne Tests zählen nicht.

## 5. Erforderliche Freigaben
- (A) venv + gepinnte Installation und Datendownload auf Server A für Nano.03 (§1) – Johannes/Ari.
- (B) Scope-Entscheid zu Nano.10/11/12 und neue Abnahmedefinition – Johannes.
- (C) Neues Gate-Set (Marge-Kriterium) – Ari/Johannes.
- (D) Zugang zum Android-Repo/`Build001.kt` und Laufzeit-Entscheid – Ari/Johannes.
- (E) Codex: unabhängige Holdouts; neuer Snapshot (`76c2084` + dieser Stand) erst auf Aris Rückmeldung (Passkey-Antrag danach).

## Aktualisierung 2026-12-14 (Fertigstellungsauftrag, Stand nach Commit d2d51db)
| Slot | Implementierung | Qualifikation | Unabh. Evaluation | Android | Ressourcen | Passport | Produktion |
|---|---|---|---|---|---|---|---|
| 05 language | Kotlin-Interpreter + Bündel, 36/36 Parität (JVM) | NOT QUALIFIED (DEV_ARTEFACT, synthetisch) | offen (Codex-Holdout) | Debug-APK 5b1901ad… gebaut/signiert (Debug-Schlüssel), **nicht auf Gerät gelaufen** | JVM: 14–21 ms Laden, +4,5 MiB, 0,05 ms/Inferenz | Entwicklungsnachweis `android-nano05/EVIDENCE-20261214.md` | NO-GO |
| 03 summary | Adapter vorhanden, Training lokal | NOT_QUALIFIED | offen | – | M1 offen (venv) | Passports lokal | NO-GO; Admin-Bundle eingereicht, wartet auf Passkey |
| 02 sentiment | Adapter, Kalibrierung gemessen | NOT_QUALIFIED (Gate v1/Phase-2) | Gate-Set `nano02-gates-v3-proposed` zur Codex-Prüfung | – | cgroup gemessen (M1) | Passports unverändert | NO-GO |
| 10 memory-recall | Spezifikation (`NANO-10-11-12-PROGRAMME`) | nicht begonnen | Fragenset von Codex | – | – | – | NO-GO |
| 11 planning / 12 reflection | Programmspezifikation | nicht begonnen | Evaluator/Faultset unabhängig | – | – | – | NO-GO |
Übrige Slots unverändert (siehe Tabelle oben).
