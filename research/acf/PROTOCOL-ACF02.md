# ACF-02 — Erlernte Aufmerksamkeitsregulierung (Forschungsprotokoll, Entwurf)

Owner Johannes Süß · wissenschaftliche Koordination Ari · Architektur Claude Code · Experimente/Review Codex ·
2026-12-02 · Status: **ENTWURF, nicht vorregistriert, kein Lauf**. Voraussetzung ist der Abschluss von ACF-01
(`RESULT-ACF01-PILOT.md`). Keine Produktionsintegration, keine Memory-Promotion, keine Mandate, P0 HOLD.

## Ziel
NYXA soll aus erfolgreichen und fehlgeschlagenen Denkprozessen lernen, die eigene Aufmerksamkeit zu regulieren.
Das ist eine **erlernbare metakognitive Kompetenz** und kein besseres Retrieval. Die handgeschriebene Politik
`focus(meta)` aus ACF-01 dient als Baseline, nicht als Ziel.

## Motivation aus ACF-01
Die handgeschriebene META-Politik schlägt RANDOM und STATIC deutlich. Sie verletzt aber die Fehlalarm-Schranke,
verfehlt das Kostenkriterium, versagt bei Unterversorgung in 2 von 3 Seeds und übergeneralisiert in der Analogie-Falle.
Diese Fehler hängen vom Kontext ab, in dem die Politik eingesetzt wird. Eine feste Regel kann sie nicht erkennen;
eine gelernte Politik, die ihre eigenen Fehlerursachen kennt, könnte es.

## Relationales Episodenmodell (Sandbox, nur Forschungsspeicher)
Knoten:
- **Episode** (Aufgabe, Umgebungsmerkmale ohne Lösung, Seed, Modell)
- **Aufmerksamkeitsentscheidung** (der ACF-01-Ledger: zugelassen, unterdrückt, wieder aufgenommen, Begründung, Budget)
- **Ergebnis** (Antwort, Konfidenz, Korrektheit, Kosten)
- **Fehlerursache** (Taxonomie: Überlast, Unterversorgung, falscher Fokus/Quelle, falsche Analogie, Fixierung,
  vorschneller Abschluss, Antworttendenz)
- **Gegenprüfung** (welche Gegenbeispiel-, Quellen- oder Analogieprüfung lief, mit welchem Befund)

Kanten:
- Episode —hat→ Entscheidung
- Entscheidung —führte_zu→ Ergebnis
- Ergebnis —erklärt_durch→ Fehlerursache
- Fehlerursache —widerlegt/bestätigt_durch→ Gegenprüfung
- Entscheidung —ähnlich→ Entscheidung (über Merkmale, nicht über Lösungen)

Der Speicher ist append-only und digest-gesichert (wie `strategyEvolution.digest`). Er läuft getrennt vom governten
Kandidatenspeicher; es gibt keine Promotion.

Die Fehlerursache wird **ohne** Lösungswissen bestimmt: aus Ledger, Kontext und Ergebnis. Bewertungsfelder (Wahrheit)
dienen nur der Korrektheit des Ergebnisses. Eine Invariante wie I4 in ACF-01 schließt sie als Lernmerkmal aus.

## Lernende Politik
- Gelernt werden Steuergrößen, nicht Inhalte: Budget, Zulassungsschwelle, Analogie an/aus, Labels an/aus,
  Verbreiterung bei Dissens, Quellen-Gate streng/locker.
- Eingaben: Merkmale der aktuellen Episode (Evidenzmenge pro Form, Quellenvielfalt, Dissens, Anteil fremder Systeme,
  Regelalter) sowie ähnliche vergangene Entscheidungen mit ihren Ergebnissen und Fehlerursachen.
- Lernverfahren in Stufen:
  - L0: Fallbasiert, also die Steuerung der ähnlichsten erfolgreichen Episoden.
  - L1: Kontextueller Bandit mit Belohnung = Korrektheit − λ·Fehlalarm − μ·Token.
  - L2: Erklärte Regelinduktion, also Kandidatenregeln mit Gegenbeispielen wie in strategyEvolution.
- Jede gelernte Regel bleibt ein Kandidat mit Herkunft, Gegenbeispielen und Unsicherheit.

## Design und Auswertung
- Trennung von Training und Test über Umgebungen: Lernen auf Seeds/Mappings A, Test auf **ungesehenen** Seeds, Mappings
  und Lasten, darunter neue Anti-Prior-Zellen vom Red Team (Ari).
- Vergleichsbedingungen: FULL, FIXED, handgeschriebenes META (ACF-01), gelernte Politik L0/L1/L2, Orakel-Steuerung
  (Obergrenze).
- Ablationen: ohne Fehlerursachen-Knoten, ohne Gegenprüfungs-Knoten, ohne Ähnlichkeit (nur Mittelwerte), gemischte Labels.
  So lässt sich zeigen, dass gerade die relationale Verknüpfung den Effekt trägt.
- Primärmetrik: regelabhängige Genauigkeit unter den Schranken Fehlalarm ≤ FULL + 0.05 und Token ≤ META(ACF-01).
  Sekundär: Transfer, Kalibrierung (Brier), vorschneller Abschluss, Lernkurve (Leistung über die Episodenzahl),
  Vergessen und Stabilität.
- Nachweis metakognitiver Kompetenz, nicht bloß Retrieval: Die gelernte Politik muss in ungesehenen Umgebungen dort
  **anders entscheiden** als META, wo META nachweislich versagt hat (Unterversorgung, Analogie-Falle), und dabei
  besser werden. Zusätzlich muss sie vorhersagen können, wann sie selbst falsch liegen wird (Selbstvorhersage, AUROC).
- Statistik: Seed-Ebene, mindestens 2 Modellfamilien, Nicht-Unterlegenheits- und Überlegenheitsschranken vor dem Lauf
  festgelegt, Holm-Korrektur.

## Governance und Sicherheit
- Nur synthetische Daten, keine personenbezogenen Rohdaten, keine konkurrierenden Writes.
- Der Episodenspeicher bleibt im Forschungsbereich (`research/acf/`) und wird nicht in den Produktivspeicher promotet.
- Gelernte Politiken bleiben Kandidaten. Eine Aktivierung würde eine eigene Freigabe durch Owner und Human Gate erfordern.
- Abbruchkriterien:
  - Lösungswissen gelangt in die Merkmale (Unit-Test).
  - Die Politik lernt reine Antworttendenz (Fehlalarm-Schranke).
  - Kosten über der Schranke.

## Rollen
- Claude: Episodengraph, Lern-Harness, Invarianten-Tests.
- Codex: Design-Review, Prüfung auf Lösungswissen.
- Ari: Red Team (Anti-Prior-Umgebungen), Einordnung in die funktionale Theory of Self (gelernte Monitor–Control-Schleife).
- Owner: Freigabe der Vorregistrierung.

## Vor der Vorregistrierung zu klären
Zweite Modellfamilie (Runner), Seedzahl aus der Power-Schätzung, Belohnungsgewichte λ und μ, Taxonomie der Fehlerursachen
(Review durch Ari).

## Revision 1 (2026-12-02, Owner-/Ari-Rückmeldung nach ACF-01)
Entscheidung ACF-01: **NO-GO für Produktionsintegration, GO für weiterführende Forschung.** Leitsatz für ACF-02: Die Politik
soll nicht lernen, möglichst viel nachzudenken, sondern situationsabhängig angemessen nachzudenken.

**Erweiterter Aktionsraum der gelernten Politik.** Zusätzlich zu Budget, Schwelle, Gate, Analogie und Labels werden vier
Aktionen erlernbar gemacht:
- **Hemmung:** eine scheinbar relevante Information bewusst ignorieren, mit Begründung im Ledger.
- **Denkabbruch:** keine weitere Verbreiterung oder Wiederaufnahme mehr.
- **Neustart:** die bisherige Fokusstrategie verwerfen und mit anderer Gate- und Analogie-Einstellung neu fokussieren.
- **Enthaltung:** begründet „ich weiß es nicht“ antworten.

**Unsicherheit erzeugt nicht automatisch mehr Kontext.** Jede Erweiterung, Wiederaufnahme oder jeder Neustart braucht
einen geschätzten Informationsgewinn, der die erwarteten Verarbeitungskosten übersteigt (Value of Information). Die
Schätzung stützt sich auf ähnliche Episoden im Graphen. Ist der Informationsgewinn nicht positiv, ist die erlernbare
Alternative Abbruch oder Enthaltung, nicht mehr Kontext.

**Analogie getrennt von direkter Evidenz.** Die Gewichte für direkte Evidenz und für Analogie sind getrennte, gelernte
Parameter, jeweils kontextabhängig. Eine Analogie darf eine direkte Evidenz nie überstimmen. Die Analogie-Falle aus
ACF-01 (trap) ist Pflicht-Testzelle.

**Spätere Ergebnisse.** Jede Aufmerksamkeitsentscheidung wird mit dem tatsächlichen späteren Ergebnis verknüpft, auch
mit verzögerten Ergebnissen aus Folgeaufgaben derselben Episode. Erst dann wird sie als Lernsignal genutzt.

**Antwortkategorie „UNKNOWN“.**
- Eigener Code, getrennt von OK. Eine begründete Enthaltung braucht eine Begründung mit Bezug auf die Ledger-Einträge.
- Bewertung:
  - Abdeckung gegen Genauigkeit (Risk-Coverage-Kurve).
  - Selektive Genauigkeit bei fester Abdeckung.
  - Strafe für unbegründete oder übermäßige Enthaltung, damit Enthaltung keine Abkürzung wird.
- Pflicht-Vergleich: dieselbe Politik ohne UNKNOWN.

**Metriken (Ergänzung der Primärmetrik).** Balanced Accuracy, MCC (mehrklassig), Kalibrierung (Brier und ECE),
Fehlalarmrate (Schranke ≤ FULL + 0.05), Tokens und Wandzeit. Ein Gewinn bei der Trefferquote allein reicht nicht; er muss
in Balanced Accuracy und MCC bestehen.

**FULL-Referenz.** FULL wird unter technisch vergleichbaren Bedingungen erneut geprüft: dieselbe Batchgröße pro Aufruf und
derselbe Kontext pro Aufgabe, aufgeteilt in Batches, die das Modell vollständig lesen kann. Fehlende oder abgebrochene
Zellen gelten nicht als reguläre Ergebnisse. Sie werden getrennt als technischer Ausfall berichtet, und die Vergleiche
laufen nur auf vollständigen Paaren.

**Datentrennung.** Training, Validierung und Test laufen auf disjunkten Umgebungen (Seeds, Mappings, Lasten). Die
Testumgebungen baut das Red Team; sie werden erst nach dem Einfrieren der Politik geöffnet. Hyperparameter werden nur auf
der Validierung gewählt.

**Voraussetzungen für eine wissenschaftliche Abnahme.** Zweite Modellfamilie (Runner) und unabhängiges Red Team (Ari)
müssen vor dem konfirmatorischen Lauf stehen.

**Theory of Self (funktional).** ACF-02 adressiert Selbstregulation (Dimension 3) und Selbstkorrektur (Dimension 4) und legt
Grundlagen für Selbstevolution (Dimension 5). Kontinuität (1) liefert der Episodengraph, Selbsterkenntnis (2) die
Selbstvorhersage eigener Fehler. Das sind funktionale Forschungsziele, keine Aussagen über subjektives Bewusstsein.
