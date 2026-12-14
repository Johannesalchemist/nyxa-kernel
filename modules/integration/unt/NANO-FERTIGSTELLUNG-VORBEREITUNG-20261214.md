# Fertigstellungsauftrag P0: Vorbereitung (2026-12-14)

Status aller Aussagen: **Entwicklungsnachweis**, nichts installiert, nichts auf Servern geändert, keine Produktion (NO-GO), RFI HOLD. Ergänzt `NANO-STATUS-MATRIX-20261214.md`.

## 1. Android und Nano.05 (höchste operative Priorität)

### 1.1 Befunde (nur lesend erhoben)
| Punkt | Befund |
|---|---|
| Android-Repo | `/home/jo/nyxa-android-appfactory-v1` auf `ubuntu-4gb-nbg1-1`, Branch `claude/build-001` (HEAD `0f7fa48`). Paket `eu.future24.nyxanative`, minSdk 28, targetSdk 35, Kotlin/Compose, 53 Dateien. |
| Laufzeit-Abhängigkeiten der App | nur Compose/androidx. **Weder ONNX Runtime noch TFLite.** |
| Nano-Vertrag in der App | `core/Build001.kt` `NanoSlots`: 12 Rollen, Slot-Id `nano.NN.<rolle>`, Gewichte `filesDir/nano/<id>.bin`. Datei vorhanden → `DEGRADED` („Gewichte da, Runtime nicht gebunden"), sonst `NOT_CONFIGURED`. `models.nano12` = `NOT_AVAILABLE`, nichts simuliert. |
| „Adapter inaktiv" | Der Android-Adapter (`android_adapter.py`, v2) läuft auf `ubuntu-4gb-nbg1-2` als **freier Prozess** (PID 2082733, seit 10.12.), **nicht** als systemd-Unit. `systemctl status nyxa-android-adapter` → „not found" (auf nbg1-1 „inactive": falscher Host). Ein Statusprüfer, der die Unit abfragt, meldet daher „inaktiv". Der Prozess selbst antwortet. |
| HTTP 503 | `GET :7101/ready` → 503, `paths: {native: true, web: false}`. Einziger fehlgeschlagener Check: `capacitor_template` (`/home/deploy/android-build-toolchain/bb-app`, Web/Capacitor-Pfad). SDK 35/36, build-tools, Gradle 8.9, JDK-Image, Platz (16,4 GB) und Kapazität: bestanden. |
| Konsequenz | Der **native Kotlin/Gradle-Pfad ist bereit** (`/native/jobs`, `/native/build-sync`); früherer nativer Job e4a374bf (Commit `dae14e7f`, `claude/build-001`) war erfolgreich. Das 503 betrifft nur den nicht benötigten Web-Pfad. |

### 1.2 Behebung (Vorschlag, noch nicht ausgeführt)
1. **Readiness-Semantik** (Repo-Änderung am Adapter, reversibel): `/ready` meldet 200, wenn der **angeforderte** Pfad bereit ist (`/ready?path=native`), 503 nur bei Fehlen des angeforderten Pfads. Test: Statusprüfung ohne `capacitor_template` bleibt grün für native.
2. **Dauerbetrieb**: vorhandene Unit `nyxa-android-adapter.service` (liegt im Repo) auf nbg1-2 installieren und den freien Prozess ablösen. Das ist ein Serviceeingriff → **Freigabe Johannes** (siehe 6).
3. Wirkungsnachweis: `/ready` 200 für native, ein nativer Job erzeugt eine APK mit passendem Commit.

### 1.3 ONNX Runtime vs. TFLite vs. direkter Artefaktinterpreter
Maßstab sind die **tatsächlichen** Modellanforderungen:

| Kriterium | Nano.05 (language) | Nano.02 (sentiment) | ONNX Runtime | TFLite |
|---|---|---|---|---|
| Modellform | Naive Bayes, Zeichen-1–3-Gramm-Tabelle `logp`/`unk` (`weights.json`, 109 KB, 4 Sprachen, 1499 Trainingsbeispiele) | gehashte logistische Regression (`weights.json`, 56 KB) | braucht Tensor-Graph | braucht Tensor-Graph |
| Operationen | Summe von Log-Wahrscheinlichkeiten, Sortierung, Rand | Hash, Dot-Product, Sigmoid | Export nötig, trivialer Graph | Export nötig |
| Neue native Abhängigkeit | keine | keine | ~10 MB/ABI + JNI | ~2–4 MB/ABI |
| Parität zum Python-Artefakt | exakt prüfbar mit `vectors.json` (36 Fälle) | dito | Gleitkomma-Abweichungen möglich | dito |

**Empfehlung:** für Nano.05 (und 02) einen **reinen Kotlin-Interpreter des vorhandenen Artefaktformats** (`nyxa-nano-artifact-v0`: `manifest.json` + `weights.json`), mit Hash-Bindung (SHA-256 aus Manifest) und Paritätstest gegen `vectors.json`. Gründe: keine neue Abhängigkeit, kein Format-Export (der Trainer und der gemessene Passport bleiben unverändert), deterministisch prüfbar. ONNX/TFLite werden erst relevant, wenn ein Slot wirklich Tensor-Operationen braucht (derzeit keiner). Diese Entscheidung ist reversibel und beeinflusst die Modellqualifikation nicht.

Vorgemerkte Details: Dateiname in der App `nano.05.language.bin` (Slot-Id) vs. Registry-Id `nano.05` und Artefakt `nano05-language-nb-dev1`. Vorschlag: die App lädt `nano.05.language.bin` als **ZIP/JSON-Bündel** (Manifest + Gewichte), der Loader prüft das Manifest-Hash, bevor der Zustand von `DEGRADED` auf `READY_DEV` wechselt. Der Zustand `READY_DEV` darf nie „Produktion" anzeigen.

### 1.4 Ende-zu-Ende-Kandidat Nano.05 (Vorbereitung)
Kette: App-Eingabe → `NanoSlots.invoke("nano.05.language", text)` → Kotlin-Interpreter → `{lang|null, margin}` → Anzeige + Evidenz-Event („Modell-Hash, Eingabe-Hash, Ausgabe") → zurück zum Prüfer.
Nachweisstufen (strikt getrennt):
1. **Entwicklungsnachweis**: Kotlin-Paritätstest gegen alle 36 `vectors.json`-Fälle, Unit-Test in Gradle, APK baut über den nativen Adapter-Pfad.
2. **Modellqualifikation**: unabhängiger Holdout durch Codex (vorhandene synthetische Metriken zählen nicht; Realtext nicht belegt). Bis dahin Status `DEV_ARTEFACT`.
3. **Produktionsfreigabe**: eigene APK-Freigabe durch Johannes für die benannte APK. NO-GO.
Ob die Kette bis in die App funktioniert, wird erst durch einen Lauf auf einem Gerät/Emulator mit dem Hash des installierten Artefakts bewiesen. Das ist **nicht** geschehen.

Schreibzugriff auf das Android-Repo (Patch in `core/Build001.kt` + neuer Interpreter): ein Mandat dafür habe ich nicht belegt. Ich bereite den Patch als Dateien im Kernel-Repo vor und wende ihn nur mit Freigabe an.

## 2. Nano.03: begrenzte Freigabeanfrage (nichts installiert)
Ziel: zwei reproduzierbare Läufe unter cgroup-Limits auf `ubuntu-4gb-nbg1-1` (Python 3.10.12, systemd 249, 9,1 GB frei). Kein globales oder nutzerweites pyarrow.

| Punkt | Inhalt |
|---|---|
| Zielverzeichnisse | `~/unt-nano03-venv` (venv), `~/unt-nano03-data` (Daten), beide Modus 0700, Benutzer `jo` |
| Pakete (nur Wheels, Hashes erzwungen) | `pyarrow==25.0.1` `cp310 manylinux_2_28_x86_64`, 50 066 460 B, sha256 `a4d6d5e9a3d1879a97c08ded0c797579b7965eafd0f0c26c30b45ccc06db939b`; `numpy==2.2.6` `cp310 manylinux2014_x86_64`, 16 801 050 B, sha256 `fc7b73d02efb0e18c000e9ad8b83480dfcd5dfd11065997ed4c6747470ae8915` (numpy 2.2.6 liegt dort schon systemweit; im venv ohne `--system-site-packages` wird es neu installiert). pyarrow 26.0.1 braucht Python ≥3.11 und ist deshalb nicht verwendbar. |
| Installation | `python3 -m venv ~/unt-nano03-venv; ~/unt-nano03-venv/bin/pip install --isolated --require-hashes --only-binary=:all: -r req.txt` (req.txt mit den zwei Hashes, keine Abhängigkeiten außer diesen) |
| Daten | LR-Sum eng (CC BY 4.0, VOA), `https://huggingface.co/datasets/bltlab/lr-sum/resolve/main/eng/{train,validation}-00000-of-00001.parquet`; SHA-256 train `2df16925…47f2` (48 079 283 B), validation `a1952d57…e0e0` (5 988 387 B). **Der Testsplit wird nicht geladen** (verbraucht). Passport: `app-factory/NANO03-CORPUS-PASSPORT-20261211.md`. |
| Netzwerk | pypi.org, files.pythonhosted.org, huggingface.co (alle bereits erreichbar); sonst nichts. |
| Platz | Wheels ≈67 MB, installiert geschätzt ≈200 MB, Daten ≈54 MB; weit unter 9,1 GB. |
| Speicher | Cgroup-Limit wird wie in M1 gemessen (Probe + 256 MiB), max. 900 s, 1 Worker, 1 Thread, kein GPU, keine Kosten. |
| Nachweis | Zwei Läufe, Modell-SHA identisch (run1 == run2 auf demselben Host). Hinweis: das SHA kann vom lokalen Lauf (Python 3.13, numpy 2.5.3, `2edc1c9a…`) abweichen; das ist keine Fehlerquelle, sondern wird im Passport als Umgebungsbindung vermerkt. |
| Rollback | `rm -rf ~/unt-nano03-venv ~/unt-nano03-data`; danach prüfen, dass `pip list --user` und Systempython unverändert sind. Keine anderen Änderungen. |
| Nicht enthalten | keine Systempakete, kein sudo, keine Dienste, kein Testsplit. |

**Wartet auf Johannes' Freigabe.** Vorher nichts installiert.

## 3. Nano.02: begrenzte Iteration und Gate-Set v3 (vorgeschlagen; im Code heißt das Phase-2-Set bereits v2)

### 3.1 Iteration (klein, beschränkt)
Ziel: Abstention, Regelfallback und Kalibrierung, nicht neue Modellfamilien.
1. **Abstention + Regelfallback auf N1**: Das Modell antwortet nur, wenn Konfidenz ≥ τ; sonst antwortet die Regel (N1), bei OOD (F4/F6) enthält es sich oder nutzt N1. Begründung aus der Lückenanalyse: `ood_abstain_rate 0,0`, Genauigkeit auf F4/F6 0,0 gegenüber N1 0,493/0,266.
2. **Temperatur-Kalibrierung** (ein Parameter) auf einem **eigenen Kalibrier-Split**, nicht auf Test. Ausgangsbefund: ECE 0,1834, Brier 0,1964 (trivial 0,1701), LogLoss 0,6863 (≈ ln 2, unterkonfident).
3. τ wird auf dem Kalibrier-Split festgelegt (Selective-Accuracy-Ziel), danach **eingefroren** und auf dem Testsplit genau einmal gemessen.
4. Rahmen: 3 Seeds, ≤1 h CPU gesamt, unter cgroup, Abbruch bei erstem Verstoß der Vorab-Regeln (kein Rückgriff auf Test zur Abstimmung). Passports unter v1 bleiben unverändert gültig.

### 3.2 Unerreichbares Baseline-Gate (separat)
`beats_best_baseline_F3a/b/c_margin0.10` verlangt „Modell ≥ Baseline + 0,10", wo die Baseline bereits 1,0 erreicht („1 ≥ 1 + 0,1"). Das Gate ist **mathematisch unerreichbar**, unabhängig von der Modellqualität. Es ist ein Fehler im Gate-Design, kein Modellversagen. Es wird **nicht** nachträglich umgangen: bestehende Passports bleiben unter Gate-Set v1 NOT_QUALIFIED.

### 3.3 Gate-Set v3 (vorgeschlagen; im Code heißt das Phase-2-Set bereits v2) (Vorab-Spezifikation, zur unabhängigen Prüfung durch Codex **vor** Verwendung)
- `gate_set_version: "nano02-gates-v3-proposed"`, Digest über die kanonische JSON-Fassung, im Passport mitzuführen. v1 bleibt bestehen; ein Lauf ist immer an genau eine Version gebunden.
- Ersatz für Margin-Gate: **Nicht-Unterlegenheit** wenn Baseline ≥ 0,95: untere Wilson-95 %-Schranke des Modells ≥ Baseline − 0,02 (δ vorab festgelegt); sonst Margin-Regel wie v1 (nur wenn erreichbar, d. h. Baseline ≤ 1 − margin, sonst automatisch auf Nicht-Unterlegenheit).
- Zusätzliche Pflichtgates: OOD-Abstention ≥ vorab fixiertem Wert; ECE und Brier nicht schlechter als der triviale Klassifikator; Selective-Accuracy bei Zielabdeckung.
- Vorab veröffentlichte Parameter (δ, τ-Regel, Zielabdeckung) werden **vor** dem Lauf in der Spezifikation eingefroren; sie werden von Codex unabhängig begutachtet. Keine Anpassung nach Sicht der Ergebnisse. Ein Modell darf nicht qualifiziert werden, weil das Gate geändert wurde, nachdem es gescheitert ist.
- Status: **Entwurf, noch nicht freigegeben.** Es ist ein Review-Auftrag an Codex (konsolidierter Snapshot, Abschnitt 5).

## 4. Nano.10–12: Rekonstruktion der ursprünglichen Vorgaben
Quellen: `NANO-SLOTS-INVENTORY.md`, `NANO-SLOT-PROGRAMS-20261211.md` (Z. 17–19, 40, 42), `NANO02-LOCAL-TRAINING-RUN-20261210.md` (Z. 32–33), `nano-slots-registry.json`, `cognition/continuity/README.md`, UNT `ARCHITECTURE.md` (Z. 22, 49), `research/thinking2/THINKING2-STATUS-20261211.md`, `research/memo/reflection_qa.py`, `strategy-evolution/README.md`.

| Slot | Ursprüngliche funktionale Vorgabe | Ursprüngliche Architekturentscheidung | Wer entscheidet / was fehlt |
|---|---|---|---|
| 10 memory-recall | Anfrage → Treffer **mit Herkunft** | governter Abruf über `continuity` (Kandidatenspeicher), **kein Gewicht**, keine Autoritätswirkung, Provenienz 100 % | Kein Modell nötig; Abnahme = Vertragstest „Provenienz 100 %", nicht Training |
| 11 planning | Ziel + Kontext → Plan-Schritte | als „größer als Nano" markiert, „eigener Entscheid"; Inventar nennt Thinking 2.0 / PSL (Strategiebibliothek) als Träger | Quelle Thinking 2.0 (Q4 V3) nicht im Repo; PSL Arme A–F fehlen. **Entscheidung Johannes/Ari offen.** |
| 12 reflection | Verlauf → Bewertung/Korrektur | „größer als Nano", Bewertung nur durch **unabhängigen Evaluator** (kein Selbst-Evaluator); Träger MeMo-Reflexion (`research/memo/reflection_qa.py`, fünf Stufen) und Strategy Evolution | Blocker Modellgröße; **Entscheidung offen.** |

Folgerung ohne Selbst-Neudefinition: Die ursprüngliche Aufgabenbeschreibung der drei Slots ist erhalten; die Architektur-Einstufung („kein Nano-Modell" / „größer als Nano") stammt aus dem Inventar vom 11.12. und ist **nicht** von mir geändert. Der Abnahmesatz „zwölf ausführbare, qualifizierte Modelle" ist damit für 10–12 **nicht ohne Entscheid** erfüllbar. Offene Entscheidung (siehe 6): Zählt Slot 10 als erfüllt durch den governten Abruf mit Vertragstest, und sollen 11/12 als eigene Modellprogramme außerhalb der Nano-Größe geführt werden?

## 5. Konsolidierter Codex-Snapshot (ein Paket)
Inhalt: `a3e996b`, `f39f274`, `abeeab2`, `7300c52` (M1), `76c2084`, `ed94507` und der Commit dieses Dokuments plus folgender Arbeiten. Prüfaufträge in einem Review:
1. M1-Isolation (Klassifikation, Negativtests, OOM-Test jetzt streng).
2. Datenminimierung und Code-Bindung Nano.03.
3. Gate-Set v3 (vorgeschlagen; im Code heißt das Phase-2-Set bereits v2) Nano.02 (Abschnitt 3.3) vor Verwendung.
4. Android-Readiness- und Kotlin-Interpreter-Konzept; Holdout-Spezifikation Nano.05 (Codex versiegelt).
Der Snapshot wird über die vorhandene Admin-Pipeline gebaut. **Passkey-Anfrage erst nach Aris Rückmeldung**; keine Einzelsnapshots.

## 6. Tatsächlich nötige Freigaben und Blocker
| # | Was | Wer |
|---|---|---|
| A | venv + Daten auf `ubuntu-4gb-nbg1-1` (Abschnitt 2) | Johannes |
| B | Adapter als systemd-Unit auf `ubuntu-4gb-nbg1-2` installieren (Abschnitt 1.2) | Johannes |
| C | Schreibzugriff auf `/home/jo/nyxa-android-appfactory-v1` (Interpreter-Patch) und APK-Bau | Johannes (APK-Veröffentlichung nur mit expliziter Freigabe der benannten APK) |
| D | Scope-Entscheid Nano.10 (Vertragstest) und 11/12 | Johannes/Ari |
| E | Gate-Set v3 (vorgeschlagen; im Code heißt das Phase-2-Set bereits v2): Codex-Review vor Verwendung | Ari beauftragt Codex |
| F | Unabhängige Holdouts (Nano.05, Nano.02) | Codex |
| G | Passkey für den konsolidierten Snapshot | nach Aris Rückmeldung |

Blocker: Mailbox (`too_many_open_messages`), bis Ari seine Hinweise selbst quittiert; die Substanz steht in diesem Dokument und in `NANO-STATUS-MATRIX-20261214.md`.
