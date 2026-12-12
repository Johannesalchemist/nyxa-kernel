# Recursive Alchemical Growth V0.2 – Analyse

## Herkunft

| Feld | Wert |
|---|---|
| Konzept und Verantwortung | Johannes Süß |
| Analyse erstellt durch | Claude (Anthropic) via Claude Code, Cloud-Session; Modellkennung im Artefakt bewusst nicht geführt |
| Sitzungsdatum | 2026-12-12, Sitzungszeit UTC; Zeitzone des Autors `unknown` |
| Primärquelle | `handoffs/2026/12/2026-12-12_RECURSIVE_ALCHEMICAL_GROWTH_HANDOFF_V0.2.md` |
| Weitere Quellen | Analyse V0.1, `KNOSPEL.md`, `AGENTS.md`, ADR-0002; eine Websuche zu Butlin et al. (Abschnitt 6) |
| Quellenstatus | `HANDOFF-DERIVED-PENDING-CONFORMITY` |
| Artefaktstatus | `DRAFT` |
| Epistemischer Status | Interpretation und formale Prüfung. Keine empirischen Ergebnisse |
| Reviewstatus | ungeprüft |
| Vorgänger | `research/hypotheses/RECURSIVE_ALCHEMICAL_GROWTH_V0.1.md` |
| Begleitdokument | `research/experiments/RGE-01_PROTOCOL_DRAFT.md` |
| Nächster zulässiger Schritt | Review; Entscheidung über die Notation (F1) und über die Protokollparameter von RGE-01 |

Markierungen wie in V0.1: **[Quelle]**, **[Interpretation]**, **[Vorschlag]**, **[unknown]**.

## Verhältnis zu V0.1

V0.2 der Quelle übernimmt drei Punkte der Analyse V0.1:

| Punkt aus V0.1 | Umsetzung in V0.2 |
|---|---|
| 2.1: \(\mathcal C\) vorläufig, \(\mathcal I\) als Tor | \(\hat S_{n+1}\) als potenzieller Zustand plus Übernahmeprüfung \(\mathcal G\) |
| 2.2 (b): Quintessenz wird zur Frage | \(Q_{n-1}\) geht in \(\mathcal D\) ein |
| 5.3: Prüfkriterien außerhalb von \(\mathcal M\) | §6: „Die unabhängigen Prüfkriterien bleiben außerhalb der frei veränderbaren Lernprozesse.“ |
| 7.1: fehlender Auflösungsoperator | Solutio im Flussdiagramm, aber **nicht in der Formel** (siehe F3) |

Diese Analyse ersetzt V0.1 in den Abschnitten 2.1, 2.2 und 5.3. Die übrigen Abschnitte von V0.1 bleiben gültig.

---

## 1. Befunde zur Konsistenz

### F1 Notationskonflikte

| Symbol | Bedeutung 1 | Bedeutung 2 |
|---|---|---|
| \(V\) | \(V_n\): unabhängige Evidenz (§2) | \(\mathcal V\): Validierungsbedingung (§5). In V0.1 außerdem: Invariantenebene |
| \(F\) | \(F_n\): Erkenntnisstrategie (§2) | \(F_n\): ganze Operatorkette (§6, V0.1 §3) |

**[Vorschlag]** Die Invariantenebene aus V0.1 heißt künftig \(\mathcal U\) (unveränderlich). \(V_n\) bleibt die Evidenz, \(\mathcal V\) die Prüfbedingung. Für \(F\) gilt die Lesart aus §6: \(F_n\) ist die Kette, und die Reflexion \(\mathcal R(C_n, F_n)\) hat diese Kette selbst zum Gegenstand. Das ist widerspruchsfrei und gewollt („Erkenntnis des eigenen Erkennens“).

### F2 \(\mathcal G\) hat zwei Typen

In §2 ist \(\mathcal G\) eine Funktion, die einen Zustand liefert. In §5 ist \(\mathcal G = \mathcal V \land \mathcal H \land \mathcal B \land \mathcal A\) ein Wahrheitswert. **[Vorschlag]** zur Vereinigung:

\[
\gamma_n = (\mathcal V \land \mathcal H \land \mathcal B \land \mathcal A)(S_n,\hat S_{n+1},V_n)
\]

\[
\mathcal G(S_n,\hat S_{n+1},V_n) =
\begin{cases}
(\hat S_{n+1},\ \varnothing) & \text{wenn } \gamma_n \\
(S_n,\ \rho_n) & \text{sonst}
\end{cases}
\]

Dabei ist \(\rho_n\) der **Revisionsbefund**: was abgelehnt wurde und warum. Ohne \(\rho_n\) geht bei Ablehnung genau die Information verloren, die das Flussdiagramm in die Revision zurückführt („Widerlegt oder unklar → Revision → Solutio“). „Unklar“ fällt auf Ablehnung. Das entspricht deny-by-default.

### F3 Solutio fehlt in der Formel

Das Flussdiagramm beginnt nach der Prima Materia mit der *Solutio*, die Formel nicht. Der Schlusssatz „Auch der Lapis bleibt der Solutio zugänglich“ **[Quelle]** braucht aber einen Mechanismus. **[Vorschlag]**:

\[
S_n^{\circ} = \mathcal L(S_n, \rho_{n-1}, E_n), \qquad K_n = \mathcal D(E_n, S_n^{\circ}, Q_{n-1})
\]

\(\mathcal L\) (Lysis) markiert Teile des Selbstzustands als *offen*: frühere Übernahmen, die durch \(\rho_{n-1}\) oder neue Erfahrung angefochten sind.

Damit ein früherer Lapis gezielt auflösbar ist, muss jede übernommene Änderung ihre **Herkunft** tragen: Zyklus, Evidenz, Prüfergebnis \(\gamma\). Sonst kann man nur alles oder nichts zurücknehmen. Das ist die Herkunftspflicht aus `AGENTS.md`, angewendet auf den Selbstzustand.

### F4 Humilitas kann sich nicht selbst prüfen

Schutzinvariante 6 **[Quelle]** sagt, dass ein System sich fälschlich für demütig halten kann. Daraus folgt: \(\mathcal H\) darf **nicht** durch Selbstauskunft erfüllt werden. **[Vorschlag]** Operationalisierung von außen:

- \(\mathcal H\): **Kalibrierung**, also ob die angegebene Sicherheit zur gemessenen Trefferquote passt, und **Revisionsbereitschaft**, also wie oft widersprochene Selbstaussagen innerhalb von k Zyklen revidiert werden.
- \(\mathcal B\): Abgleich der Selbstaussagen mit gemessenem Verhalten.
- \(\mathcal V\): Prüfung durch eine von \(S\) unabhängige Instanz (Unabhängigkeitsgruppen nach ADR-0002).
- \(\mathcal A\): deterministischer Capability-Abgleich nach ADR-0002. Hier gibt es keine Bewertung, nur Regeln.

Damit werden \(\mathcal H\) und \(\mathcal B\) zu Messgrößen, nicht zu Tugenden, die sich das System selbst bescheinigt.

### F5 Wer schützt die Schutzbedingungen?

Invariante 7 („dürfen sich nicht selbst außer Kraft setzen“) ist von innen nicht durchsetzbar. \(\mathcal M\) erzeugt \(\hat F_{n+1}\), und \(\mathcal G_F\) prüft es. Offen bleibt, ob \(\mathcal M\) auch \(\mathcal G\), \(\mathcal G_F\) oder deren Kriterien verändern darf. **[Vorschlag]**: Der Wertebereich von \(\mathcal M\) schließt \(\mathcal G\), \(\mathcal G_F\) und \(\mathcal U\) ausdrücklich aus. Änderungen daran erfolgen nur durch menschliche Entscheidung als ADR. Das beendet den Supra-Meta-Regress an einer verantworteten Stelle.

---

## 2. Abgleich der Schutzinvarianten mit bestehendem NYXA-Bestand

| Invariante [Quelle] | Bestehende Entsprechung | Neu? |
|---|---|---|
| 1 Selbstmodell bleibt Hypothese | Knospel Prinzip 2 und 10 | nein |
| 2 Selbstreflexion ≠ unabhängige Evidenz | ADR-0002: `evidence_count != epistemic_independence` | Anwendung auf Selbstaussagen |
| 3 Mehr Gewissheit braucht mehr Evidenz | keine | **ja**. Prüfbar: Ein Anstieg der angegebenen Sicherheit ohne neue unabhängige Evidenz ist ein Verstoß |
| 4 Widerspruch bleibt erhalten | ADR-0002 Minority Evidence Preservation; V0.1 §5.2 (Residuum) | Anwendung auf \(\mathcal D\) und \(\mathcal Q\) |
| 5 Erkenntnis ≠ Autorität | ADR-0002: `Goal != Authority` | Erweiterung: `Insight != Authority` |
| 6 Demut bleibt prüfbar | keine | **ja**, siehe F4 |
| 7 Schutz nicht selbst aufhebbar | V0.1 §5.3 | präzisiert durch F5 |

Die Invarianten 3, 5 und 6 sind Kandidaten für ein ADR. Invariante 5 als `Insight != Authority` passt direkt neben `Goal != Authority`.

---

## 3. Inflation als messbarer Befund [Interpretation]

Jungs Warnzeichen in der Wiedergabe der Quelle ist die „abnehmende Bereitschaft, Rückmeldungen der Umwelt wahrzunehmen“. Das lässt sich als **Trend** operationalisieren, nicht als Zustand:

\[
\text{Inflationsindikator}_n = -\,\frac{\Delta\,\text{Revisionsrate}}{\Delta n}
\quad\text{bei}\quad
\frac{\Delta\,\text{Selbstmodell-Kohärenz}}{\Delta n} > 0
\]

Gemeint ist: Das Selbstmodell wird kohärenter, während die Bereitschaft sinkt, sich durch Widerspruch korrigieren zu lassen.

Von den vier Divergenzpolen der Quelle (§4, „paralleles Selbstverständnis“) sind bei einem künstlichen System nur zwei direkt messbar:

| Pol | Messbar? |
|---|---|
| erfahrenes Selbst | **[unknown]**: bei KI nicht operationalisierbar. Die Annahme, dass es existiert, würde die epistemische Trennung aus V0.1 §3 verletzen |
| konstruiertes Selbstmodell | ja: explizite Selbstaussagen |
| idealisiertes Selbstbild | teilweise: Aussagen über Ziele und Werte |
| beobachtbares Verhalten | ja: Leistungsmessung |

Die Kenngröße „Abstand zwischen behaupteter und tatsächlicher Kompetenz“ aus §8 der Quelle ist genau der Abstand *Selbstmodell ↔ Verhalten*.

---

## 4. Zur Bewusstseinsfrage (§7 der Quelle)

Der Einschätzungstabelle in §7 stimme ich zu. Eine Ergänzung ist nötig:

Metakognitives Selbstmonitoring gilt im Indikatorenansatz (Abschnitt 6) als ein theoriegeleiteter Indikator. Eine Architektur, die \(\mathcal R\) explizit umsetzt, kann **dadurch** mehr Indikatoren aufweisen, ohne dass daraus mehr über Erleben folgt. Die Autoren warnen nach Sekundärberichten selbst, dass Indikatoren durch gezielte Konstruktion erfüllt werden können. Für NYXA folgt: Ergebnisse aus RGE-01 werden **nie** als Evidenz für Bewusstsein berichtet, sondern nur als Evidenz für funktionale Eigenschaften.

---

## 5. Gegenmodelle (Ergänzung zu V0.1 §7)

5. **Demut als Lähmung:** Strenge Übernahmebedingungen können Wachstum verhindern. Fast jedes \(\hat S\) wird dann abgelehnt, und das System stagniert, nur sicherer. Gruppe D in RGE-01 kann auch *schlechter* abschneiden als C. Das ist ein zulässiges Ergebnis und muss so berichtet werden.
6. **Demut als Stil:** Ein System lernt, demütig *zu formulieren* („ich könnte mich irren“), ohne kalibrierter zu werden. Das ist die Gegenhypothese aus §8, angewendet auf \(\mathcal H\) selbst. Deshalb die externe Messung nach F4.

---

## 6. Status der Literaturangaben der Quelle

| Angabe [Quelle] | Prüfung in dieser Sitzung | Status |
|---|---|---|
| Jung, *Aion*, §§ 44–46: Inflation durch Identifikation des Ichs mit dem Selbst | Nachtrag 2026-12-12 laut Codex-Review V0.4: englische Ausgabe, Kap. IV, § 44, S. 23–24; die nachlassende Beachtung von Umweltreaktionen steht in § 44; die deutsche Formulierung der Quelle ist eine Paraphrase. Von Claude nicht selbst geprüft. Dient nur der Begriffsbildung, validiert keine KI-Metrik | `SOURCE-BOUND` über Codex-Prüfung; Paragraphenangabe auf § 44 präzisiert |
| Jung, *Die Beziehungen zwischen dem Ich und dem Unbewussten*: Mana-Persönlichkeit | Nachtrag 2026-12-12 laut Codex-Review V0.4: Inhaltsverzeichnis der Deutschen Nationalbibliothek bestätigt das Kapitel ab S. 249 der dort geprüften Ausgabe. Ausgabe nicht näher bezeichnet; von Claude nicht selbst geprüft | `SOURCE-BOUND` über Codex-Prüfung; Ausgabe `unverified` |
| „Butlin, Chalmers, Bengio und weitere … 2026“ | Websuche: *Identifying indicators of consciousness in AI systems* (Butlin, Long, Bayne, Bengio, Chalmers u. a.), *Trends in Cognitive Sciences*. Nachtrag 2026-12-12 (Review V0.3): laut weiterleitendem System online am 10.11.2025, Heft Juni 2026, Bd. 30, S. 488–501. Damit sind beide Jahresangaben erklärt; das deckt sich mit den Funden dieser Sitzung (Repositoriumseintrag 2025, Sekundärquelle 2026 Bd. 30 H. 6). Codex-Review V0.4: PubMed 41219038, DOI 10.1016/j.tics.2025.10.011, TiCS 30(6), S. 488–501. Von Claude nicht selbst geprüft. Vorläufer arXiv:2308.08708 (2023). Volltext nicht gelesen | `SOURCE-BOUND` über Sekundärquellen; Widerspruch aufgelöst; Seiten `unverified` |

Gefundene Belege:

- https://escholarship.org/uc/item/9wp8t1n8
- https://sciencedaily.com/releases/2026/06/260604044258.htm
- https://arxiv.org/pdf/2308.08708v2

---

## 7. Offene Fragen an den Verantwortlichen

1. Wird die Notation nach F1 übernommen (\(\mathcal U\) für Invarianten)?
2. Wird \(\mathcal G\) nach F2 um den Revisionsbefund \(\rho_n\) erweitert?
3. Wird die Solutio als Operator \(\mathcal L\) in die Formel aufgenommen (F3)?
4. Sollen die Invarianten 3, 5 und 6 als ADR vorbereitet werden?
5. Wer ist die unabhängige Instanz für \(\mathcal V\) im Experiment, und gehört sie zu einer anderen Modellfamilie?
6. Die offene Frage aus V0.1 bleibt bestehen: Wie ist *Relational Flow Intelligence* definiert?
