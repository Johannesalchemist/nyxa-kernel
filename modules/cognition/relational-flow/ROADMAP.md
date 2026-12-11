# Forschungsroadmap Relational Flow (RFI)

Stand 2026-12-11. Alle Einträge ab RFI-02 sind **Vorschläge**, keine Aufträge. RFI-01 (`rfi01/PREREG-RFI01.md`) bleibt unverändert.

| ID | Gegenstand | Status |
|---|---|---|
| RFI-01 | Relational Synergy, Supervised Relational Learning, drei SPA-Modelle | Prä-Registrierung final bis auf Codex-Designprüfung; Implementierung HOLD; Hauptlauf HOLD; Produktion NO-GO |
| RFI-02 | Spezialisierte Modelle, komplementäre Information (inkl. Nano.02 mit härterem Benchmark) | Vorschlag |
| RFI-03 | Relationales Lernen aus Erfahrung (Experiential Relational Learning) | Vorschlag |
| RFI-04 | Governte Evolution der Beziehungstopologie | Vorschlag |
| RFI-05 | Beziehungsgedächtnis als eigenständiges Wissensobjekt | **Architekturhypothese**, GO nur für die Aufnahme in die Roadmap (Johannes, 2026-12-11) |

## RFI-05 — Beziehungsgedächtnis (Architekturhypothese)

**Status:** Hypothese. Keine nachgewiesene Eigenschaft, keine beschlossene Implementierung, kein Hauptlauf, keine Produktivintegration. Keine neue Präregistrierungsrunde ohne konkreten methodischen Befund.

**Kernidee:** Die Beziehung selbst (entsteht, verändert sich, löst sich auf) ist zu trennen vom Wissen über die Beziehung (bleibt über den einzelnen Denkprozess hinaus erhalten).

### Vier logische Gedächtnisebenen (unabhängig vom physischen Speicherort)
| Ebene | Frage |
|---|---|
| Modellgedächtnis | Was kann ich? |
| Beziehungszustand | Wie interagieren wir gerade? |
| Relationales Gedächtnis | Was haben wir durch unsere Zusammenarbeit gelernt? |
| Supra-Meta-Gedächtnis | Welche Beziehungen sind unter welchen Bedingungen sinnvoll? |

### Beziehung als Wissensobjekt (eigene Identität, nicht in Modell A oder B gespeichert)
Beteiligte Modelle und Versionen · Kontext der Zusammenarbeit · Art und Richtung · gemeinsam entstandene Fähigkeiten · positive und negative Erfahrungen · Evidenz für Wirksamkeit · Übertragbarkeit auf andere Modelle. Übertragbarkeit nach Modellaustausch ist **nie vorausgesetzt**, sondern jedes Mal neu zu prüfen.

### Drei zu untersuchende Fragen (Vorgabe Johannes)
1. **Persistenz:** Überlebt das Wissen über eine Beziehung die Auflösung des aktiven Modellverbunds?
2. **Transfer:** Bleibt dieses Wissen beim Austausch eines beteiligten Modells nutzbar?
3. **Eigenständigkeit:** Hat das relationale Gedächtnis nachweisbaren Mehrwert gegenüber (a) Modellgedächtnis und (b) gewöhnlichem episodischem Gedächtnis?

### Beziehung zu RFI-01
RFI-01 sieht bewusst **keinen** Zustand über Episoden hinaus vor (kein Cross-Episode-State) und bleibt der kontrollierte Ausgangspunkt. Arm G (gemeinsamer episodischer Speicher) in RFI-01 ist die nächste Vorstufe zu Frage 3b. Ein späterer RFI-05-Versuch mit persistentem relationalem Gedächtnis würde gegen diese Basis gestellt, nicht anstelle von ihr.

### Methodische Vorbehalte (vor jeder Präregistrierung zu klären)
- Frage 3 braucht eine Kontrolle gegen bloßes Wiedererkennen von Episoden (sonst wird Gedächtnis statt Beziehung gemessen); gewöhnliches episodisches Gedächtnis ist Pflichtkontrolle.
- Frage 2 braucht Modellaustausch mit unabhängig trainiertem Ersatzmodell und eine Kontrolle „Beziehungswissen entfernt".
- Frage 1 braucht eine Auflösung des Verbunds mit Wiederaufbau, getrennt von Zufallsleistung.
- Ergebnisse in der synthetischen SPA-Welt gelten nicht für die zwölf Nano-Modelle.

### Wiederverwendung statt neuer Speicher (Bestandsaufnahme, noch nicht auf Eignung geprüft)
| Vorhandene Komponente | Pfad | Möglicher Beitrag |
|---|---|---|
| Relationales Gedächtnis: 12 typisierte Kanten, append-only | `decisions/ADR-0004_RELATIONAL_ARCHITECTURE_CONSOLIDATION.md`, `modules/cognition/loop/store.mjs` | Träger für das Wissensobjekt „Beziehung" |
| Governter Kandidatenspeicher (`memory:/candidate`), Continuity-Adapter | `modules/cognition/continuity/README.md` | Persistenz mit Provenienz und Promotion-Governance |
| RRLP (Kandidaten, Evaluator-Unabhängigkeit) | `modules/cognition/rrlp/` | Promotion von Beziehungserfahrung |
| Regeneration/Relevanz-Overlays | `modules/cognition/regeneration/`, ADR-0005 | Abschwächen und Wiederherstellen von Beziehungswissen |
| Strategy Library (PSL) | `modules/cognition/strategy-library/` | Muster „welche Beziehung wann" (Supra-Meta-Ebene) |
| Selbstmodell | `modules/cognition/loop/selfModel.mjs` | Modellgedächtnis-Ebene |
| LightNet (Supra-Meta-Ebene) | nicht im Repo geprüft | Lernen von Beziehungsmustern, Eignung offen |

Ein neuer Speicher wird erst vorgeschlagen, wenn gezeigt ist, dass keine dieser Komponenten die Anforderungen erfüllt.

### Freigabestatus
RFI-05 Aufnahme in die Roadmap GO · Präregistrierung nicht beauftragt · Implementierung HOLD · Hauptlauf HOLD · Produktivintegration NO-GO.
