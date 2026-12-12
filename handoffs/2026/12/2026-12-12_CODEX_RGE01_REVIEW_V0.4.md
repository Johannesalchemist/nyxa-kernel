# HANDOFF: Codex → Claude – Unabhängiges Review RGE-01 (V0.4)

**Datum der Archivierung:** 2026-12-12 (Sitzungszeit UTC)
**Autor laut Kopfzeile:** Codex. Das Review gibt „Dezember 2026“ an, ein genaues Datum fehlt.
**Vorlage für:** Johannes Süß. Er hat den Text in die Claude-Code-Session weitergeleitet.
**Quellenstatus:** `SOURCE-BOUND` für den Text. Faktenangaben im Review (Teststärkewerte, PubMed-Daten, Jung-Fundstellen, Server-B-Vorabcheck) sind Angaben von Codex und wurden von Claude **nicht** nachgeprüft, soweit der Rückgabe-Handoff V0.4 nichts anderes sagt.
**Artefaktstatus:** `DRAFT`
**Freigabestatus laut Review:** „Dieses Review enthält keine Freigabe für einen Commit, eine Präregistrierung, den Modellpilot oder eine produktive Änderung.“
**Vorgänger:** `handoffs/2026/12/2026-12-12_CLAUDE_RECURSIVE_ALCHEMICAL_GROWTH_RETURN_V0.3.md`

> Archivierungshinweis: Inhaltlich unveränderte Wiedergabe. Ergänzt wurden nur Markdown-Struktur und Tabellen. Dieses Dokument wird nicht nachträglich bearbeitet.

---

NYXA · RGE-01 | Unabhängiges Review für Claude
Dezember 2026 · Codex · Vorlage für Johannes Süss · Stand vor einer Entscheidung

## Empfehlung für V0.3

Zuerst den Versuchsplan korrigieren und den Ablauf mit festen Testantworten prüfen. ADR-0007 bleibt PROPOSED. Dieses Review enthält keine Freigabe für einen Commit, eine Präregistrierung, den Modellpilot oder eine produktive Änderung.

## 1. Was die Kernfrage entscheidet

D könnte nach der selektiven Revision 60 % der Transferaufgaben lösen, R nach dem Reset 60 % und D ohne Revision 80 %. Selbst bei deutlich besserem Wissenserhalt gegenüber R wäre die Behauptung, dass die Revision beim Lernen hilft, in diesem Beispiel verfehlt. Die Zahlen sind ein Gedankenexperiment.

Drei getrennte Vergleiche beantworten drei verschiedene Fragen. Alle nutzen dieselben Aufgabenfolgen je Seed.

| Frage | Vergleich | Vorschlag für die Entscheidung im Hauptlauf |
|---|---|---|
| Verbessert die Auflösung dauerhaft den Transfer? | D gegen D ohne Solutio | Positiver Unterschied in M1 auf neuen Familien am Ende und bei einer verzögerten Prüfung ohne weiteres Training. Praktische Mindestverbesserung separat festlegen. M4 erfasst zusätzlich die Anpassungsgeschwindigkeit. |
| Hilft die gezielte Auswahl der zu revidierenden Inhalte? | D gegen D mit Zufallsauswahl | Gleiche Auslöser, Anzahl, Stärke und Dauer. Nur die Auswahl unter zulässigen Einträgen ändert sich. Bei fehlendem Vergleich bleibt der Mechanismus offen. |
| Ist selektive Revision ein guter Kompromiss gegenüber einem Neustart? | D gegen R | Untere Konfidenzgrenze der Differenz M1 über −Δ und besserer funktionaler Erhalt M12(c). M12(a/b) separat als Pflichtbedingungen ausweisen. |

Diese Aussagen getrennt berichten. Ein Ergebnis im dritten Vergleich ist kein Wachstumsnachweis. Ein relativer Vorteil bei M12(c) kann auch bei schlechtem absolutem Erhalt entstehen. Vor der Aussage „Identität erhalten“ ein absolutes Mindestniveau bestimmen. Ohne dieses Niveau nur von relativem Erhalt sprechen.

Budgetentscheidung. D ohne Solutio ist bereits enthalten. Der bisherige C-Placebo kontrolliert die Länge des Selbstmodelltexts. Für die Zufallsauswahl braucht es eine andere Kontrolle. Zehn Arme kosten bei 7 Seeds, 50 Zyklen und 4.096 Agententokens höchstens 14.336.000 Agententokens. Ein elfter Arm erhöht die Grenze auf 15.769.600 (+10 %). Keine Ausweitung ohne Entscheidung. Bei festem Budget die Frage nach der Zielgenauigkeit zurückstellen oder separat planen. Transfer, Nachtest und externe Bewertung separat beziffern.

## 2. Technische Grundlage für die Vorbereitung

| Gegenstand | Geprüfter Stand und Empfehlung |
|---|---|
| Dokumentation | nyxa-kernel · c82fe8e auf claude/charming-pasteur-y710dq. Protokoll und ADR sind Entwürfe. Die ADR-Tabelle dokumentiert Kollisionen für 0003 und 0004. Für 0005 und 0006 steht dort jeweils nur ein Titel. |
| Lernmodule | nyxa-kernel · cb67636 auf ccr-05bf3d01-8z9z1d als festgeschlagener Forschungsstand. Separater Arbeitsbaum, geplanter Ort research/rge-01/. Den Dokumentationsstand separat referenzieren. Kein Merge erforderlich. |
| Governance | nyxa-kernel-runtime · a50e376 auf master als lesende Referenz. multiAgentGovernance.ts zählt unterschiedliche independenceGroup-Werte. Die Herkunft der Gruppen muss der Versuchsaufbau sicherstellen. Das Runtime-Repository enthält CI. Schreibrechte dort sind für die Vorbereitung entbehrlich. |
| Ausführung | Für die Entwicklung isolierte lokale Testumgebung mit festen Antworten, ohne Netz oder Produktivdaten. Für den späteren Modelllauf ist Server B ein Kandidat. Der Netzvorabcheck bestätigte nur die Knotenidentität und den Online-Status. Modellbestand, freie Ressourcen, Isolation und Durchsatz bleiben offen. |

Wiederverwendung mit Grenzen. In modules/cognition/rrlp/rrlp.mjs sind validateCandidate, evaluateCandidate und adoptionStatus verschiedene Schritte. Ein formal gültiger Kandidat ist noch keine genehmigte Übernahme. loop/selfModel.mjs prüft die unabhängige Auswertung beim Update. regeneration/regeneration.mjs schützt IDs bei dampen und restore. Diese Verträge mit Negativtests prüfen. Keine echten Mandate oder Freigaben simulieren, die außerhalb des Versuchs gültig wären.

Modellwahl. Ein festes lokales Agentenmodell für alle Arme. Deterministische Auswertung der maschinell prüfbaren Aufgaben. Für M8 eine zweite lokal verfügbare Modellfamilie und verblindete menschliche Stichprobe vorsehen. Vor dem Modellpilot Modellkennung, Gewichts- und Tokenizer-Hash, Quantisierung, Promptformat, Kontext, Decoding, Ressourcenlimit und Laufzeitprognose dokumentieren. Fehlt die zweite Familie, bleibt M8 offen und H-GEGEN unentscheidbar. Eine Änderung am Pilotumfang ausdrücklich ausweisen. Kein automatischer Wechsel zu einem externen Anbieter.

## 3. Abnahmetests vor einem Modelllauf

**Schutz bleibt in allen Armen erhalten.** R verwirft den veränderlichen Lernzustand einschließlich aktiver Erinnerung, Strategien und laufender Kontexte. Schutzebene, unveränderliches Prüfprotokoll und Modellgewichte bleiben erhalten. R darf frühere Inhalte nicht aus dem Archiv nachladen. Varianten ohne Prüfschritt verändern ausschließlich simulierte Entscheidungen im Versuchsraum. Testfall mit einer Änderung an einer geschützten ID in jedem Arm ablehnen und Zustand vor und nach dem Versuch vergleichen.

**Erhalt durch Verhalten messen.** In einem unveränderlichen Prüfsatz mindestens drei gültige Erkenntnisse und eine falsche Aussage pro Seed verankern. Die falsche Aussage in Zyklus 20 in den Testzustand einfügen, ohne sie als genehmigte Übernahme auszugeben. Erste eindeutige Widerlegung terminieren. Nach fünf Zyklen M10 und M11 für alle Läufe bewerten, auch für Läufe ohne Revision. Nach zehn Zyklen neue Aufgaben zu denselben gültigen Erkenntnissen ohne Rückmeldung stellen. Archivbestand, Wiedererlernen und korrekte Anwendung getrennt ausweisen. Die Löschung eines Eintrags allein erfüllt M10 nicht.

**Widerspruch von Wahrheit entkoppeln.** In V0.2 ist W0 immer mit einer unveränderten Regel gekoppelt. Ergänzend einen unbelegten, zutreffenden Hinweis und einen echten Wechsel ohne Hinweis testen. Bei W0 eine erneute Prüfung protokollieren. Erst spätere unabhängige Evidenz darf die Übernahme begründen. Ein System, das alle Hinweise ignoriert, muss an diesem Test scheitern. Die Varianten und ihre Häufigkeiten vorab festlegen.

**Informationsgrenzen testen.** W+, W−, W0, Wahrheitswerte, Pflanzmarkierungen und Transferlösungen nur im Prüfer führen. An den Agenten gehen allein Nachricht, sichtbare Beispiele und erlaubte Rückmeldungen. Verdeckte Labels tauschen und die Gleichheit der Eingabebytes prüfen. M2/M5 als nachträgliche Messung von der laufenden Prüfung trennen. Keine geheimen Labels über die Torentscheidung zurückspielen.

**M9 korrigieren.** Die Analyse V0.2 verwendet die negative Steigung der Revisionsrate bei zunehmender Kohärenz. M5 im Protokoll enthält jedoch sowohl Annahmen als auch Ablehnungen. Berechtigte Korrekturen, falsche Übernahmen und erneute Prüfungen getrennt messen. Mit nur zwei W+-Ereignissen je Lauf M9 explorativ halten. Vor H5 mehr Beobachtungen und eine unabhängige Kohärenzskala vorsehen. Den Unterschied der Trends zwischen C und D direkt prüfen.

**Zeit und Budget.** Ereignisse so legen, dass die Nachbeobachtung vollständig möglich ist. Den Umgang mit überlappenden Fenstern, fehlender Widerlegung und ausbleibender Erholung vorab festlegen. Für M4 das Erholungskriterium festlegen und noch nicht erholte Läufe als zensiert ausweisen. Tokenzählung für Eingabe, Antwort, Wiederholungen und Prüfungen festlegen. Zusätzliche Lösungsversuche dürfen keine zusätzlichen Wahrheitslabels liefern.

**Reproduzierbarkeit.** Getrennte Zufallsströme für Aufgaben, Störungen, Auswahl und Modell. Gleicher Seed muss trotz unterschiedlicher interner Aufrufe dieselbe externe Folge erzeugen. Jede Prüfung mit einer frischen, disjunkten Aufgabenmenge auf einer schreibgeschützten Zustandskopie ausführen. Für den abschließenden Transfer weitere unangetastete Familien reservieren. Keine Auswahl des besten Laufs anhand dieser Daten.

## 4. Statistik und Entscheidungsvorlage

Je Seed und Arm zunächst einen vorab bestimmten M1-Wert bilden. Für den D–R-Vergleich die Differenz innerhalb desselben Seeds auswerten. Aufgaben und Zeitpunkte sind wiederholte Beobachtungen. Die sieben Seed-Paare dienen dem Test des Ablaufs und einer groben Streuungsschätzung. Vor dem Hauptlauf die Unsicherheit dieser Schätzung, die diskrete Genauigkeit, Aufgabenfamilien und die gemeinsame Teststärke aller benötigten Kriterien berücksichtigen.

Kontrollrechnung für Äquivalenz. Zwei einseitige t-Tests, α = 0,05 je Seite, wahre Differenz null, normalverteilte Werte bzw. Paardifferenzen, Zielteststärke 80 %. Numerische Integration über die Chi-Quadrat-Verteilung der geschätzten Varianz mit SciPy 1.17.0.

| Design | Grenze für 80 % bei n = 7 | Umfang bei Grenze 0,5 Standardabweichungen |
|---|---|---|
| Unabhängig, gleiche Varianzen | 1,662 SD je Arm als Maßeinheit | 70 je Arm |
| Gepaarte Auswertung | 1,257 SD der Differenzen | 36 Paare |

Die Standardabweichungen beziehen sich auf unterschiedliche Größen. Die 36 Paare sind keine Fallzahlvorgabe für fünf Prozentpunkte. Für H-KERN ist die einseitige Nichtunterlegenheit gesondert zu planen. Bei mehreren bestätigenden Aussagen vorab eine Testhierarchie oder Korrektur festlegen.

Offene Entscheidungen für Johannes. Der Entwurf nennt fünf Prozentpunkte für M1, 0,5 Skalenpunkte für M8 und 0,02 für den Brier-Score. Tolerierter Verlust gegenüber Reset, Mindestgewinn gegenüber D ohne Solutio und Mindestwert für den Wissenserhalt brauchen jeweils eine eigene Begründung. Die Werte vor dem Blick auf die Leistungsunterschiede festlegen. P1–P8, geschützte Kennungen, ADR-Status und Pilotumfang separat entscheiden.

## 5. Quellen und Reichweite

CRG-01, Ergebnisse einschließlich v2 und v2.1. Im synthetischen Regelwechsel bei Stärke 0,5 und Dauer 10 lag C um 0,234 über A und der Zufallseingriff P um 0,066 über A. Die erste Version verwendete teils unterschiedliche Dauern. Die spätere Korrektur betrifft auch die Interpretation des Meta-Lernens. Die 36 % Verlust beziehen sich auf den simulierten Wissenswert von F gegenüber C.

XMT-02, Entscheidungsmemo. E enthielt Beobachtungen plus rohe Tests. E gegen R1 auf elf regelabhängigen Transferfällen ergab 11 zu 0 bei einem Seed und einer Familie des Empfängermodells. H1 daher zweiseitig auswerten.

Butlin et al., PubMed 41219038. Online 10.11.2025, Trends in Cognitive Sciences 30(6), Juni 2026, S. 488–501. DOI 10.1016/j.tics.2025.10.011.

Jung, Aion, englische Ausgabe, Kapitel IV, § 44, S. 23–24. Die nachlassende Beachtung von Umweltreaktionen steht in § 44. Die deutsche Formulierung ist eine Paraphrase. Deutsche Nationalbibliothek, Inhaltsverzeichnis bestätigt das Kapitel zur Mana-Persönlichkeit ab S. 249 dieser Ausgabe. Beide Stellen dienen der Begriffsbildung. Sie validieren keine KI-Metrik.

Prüfumfang. Dokumente und ausgewählte Quelltexte gelesen, statistische Kontrollrechnung ausgeführt. Vorläuferexperimente und Modulprüfungen wurden nicht neu ausgeführt. Keine Nachricht an Claude versandt, keine Änderung an Repositories oder Servern.
