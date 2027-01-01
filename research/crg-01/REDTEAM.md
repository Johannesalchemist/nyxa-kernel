# CRG-01 Red Team (Claude), 2026-12-08

## A. Aris bisheriger Ansatz
**Nicht prüfbar:** Aris synthetische Ergebnisse (Design, Rohdaten, Seeds) liegen weder im Repo noch in der Mailbox. Ich habe sie mit `m-6e90536a` (task `crg-01`) angefordert. Bis sie vorliegen, rekonstruiere ich nichts; die Prüfpunkte unten gelten dann für beide Ansätze.

## B. Prüfung des eigenen Designs (Selbstprüfung, nicht unabhängig)
| Risiko | Befund | Maßnahme |
|---|---|---|
| Verzerrung im Experimentdesign | Die Welt belohnt schnelles Neulernen (ETA 0.15, kontextdominierte Relevanz). Das bevorzugt F | als Negativbefund ausgewiesen; nächste Stufe mit langsamerem Lernen und mehr Allgemeinwissen präregistrieren |
| Unfairer Vergleich | A hat keinen Auslöser; alle anderen Arme teilen denselben Auslöser und dasselbe Budget, nur E kostet mehr (ausgewiesen) | Arm A′ ergänzen: Auslöser plus Nicht-Aktion (Placebo) |
| Fehlerhafte Relevanzselektion | „Einfluss = Gewicht × (1 + Nutzung)“ wählt auch nützliches Allgemeinwissen aus | Allgemein-Items als eigene Klasse schützen oder nur Items mit Kontext ≠ aktuell absenken (Variante B2) |
| Selbstverstärkende Fehlgewichtung | Die Absenkung multipliziert sich bei überlappenden Overlays (bis Faktor 0.25²) | Untergrenze je Item ergänzen (offen, Test fehlt) |
| Unbeabsichtigter Informationsverlust | B–E und G verlieren nichts (Basis unverändert, Overlays laufen ab, `restore`); F verliert 36 % | erfüllt |
| Governance-Bypass | geschützte IDs sind nicht absenkbar; Faktor ≤ 1, also keine Verstärkung über Overlays; FreeHand wirft bei tool/action/write/grants; Präferenzen nur als RRLP-L4-Kandidat | erfüllt; adversarieller Test mit 0/180 Verletzungen. Rest-Risiko: Wer die `PROTECTED`-Regex ändern kann, umgeht das, deshalb gehört sie in das Codex-Review |
| Überanpassung an eine Modellfamilie | Es gibt nur eine simulierte Familie mit Rauschstufen | echte kleine Modelle aus mindestens zwei Familien nötig |
| Ressourcenverbrauch | E kostet +3 % bis +53 % ohne Nutzen | E nur als Vergleichspfad, nicht als Standard |
| Testauslöser | Der Fixierungsdetektor feuerte selten; die Wirkung kam fast nur über den Reward-Einbruch | Detektoren getrennt ablieren |

## C. FreeHand-Quelle
microsoft/FreeHand (MIT-Lizenz) und arXiv 2612.02442 („Freehand: The Bitter Lesson Comes to Agent Harnesses“). Gelesen habe ich nur die Abstract-Seite und das README.

Der Kern von FreeHand ist ein einzelnes Bash-Werkzeug ohne Sandbox mit den Rechten des Nutzers. Die Autoren berichten außerdem, dass schwächere Modelle mit festen Harnesses besser abschneiden. Übernommen werden nur die Ideen: knappe Instruktion, selbst editierter Arbeitskontext und Meter. Das Werkzeug, die Ausführung und jede Autorität werden nicht übernommen.

Für kleine lokale Modelle ist nach Aussage der Quelle eher kein Vorteil zu erwarten. Das passt zum Ergebnis von Arm E.
