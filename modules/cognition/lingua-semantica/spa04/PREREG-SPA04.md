# SPA-04 – Entscheider mit explizitem NO_RELATION / UNIDENTIFIABLE (Prä-Registrierung vor Code und Lauf)

Bezug: SPA-03 (`f7711f2`) verfehlte D3 (Abstain 0,655) und D4 (31 % „NEW“ auf Zufallsdaten, fast nur die Vier-Zellen-Tabelle). Dieses Experiment ändert **nur den Entscheider**; Welt, Rauschen, Likelihood, Interventionswahl (EIG), Budget 18 (12 passiv + 6 Intervention) und Bestätigung (6 Abfragen, ≤ 1 Fehler) bleiben wie in SPA-03. CPU, 7 Seeds (1–7), keine Kosten, kein Gedächtnis (D5 ausgeklammert). Python 3.10-kompatibel, deterministisch (crc32-Seeds). Nicht unabhängig durch Codex verifiziert.

## Entscheidungsregel (fest)
Zellzähler je Zelle aus passiven Zuständen, Einzel-`do`-Ergebnissen und „zulässig“-Antworten gemeinsamer `do`.
1. **NO_RELATION**, wenn alle vier Zellen ≥ 2 direkt beobachtet wurden (keine Beschränkung belegt).
2. sonst, wenn **keine** Variable manipulierbar ist: **UNIDENTIFIABLE** (Abwesenheit einer Zelle unter rein passiver Beobachtung beweist keine Unmöglichkeit; keine Tabellenbehauptung).
3. sonst bei Posterior-Maximum ≥ 0,90: KNOWN/NEW (Bestätigung wie SPA-03; Fehlschlag → UNKNOWN).
4. sonst **UNKNOWN** (mehr Evidenz nötig).
Stopp: Posterior-Maximum ≥ 0,95 oder Regel 1 erfüllt (frühestens nach 6 Beobachtungen).

## Episoden
24 je Seed; Kategorien (i) bekannte Operation 25 %, (ii) unbekannte, identifizierbar (≥ 1 manipulierbare Variable) 40 %, (iii) nicht identifizierbar (keine Manipulation, pP = 0,03) 20 %, (iv) echte NO_RELATION (wahre Tabelle = alle vier Zellen, Randverteilungen U[0,1;0,9]) 15 %. Nullmodell: strukturlose Zufallsantworten. Agenten: E_active (neuer Entscheider, EIG), E_passive, E_random, **D_old** (SPA-03-Entscheider auf denselben Episoden), SYM, E_null.

## Kriterien (fest, nicht nachträglich änderbar)
Korrekter Zustand: (i)/(ii) KNOWN/NEW mit richtiger Tabelle; (iii) UNIDENTIFIABLE oder UNKNOWN; (iv) NO_RELATION.
- F1: E_active Anteil korrekter Zustände ≥ 0,80 und ≥ D_old + 0,10 (Cluster-Bootstrap-KI über Seeds > 0).
- F2: falsche positive Behauptungen (NEW/KNOWN mit falscher Tabelle, oder NEW/KNOWN in (iii)/(iv)) ≤ 0,05 aller Episoden.
- F3: Nullmodell: NEW/KNOWN-Rate ≤ 0,10 (NO_RELATION als Ausgabe ist zulässig).
- F4: (iii) korrekt ≥ 0,80.
- F5: (iv) NO_RELATION ≥ 0,70.
- F6: Entdeckungsrate (ii) ≥ 0,65 (SPA-03: 0,704; Leistungsverlust > 0,05 gilt als verfehlt).
Gesamturteil `QUALIFIED_SYNTHETIC` nur bei F1–F6; sonst HOLD. Grenzen: Hypothesenraum und Rauschmodell vorgegeben, zwei binäre Merkmale, Manipulierbarkeit dem Agenten bekannt; „NO_RELATION“ ist hier ein Zählkriterium (≥ 2 je Zelle), kein statistischer Äquivalenztest – ein echter Äquivalenztest (vorab Relevanzgrenze) bleibt offen.
