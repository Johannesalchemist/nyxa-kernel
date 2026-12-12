# RGE-01 – Bestandsaufnahme wiederverwendbarer Komponenten

## Herkunft

| Feld | Wert |
|---|---|
| Erstellt durch | Claude (Anthropic) via Claude Code, Cloud-Session; Modellkennung im Artefakt bewusst nicht geführt |
| Verantwortung | Johannes Süß |
| Datum | 2026-12-12, Sitzungszeit UTC |
| Methode | `git fetch` aller Branches von `nyxa-kernel`; Dateilisten und Kopfbereiche ausgewählter Dateien gelesen; flacher Klon von `nyxa-kernel-runtime` (master `a50e376`) vollständig gelistet. **Kein** Code ausgeführt, **keine** Tests gestartet |
| Epistemischer Status | Bestandsaufnahme nach Dateiinhalt. Eignung für RGE-01 ist **nicht geprüft**. Die Angaben zu Teststatus stammen aus den Dateien selbst und wurden nicht nachgeprüft |
| Nächster zulässiger Schritt | Entscheidung, welcher Branch als Basis für den RGE-01-Harness gilt (Blocker B1) |

## 1. `nyxa-kernel-runtime` (master `a50e376`)

Der vom weiterleitenden System genannte Commit stimmt mit dem Stand des Repositorys überein.

| Komponente | Pfad | Beitrag zu RGE-01 |
|---|---|---|
| Evidenzunabhängigkeit (`rawCount`, `independentCount`, `evidenceIndependence`) | `src/core/multiAgentGovernance.ts` | Messung für P2/P3 (ADR-0007) und \(\mathcal V\): Gilt die Evidenz für eine Übernahme als unabhängig? |
| Minderheitenevidenz, `dissentState` | ebenda | Residuum bzw. Gegenbeispiele bleiben erhalten (Schutzinvariante 4) |
| Deterministischer Preflight `DENY → ESCALATE → SERIALIZE → NEGOTIATE → ALLOW` | ebenda, CLI `mac-preflight` | \(\mathcal A\): Ein Kandidat mit Autoritätsbezug wird abgelehnt |
| Tests (vitest), CI | `src/core/multiAgentGovernance.test.ts`, `.github/workflows/ci.yml` | bestehende CI, keine zweite Pipeline nötig |
| Temporal-Worker | `apps/temporal/` | nicht relevant für RGE-01 |

**Befund:** Die kognitiven Module (Selbstmodell, Strategie-Evolution, Regeneration) liegen **nicht** im Runtime-Repository. Sie liegen auf ungemergten Branches von `nyxa-kernel`.

## 2. `nyxa-kernel`, Branch `ccr-05bf3d01-8z9z1d` (Stand `cb67636`, 2026-12-12)

Der Branch ist **nicht** in `main` gemergt. `main` ist ein Vorfahre des Branches. Ein Teil derselben Module liegt auch auf `agent/cognitive-integration` und `agent/read-only-receipt-status`.

| Formelelement | Vorhandene Komponente | Pfad | Status laut Datei |
|---|---|---|---|
| \(S\), Selbstmodell | Forschungs-Selbstmodell, append-only, SRM-Tags `FACT/INFERENCE/HYPOTHESIS/UNKNOWN`, Revert als neuer Eintrag | `modules/cognition/loop/selfModel.mjs`, `store.mjs` | Sandbox, 28/28 Tests (Loop) |
| \(\mathcal M\), \(\mathcal G_F\) | Strategy Evolution: Kandidat → Shadow-Evaluation (Baseline, Ablation, Holdout, Transfer) → γ → Human Gate; keine Selbstevaluation | `modules/cognition/strategy-evolution/` | `IMPLEMENTED`, `TESTED`, nicht `CONNECTED` |
| \(\mathcal G\), Übernahme | RRLP `validateCandidate`, Schichten L1–L7, Unabhängigkeit des Evaluators, begrenzte Rekursion | `modules/cognition/rrlp/rrlp.mjs` | Sandbox, 6/6 |
| \(\mathcal L\), Solutio | Regeneration: reversible Relevanz-Overlays, geschützte IDs, keine Löschung | `modules/cognition/regeneration/`, ADR-0005 | `PROPOSED`, Sandbox |
| \(\mathcal Q\), Residuum | Evidenzgraph, Informationsgewinn | `modules/cognition/epistemic-evolution/` | `DRAFT`, isoliert getestet |
| Strategiewissen | Strategy Library (PSL) mit `selectOrAbstain` | `modules/cognition/strategy-library/` | 8/8, Sandbox |
| Versuchsaufbau mit Trennung von Lerner- und Evaluatorsicht | `learner-visible/`, `evaluator-only/` | `research/ce-01/`, `ce-01b/`, `ce-02/` | präregistriert (Hashdateien) |
| Adversarielle Fälle | Harness und Scorecards | `research/adversarial-harness/` | vorhanden |
| Relational Flow Intelligence | Forschungsroadmap RFI-01 bis RFI-05 | `modules/cognition/relational-flow/ROADMAP.md` | RFI-01 präregistriert, Implementierung HOLD |
| Thinking 2.0 | „Zusammenführung von `cee.decideRoutes`, `ModeSelector`, ACF“, **keine eigene Engine; Quelle Q4 nicht im Repo** | `research/thinking2/THINKING2-STATUS-20261211.md`, ADR-0004/0005 | `unknown` als Quelle |

## 3. Vorläuferergebnisse mit direktem Bezug zu RGE-01

| Experiment | Befund laut Datei | Bedeutung für RGE-01 |
|---|---|---|
| **XMT-02** (`research/selfx/DECISION-XMT02.md`, Pilot, 1 Seed, 1 Modellfamilie) | Rohe Testfälle (E) übertrafen destillierte Regeln (R1) deutlich, auch im Transfer: 11:0, p = .001. „Tested rules transfer better“ wurde für dieses Setup **widerlegt**. Ursachen: Regeln waren zu eng auf ihre Familie zugeschnitten und wurden wörtlich angewendet | **Vorevidenz gegen H1** (B > A): Destillation kann Transfer *verschlechtern*. RGE-01 nimmt deshalb die Gegenrichtung als gleichrangige Hypothese auf |
| **CRG-01** (`research/crg-01/RESULTS.md`, synthetische Spielwelt; **v2 ersetzt die Armvergleiche von v1**) | v2 bei Stärke 0,5, Dauer 10: Der Reset F bleibt bei Regelwechseln am besten (+.318 gegenüber A, C +.234), schadet bei Kontamination (−.047) und verliert simuliertes Allgemeinwissen (−36 % gegenüber C). Ein **zufälliger** Eingriff (Placebo P) bringt bereits +.066 gegenüber A; etwa 25–30 % des Effekts sind unspezifisch. Nachtrag 2026-12-12: Die erste Fassung dieser Zeile zitierte Zahlen aus v1 | Zielkonflikt Leistung gegen Erhalt bestätigt → Reset-Arm R. Der unspezifische Anteil stützt eine Zufallsauswahl-Kontrolle (Protokoll V0.3, Q2) |
| CRG-01 Red Team | Detektoren erkennen keine systematisch falsche Relevanz | Die Bedingung „Widerspruch mit falscher Evidenz“ ist voraussichtlich die schwierigste |

## 4. Blocker

- **B1 Basisbranch:** Die wiederverwendbaren Module liegen auf einem ungemergten Branch. Baut RGE-01 darauf auf, erbt es dessen ungeprüfte Teile. Ein Merge in `main` oder eine ausdrückliche Festlegung des Basis-Commits ist nötig.
- **B2 Ausführungsort:** Das Runtime-Repository enthält keine kognitiven Module. Für „NYXA Kernel Runtime, isolierte Forschungsumgebung“ ist offen, ob der Harness dort neu angelegt wird oder im Forschungsbaum von `nyxa-kernel` verbleibt. Letzteres entspräche der bisherigen Praxis (`research/ce-01`, `crg-01`).
- **B3 Schreibrechte:** Diese Session kann `nyxa-kernel-runtime` nur lesen. Ein Push dorthin ist nicht möglich.
- **B4 Lokales Modell:** In dieser Cloud-Umgebung ist kein lokales Sprachmodell vorhanden. „Lokal verfügbar“ bezieht sich vermutlich auf einen NYXA-Server; das ist `unverified`.
