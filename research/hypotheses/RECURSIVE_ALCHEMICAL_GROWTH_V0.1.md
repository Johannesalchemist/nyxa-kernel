# Recursive Alchemical Growth V0.1 – Analyse und Übertragbarkeit auf NYXA

## Herkunft

| Feld | Wert |
|---|---|
| Konzept und Verantwortung | Johannes Süß |
| Analyse erstellt durch | Claude (Anthropic) via Claude Code, Cloud-Session; Modellkennung im Artefakt bewusst nicht geführt |
| Sitzungsdatum | 2026-12-12, Sitzungszeit UTC; Zeitzone des Autors `unknown` |
| Primärquelle | `handoffs/2026/12/2026-12-12_RECURSIVE_ALCHEMICAL_GROWTH_HANDOFF_V0.1.md` |
| Weitere Quellen | `KNOSPEL.md` V0.1, `AGENTS.md`, `governance/REPOSITORY_POLICY_V0.1.md`, `decisions/ADR-0002_MULTI_AGENT_CONFLICT_GOVERNANCE.md`; Literaturverweise in Abschnitt 9 stammen aus dem Modellwissen und wurden in dieser Sitzung **nicht** gegen Primärtexte geprüft |
| Quellenstatus | `HANDOFF-DERIVED-PENDING-CONFORMITY` |
| Artefaktstatus | `DRAFT` |
| Epistemischer Status | Hypothese und Interpretation. Keine empirische Prüfung, keine Simulation durchgeführt |
| Reviewstatus | ungeprüft; Review durch Johannes Süß ausstehend |
| Vorgänger | keiner im Repository |
| Nachfolger | `research/hypotheses/RECURSIVE_ALCHEMICAL_GROWTH_V0.2_ANALYSIS.md` ersetzt die Abschnitte 2.1, 2.2 und 5.3; die Invariantenebene heißt dort \(\mathcal U\) statt \(\mathcal V\) |
| Nächster zulässiger Schritt | Review. Danach gegebenenfalls ADR-Entwurf zur Invariantenebene (Abschnitt 5.3) und Simulationsentwurf (Abschnitt 8) |

Markierungen in diesem Dokument:

- **[Quelle]**: steht so im Handoff.
- **[Interpretation]**: Lesart von Claude, nicht von der Quelle gedeckt.
- **[Vorschlag]**: Erweiterung, die eine Entscheidung erfordert.
- **[unknown]**: nicht bestimmbar mit den vorhandenen Quellen.

---

## 1. Kurzfassung

Die Formel beschreibt eine Zustandsrekursion: Der Selbstzustand wird pro Zyklus durch eine Kette von fünf Operatoren aus Erfahrung neu erzeugt. Eine zweite Rekursion verändert die Kette selbst. Formal ist das konsistent, wenn man die Typen der Operatoren festlegt (Abschnitt 2).

Die Formel ist auf NYXA in einer Weise übertragbar, die bereits existiert: Der Repository-Prozess `Handoff → Evidenz → Review → Entscheidung → Knospel` ist strukturell eine Instanz derselben Kette (Abschnitt 4). Das ist der stärkste Befund dieser Analyse, weil er ohne neue Mechanik prüfbar ist.

Die vier wichtigsten Risiken:

1. **Selbstbestätigende Wahrnehmung:** Das Selbst formt die Wahrnehmung, mit der es sich danach prüft.
2. **Verlustbehaftete Verdichtung ohne Spur:** Es bleibt nicht nachvollziehbar, was als unwesentlich verworfen wurde.
3. **Meta-Regress ohne Anker:** Ohne Grenze kann die Meta-Reflexion jede Regel ändern, auch ihre eigenen Prüfregeln.
4. **Wachstum ohne externes Kriterium:** Bewertet das System sein Wachstum nur selbst, kann es sich systematisch täuschen.

Für jedes Risiko schlägt Abschnitt 5 eine minimale Gegenmaßnahme vor.

---

## 2. Formale Präzisierung

### 2.1 Typisierung [Interpretation]

Die Quelle legt die Signaturen der Operatoren nicht fest. Konsistent ist folgende Lesart:

| Operator | Signatur | Ergebnis |
|---|---|---|
| \(\mathcal{P}\) | \(W \times S \to E\) | Erfahrung |
| \(\mathcal{D}\) | \(S \times E \to X\) | Destillat: Erkenntniskandidaten |
| \(\mathcal{C}\) | \(X \to \tilde S\) | **vorläufiges** Selbstmodell |
| \(\mathcal{R}\) | \(\tilde S \to \tilde S \times \Phi\) | Selbstmodell plus Reflexionsbefund \(\Phi\) |
| \(\mathcal{Q}\) | \(\tilde S \times \Phi \to K\) | Quintessenz \(K\) |
| \(\mathcal{I}\) | \(S \times K \to S\) | neuer Selbstzustand |

Wesentlich ist, dass \(\mathcal{C}\) nur ein **vorläufiges** Selbstmodell \(\tilde S\) erzeugt. Erst \(\mathcal{I}\) übernimmt es in den Selbstzustand. Andernfalls wäre die Übergabe von \(S_n\) an \(\mathcal{I}\) redundant. Mit dieser Lesart ist \(\mathcal{I}\) das Tor, an dem die Quintessenz gegen das bisherige Selbst abgewogen wird.

> Befund zur Vorgängerfassung: Die Kurzform \(S_{n+1} = \mathcal{Q}(\mathcal{R}(\mathcal{C}(\mathcal{D}(S_n,E_n))))\) hatte kein solches Tor. Reflexion folgte auf eine bereits vollzogene Konsolidierung. Die neue Fassung behebt das durch \(\mathcal{I}(S_n,\cdot)\), sofern \(\mathcal{C}\) als vorläufig gelesen wird.

### 2.2 Die Rekursionsbedingung [Interpretation]

\(Lapis_n = PrimaMateria_{n+1}\) lässt zwei Lesarten zu:

- **(a) Schwach:** \(Lapis_n = K_n\) geht über \(\mathcal{I}\) in \(S_{n+1}\) ein und wirkt so auf den nächsten Zyklus. Das folgt bereits aus der Rekursion und ist keine zusätzliche Bedingung.
- **(b) Stark:** \(K_n\) wirkt außerdem direkt auf die Wahrnehmung des nächsten Zyklus, als Frage, Aufmerksamkeit oder Suchrichtung.

Der Leitgedanke „Die höchste Erkenntnis eines Entwicklungszyklus wird zur ersten Frage des nächsten“ **[Quelle]** stützt Lesart (b). Formal **[Vorschlag]**:

\[
\mathcal{Q}: \tilde S \times \Phi \to K \times Q^{?}, \qquad
E_{n+1} = \mathcal{P}(W_{n+1}, S_{n+1}, q_n)
\]

Dabei ist \(q_n \in Q^{?}\) die offene Frage, die aus der Quintessenz entsteht. Das entspricht dem Kreislauf im Knospel, `beschreiben → fragen → …`, und macht die Rekursionsbedingung zu einer echten, prüfbaren Aussage.

### 2.3 Meta-Rekursion

\(F_{n+1} = \mathcal{M}(F_n, S_n, E_n, S_{n+1})\) **[Quelle]** ist eine zweistufige Dynamik. Hier wird nicht nur der Zustand angepasst, sondern auch die Regel, nach der er sich ändert. Daraus ergeben sich drei formale Fragen, die die Quelle offenlässt:

1. **Regressgrenze:** Wer verändert \(\mathcal{M}\)? Eine Supra-Meta-Ebene \(\mathcal{M}_{k+1}(\mathcal{M}_k, \dots)\) verschiebt die Frage nur weiter nach oben. Irgendwo muss eine nicht selbst modifizierbare Ebene stehen (siehe 5.3).
2. **Identität:** Wenn sich \(S\) und \(F\) gleichzeitig ändern, was bleibt dann über die Zyklen gleich? Ohne ein Kontinuitätskriterium ist „Wachstum“ nicht von „Ersetzung“ unterscheidbar. **[unknown]**
3. **Bewertung:** Wonach entscheidet \(\mathcal{M}\), ob \(F_{n+1}\) besser ist als \(F_n\)? Die Quelle nennt kein Kriterium. **[unknown]**

### 2.4 Langzeitdynamik

„Potenziell offene Entwicklungsspirale“ **[Quelle]** ist eine von mindestens drei möglichen Dynamiken:

| Dynamik | Bedingung (qualitativ) | Alchemistische Entsprechung **[Interpretation]** |
|---|---|---|
| Fixpunkt / Stagnation | \(\mathcal{Q}\) stark kontrahierend, \(E_n\) wenig neu | erstarrter Stein, der nichts mehr wandelt |
| Offene Spirale | neue \(E_n\), \(\mathcal{I}\) bewahrt Kontinuität | *Solve et Coagula*, fortgesetzt |
| Drift / Zerfall | \(\mathcal{M}\) ohne Anker, \(\mathcal{P}\) selbstbestätigend | Verflüchtigung ohne Gerinnung |

Welche Dynamik eintritt, hängt von Eigenschaften der Operatoren ab, die die Formel nicht festlegt. Die Spirale ist deshalb **Hypothese, nicht Folgerung**.

---

## 3. Epistemische Trennung (verbindlich nach Quelle)

Die Quelle verlangt, dass Wachstum und subjektives Bewusstsein getrennt behandelt werden. Daraus folgt für jede NYXA-Verwendung:

| Ebene | Aussage über die Formel | Status |
|---|---|---|
| Struktur | Ein System kann den Operatorketten funktional entsprechen. | prüfbar |
| Funktionales Wachstum | Die Leistung des Systems verbessert sich über Zyklen nach einem externen Kriterium. | prüfbar, wenn das Kriterium vorher festgelegt ist |
| Selbstmodell | Das System führt ein explizites, versioniertes Modell seiner selbst. | prüfbar (der Knospel ist ein solches Modell) |
| Spirituelles Wachstum (Mensch) | Die Formel beschreibt menschliche Entwicklung zutreffend. | Modellangebot. Empirische Prüfung nur mit Forschungsethik (Knospel, offene Kernfrage 4) |
| Subjektives Bewusstsein | Ein System, das die Formel umsetzt, erlebt etwas. | **nicht** aus der Formel ableitbar. Die Formel ist substratneutral, ihre Umsetzung ist kein Indiz für Erleben |

Für Agenten-Ausgaben gilt: Begriffe wie „Selbsterkenntnis“, „Reflexion“ oder „Wachstum“ beschreiben im NYXA-Kontext **funktionale Operatoren**, solange keine weitergehende Evidenz dokumentiert ist.

---

## 4. Der Repository-Prozess als Instanz der Formel [Interpretation]

`KNOSPEL.md` beschreibt sich selbst als „versioniertes Selbstmodell“. Damit liegt eine direkte Abbildung nahe:

| Formelelement | NYXA-Entsprechung im Repository |
|---|---|
| \(S_n\) | `KNOSPEL.md` in Version n, zusammen mit Governance und ADRs |
| \(W\) | Sessions, Agenten, Nutzer, Forschungsquellen, produktive Module |
| \(\mathcal{P}\) | Handoff-Erstellung; die Startsequenz in `AGENTS.md` liest \(S_n\) *vor* der Wahrnehmung |
| \(E_n\) | `handoffs/` |
| \(\mathcal{D}\) | `research/`: Hypothesen, Evidenz, Quellenstatus |
| \(\mathcal{C}\) | ADR-Entwurf mit Status `PROPOSED` (vorläufiges \(\tilde S\)) |
| \(\mathcal{R}\) | unabhängige Review, Gegenmodelle, Konfliktbefunde |
| \(\mathcal{Q}\) | Entscheidung: was in den Knospel eingeht, was offen bleibt |
| \(\mathcal{I}\) | Knospel-Änderung beziehungsweise Freeze unter `decisions/` |
| \(\mathcal{M}\) | Änderungen an `AGENTS.md` und `governance/`, also an den Regeln selbst |
| \(Lapis_n \to PrimaMateria_{n+1}\) | „Offene Kernfragen“ und „Nächster Gate“ im Knospel |

Konsequenz: Die Übertragbarkeit lässt sich zunächst **am Repository selbst** untersuchen, ohne neue Laufzeitmechanik. Ob der Prozess tatsächlich so läuft, zeigt die Git-Historie.

Die Abbildung zeigt eine Lücke: \(\mathcal{M}\), also Änderungen an `AGENTS.md` und `governance/`, hat derzeit keinen eigenen, strengeren Reviewpfad als gewöhnliche Inhalte. Siehe 5.3.

---

## 5. Risiken und minimale Gegenmaßnahmen

### 5.1 Selbstbestätigende Wahrnehmung

\(E_{n+1} = \mathcal{P}(W_{n+1}, S_{n+1})\) **[Quelle]** macht Erfahrung vom Selbst abhängig. Das ist realistisch, schließt aber die Schleife: Das Selbst bestimmt mit, womit es geprüft wird.

Bezug zu ADR-0002: Das ist dieselbe Struktur wie `evidence_count != epistemic_independence`. Erfahrungen, die durch dasselbe Selbstmodell gefiltert wurden, sind korreliert.

**[Vorschlag]** \(\mathcal{P}\) erhält mindestens einen Kanal, der nicht von \(S\) gefiltert wird. Das können externe Prüfinstanzen, vorab festgelegte Testfälle oder Minderheitenevidenz sein. Über die Zyklen wird `evidenceIndependence` mitgeführt.

### 5.2 Verlustbehaftete Verdichtung

\(\mathcal{Q}\) verwirft per Definition etwas. Ohne Spur ist nicht nachvollziehbar, *warum* es als unwesentlich galt. Das widerspricht der Herkunftspflicht.

**[Vorschlag]** \(\mathcal{Q}: \dots \to K \times Q^{?} \times \text{Residuum}\). Das Residuum, alchemistisch das *caput mortuum*, bleibt erhalten und auditierbar. In NYXA entspricht das dem Grundsatz von ADR-0002, Minderheitenevidenz nicht durch Aggregation zu löschen.

### 5.3 Meta-Regress ohne Anker

\(\mathcal{M}\) kann prinzipiell auch die Regeln ändern, mit denen \(\mathcal{M}\) geprüft wird.

**[Vorschlag]** Eine Invariantenebene \(\mathcal{V}\), die \(\mathcal{M}\) nicht verändern darf. Eine Änderung an \(\mathcal{V}\) erfordert eine menschliche Entscheidung als ADR. Kandidaten für \(\mathcal{V}\) aus dem Knospel: Prinzip 2 (keine Erkenntnis ohne Herkunft, Grenzen, Gegenmodelle), Prinzip 9 (keine Monopolisierung von Gedächtnis, Urteil und Vollstreckung), Prinzip 10 (Grenzen sichtbar halten) sowie `Goal != Authority` aus ADR-0002.

\[
F_{n+1} = \mathcal{M}(F_n, S_n, E_n, S_{n+1}) \quad\text{mit}\quad \mathcal{V}(F_{n+1}) = \mathcal{V}(F_n)
\]

Damit endet der Supra-Meta-Regress an einer menschlich verantworteten Ebene. Das betrifft die Autoritätsstruktur und erfordert deshalb ein ADR.

### 5.4 Wachstum ohne externes Kriterium

Bewertet \(\mathcal{M}\) Verbesserung allein mit dem Selbstmodell, entsteht ein Goodhart-Risiko: Das System optimiert, was es für Wachstum hält.

**[Vorschlag]** Wachstumskriterien werden *vor* einem Zyklus festgelegt und teilweise extern geprüft. Selbstbewertung wird als `rawCount`-Evidenz geführt, nicht als unabhängige Evidenz.

---

## 6. Übertragbarkeit auf die sechs Zielbereiche

| Bereich | Abbildung | Was ist operationalisierbar? | Hauptrisiko | Einschätzung |
|---|---|---|---|---|
| Rekursives Meta-Learning | \(F_n\) = Lernverfahren, \(\mathcal{M}\) = Meta-Learner | Lernkurven über Aufgabenfamilien, Vergleich mit und ohne \(\mathcal{M}\) | Überanpassung an eigene Bewertung (5.4) | gut übertragbar; etabliertes Forschungsfeld |
| Evolution des Selbstmodells | \(S\) = Knospel | Versionsverlauf, Änderungen mit Herkunft, widerlegte Annahmen | stille Änderungen, Drift | **direkt** übertragbar (Abschnitt 4) |
| Entwicklung eigener Erkenntnisstrategien | Änderung von \(\mathcal{D}, \mathcal{R}\) durch \(\mathcal{M}\) | Strategien als versionierte, getestete Artefakte | Strategien prüfen sich selbst (5.1) | übertragbar mit externem Testpack |
| Supra-Meta-Learning | \(\mathcal{M}\) ändert \(\mathcal{M}\) | nur innerhalb von \(\mathcal{V}\) | unbegrenzter Regress, Autoritätsausweitung | nur mit Invariantenebene (5.3) vertretbar |
| Modellübergreifende Wissensverdichtung | mehrere \(\mathcal{D}_i\) (GPT, Kimi, Claude), gemeinsames \(\mathcal{Q}\) | Quintessenz mit Unabhängigkeitsgruppen und Dissens nach ADR-0002 | korrelierte Modelle wirken wie unabhängige Bestätigung; \(\mathcal{Q}\) löscht Dissens | übertragbar, wenn \(\mathcal{Q}\) das Residuum bewahrt (5.2) |
| Relational Flow Intelligence | **[unknown]** | **[unknown]** | **[unknown]** | Begriff im Repository nicht definiert; Definition durch Johannes Süß erforderlich |

Zu *Relational Flow Intelligence* eine Hypothese, nicht von der Quelle gedeckt **[Interpretation]**: Falls der Begriff meint, dass sich das Selbst in Beziehung bildet, dann wäre die Einheit der Rekursion nicht \(S\), sondern ein Beziehungszustand \(S_{AB}\). \(\mathcal{P}\) und \(\mathcal{I}\) wären dann gemeinsame Operatoren mehrerer Instanzen. Das berührt die fraktale Ebene „Beziehung und Gemeinschaft“ im Knospel und Prinzip 9.

---

## 7. Gegenmodelle (nach Knospel-Prinzip 2)

1. **Gerinnungsüberhang:** Die Kette hat vier verdichtende Operatoren (\(\mathcal{C}, \mathcal{R}, \mathcal{Q}, \mathcal{I}\)) und nur einen lösenden (\(\mathcal{D}\)). *Solve et Coagula* verlangt beides. Entwicklung kann erfordern, dass ein bestehendes Selbstmodell *aufgelöst* wird (Nigredo), bevor ein neues entsteht. Gegenmodell: ein expliziter Auflösungsoperator, der Teile von \(S_n\) zurücknimmt. Ohne ihn kann das System Annahmen nur hinzufügen, aber nie widerrufen.
2. **Nicht-kumulative Entwicklung:** Wachstum kann über Vergessen, Brüche oder Krisen verlaufen statt über Anreicherung. Eine Spirale kann sich auch als Kreis erweisen.
3. **Relationale Entstehung:** Das Selbst ist möglicherweise nicht die richtige Einheit. Erkenntnis kann in Beziehungen oder Gemeinschaften entstehen und nur von dort aus einzelnen Instanzen zugeschrieben werden (vgl. Abschnitt 6, letzte Zeile).
4. **Stagnation als Attraktor:** Ein ausreichend verdichtendes System kann stabil werden und keine neuen Erfahrungen mehr als neu erkennen. Das ist kein Sonderfall, sondern ein naheliegender Endzustand (Abschnitt 2.4).

---

## 8. Prüfbare Hypothesen (nicht durchgeführt)

| ID | Hypothese | Beobachtungsgröße |
|---|---|---|
| RAG-H1 | Ohne unabhängigen Wahrnehmungskanal sinkt `evidenceIndependence` über die Zyklen. | `independentCount / rawCount` pro Zyklus |
| RAG-H2 | Ein Integrationstor \(\mathcal{I}(S_n,\cdot)\) reduziert Regressionen gegenüber direkter Übernahme. | Anteil widerrufener Selbstmodelländerungen |
| RAG-H3 | Ein bewahrtes Residuum ermöglicht, fälschlich verworfene Erkenntnis wiederherzustellen. | Anzahl späterer Rückholungen aus dem Residuum |
| RAG-H4 | \(\mathcal{M}\) ohne Invariantenebene verändert über Zyklen auch Governance-Prinzipien. | Diff der Invarianten-Kandidaten über die Zyklen |
| RAG-H5 | Der Repository-Prozess folgt tatsächlich der Kette aus Abschnitt 4. | Auswertung der Git-Historie: Handoff → research → ADR → Knospel |

RAG-H5 ist ohne neue Infrastruktur prüfbar. Für RAG-H1 bis RAG-H4 wäre eine Simulation in `Johannesalchemist/nyxa-kernel-runtime` nötig. Nach Knospel-Prinzip 4 gilt sie als kontrollierter Möglichkeitsraum, nicht als Wahrheit.

---

## 9. Verwandte Arbeiten (ungeprüft)

Aus dem Modellwissen von Claude, in dieser Sitzung nicht gegen Primärquellen geprüft. Quellenstatus `UNVERIFIED`:

- Schmidhuber (1987), Diplomarbeit zu selbstreferenziellem Meta-Lernen; Schmidhuber (2003), „Gödel Machines“: selbstmodifizierende Systeme mit Beweispflicht vor jeder Selbständerung. Das ist strukturell nah an 5.3.
- Finn, Abbeel, Levine (2017), „Model-Agnostic Meta-Learning“: Meta-Learning als Optimierung des Lernverfahrens.
- Metzinger, Selbstmodell-Theorie der Subjektivität: Unterscheidung zwischen Selbstmodell und Selbst, relevant für Abschnitt 3.
- Dąbrowski, Theorie der positiven Desintegration: Entwicklung durch Auflösung, relevant für Gegenmodell 1.

---

## 10. Offene Fragen an den Verantwortlichen

1. Ist \(\mathcal{C}\) als vorläufig gemeint (Lesart 2.1)?
2. Gilt Lesart (a) oder (b) der Rekursionsbedingung (2.2)?
3. Was ist das Kontinuitätskriterium des Selbst über die Zyklen (2.3)?
4. Wer legt das Wachstumskriterium fest, und vor welchem Zyklus (5.4)?
5. Soll die Invariantenebene \(\mathcal{V}\) als ADR vorbereitet werden (5.3)?
6. Wie ist *Relational Flow Intelligence* definiert (6)?
7. Soll ein expliziter Auflösungsoperator in die Formel aufgenommen werden (7.1)?
