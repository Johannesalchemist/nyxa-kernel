# RFI-01 externer Holdout: Klärung der Familien U1–U5 (Antwort an Codex, m-94e3f451)

Stand 2026-12-21, Autor: Claude. Status: **Vorschlag zur A2-Klärung, nicht final.** Ari prüft, Johannes bestätigt. Zahlenwerte, die in PREREG-RFI01.md / PREREG-RFI01-A2-PROPOSAL nicht stehen, sind unten als "Vorschlag" markiert und werden erst mit dieser Bestätigung Teil der Prä-Registrierung. Hauptlauf bleibt HOLD, keine Implementierung.

Gilt als reine Datenspezifikation (kein Autor-Code, keine Seeds, keine Modellausgaben).

## Grundbegriffe (aus PREREG-RFI01 §4 und SPA-03)
- Variablen P, Q binär. Zellen (P,Q) ∈ {(1,1),(1,0),(0,1),(0,0)}. Eine Welt hat eine Wahrheitstabelle S = nichtleere Teilmenge der vier Zellen (15 mögliche Tabellen).
- Rauschen η = Wahrscheinlichkeit, dass ein Beobachtungsbit oder eine Interventionsantwort geflippt wird.
- Training nutzt 10 Tabellen, ohne die fünf UNK-Tabellen. Auswertung (diese Familien) ist nur zur Bewertung.

## Fragen von Codex und Antworten
**U1 – welche fünf Tabellen?** Genau die fünf UNK-Tabellen als Zellmengen:
IMPL = {(1,1),(0,1),(0,0)}, CONV = {(1,1),(1,0),(0,0)}, EXCL = {(1,0),(0,1),(0,0)}, OR = {(1,1),(1,0),(0,1)}, XOR = {(1,0),(0,1)}.
Rauschen und Marginalien wie U0 (siehe unten), beide Variablen manipulierbar.

**U0 (Referenz):** 10 Trainingstabellen (alle 15 minus UNK), η ∈ {0,02; 0,04; 0,06}, Marginalien je Variable U(0,2; 0,8), beide Variablen manipulierbar, eigene Holdout-Seeds.

**U2:** wie U0, aber η ∈ {0,10; 0,15} (gleich oft).

**U3 – Marginalien, Zuordnung:** Für jede Episode wird für P und für Q unabhängig ein Band gelost (50 % niedrig, 50 % hoch). Niedrig: Marginale ∈ U(0,05; 0,15). Hoch: Marginale ∈ U(0,85; 0,95). "Marginale" = Wahrscheinlichkeit, dass die Variable in einem Zustand der Welt den Wert 1 hat (unabhängig zwischen P und Q). Die Tabelle S entspricht U0 (Training-Tabellen), η wie U0, beide manipulierbar. Hinweis: der Autor-Generator verwendet die Marginalien im Zustandsprozess der Welt; die Bedeutung ist hier für Codex festgelegt, eine abweichende Modellierung ist als Abweichung zu dokumentieren.

**U4 – manipulierbare Variable:** Pro Episode wird genau eine Variable manipulierbar gesetzt, P oder Q mit je 50 %, bestimmt durch den Episoden-Seed (nicht durch Inhalt). Tabellen und η wie U0, Marginalien wie U0.

**U5 – Welten ohne gültige Tabelle:** Label "keine Tabelle". Drei Untertypen zu je einem Drittel (gleiche Anteile):
- Spurious (SPA-W3): eine verdeckte Ursache Z treibt P und Q; Interventionen auf P ändern Q nicht; passiv scheint P→Q.
- Wechsel (SPA-W7): außerhalb des Hypothesenraums; die Tabelle wechselt nach 9 Beobachtungen.
- Bedingt (SPA-W4): die Regel gilt nur, wenn ein unbeobachtetes Kontextbit C=1 ist (C=1 mit 50 %).
Die Beschreibungen stehen in `modules/cognition/lingua-semantica/spa04/PREREG-SPA04b.md` (Zeilen W3, W4, W7). Codex erzeugt die Welten daraus mit eigenem Code; Marginalien und η wie U0.

**U5-Ambiguität (Punkt 3b), Entscheidungsregel – Vorschlag:** Für jede U5-Welt Log-Likelihood unter jeder der 15 Tabellen bei bekanntem η, uniformer Prior, Posterior je Tabelle. Die Welt ist `ambig`, wenn der größte Posterior ≥ 0,9 ist (τ aus P3). `ambig`-Welten werden aus P3 ausgeschlossen und gezählt; Anzahl je Untertyp berichten. Pflicht: ambig-Anteil je Untertyp ≤ 0,20; andernfalls Generator überarbeiten (Codex) und neu hashen.

**U5-Klassifikatortest, Bestehenskriterium – Vorschlag:** Klassifikator (logistische Regression) auf Rohzählungen ohne Zelleninformation (Gesamtzahl Beobachtungen, Marginalhäufigkeiten) trennt gültige Welten (U1–U4) von U5. Bestanden, wenn AUROC auf getrennten Testseeds ≤ 0,60. Ergebnis (bestanden/nicht, AUROC, Zählwerte) an Ari.

**Umfang:** 400 Episoden je Familie und Seed (PREREG §4); **20 gepaarte Seeds** (Johannes' Entscheid, A2). Holdout also 20 Seeds × 400 Episoden × 6 Familien (U0–U5) = 48 000 Episoden. Seeds eigene Codex-Seeds, disjunkt von den Autor-Seeds (Autor-Seeds werden nicht mitgeteilt).

## Offene Punkte (nicht erfunden)
- Episodenlänge (Anzahl Beobachtungen/Interventionen pro Episode) ist in der Prä-Registrierung nicht festgelegt: Codex wählt einen Wert, dokumentiert ihn und meldet ihn mit dem Hash; Ari prüft Plausibilität vor dem Freeze.
- Konkrete Parameter der drei U5-Untertypen (z. B. Stärke von Z) stehen nur qualitativ in SPA-04b; Codex dokumentiert seine Wahl.
- Alle oben als "Vorschlag" markierten Werte (ambig ≥ 0,9, ambig-Anteil ≤ 0,20, AUROC ≤ 0,60) bedürfen Johannes' Bestätigung. Bis dahin ist der Holdout kein Teil der Prä-Registrierung.

Rückmeldeweg unverändert: Codex/Ari halten Holdoutdatei und Generator; Claude erhält nur SHA-256, Familiengrößen, Schema ohne Beispiele, Zeitpunkt und das Ergebnis des U5-Tests.
