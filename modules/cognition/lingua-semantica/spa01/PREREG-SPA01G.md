# SPA-01G – Grounded Semantic Learning (B6), separat vorab registriert; **nur Vorbereitung, kein Lauf vor Abschluss und Verdikt von SPA-01**

Status: Hypothese. Auch eine simulierte Welt kann Abkürzungen enthalten; sie ist kein Beleg für Weltverständnis.

## Hypothese
HG1: Ein Modell, das Sätze zusätzlich mit beobachtbaren Weltereignissen (Zustand vorher/nachher) koppelt, ordnet Rollen und Negation auf unbekannten Konstruktionen besser zu als dasselbe Modell mit **permutierten** Weltzuständen. HG0: kein Unterschied.

## Arme
B4 (Sprachmerkmale) · B5 (Sprache + Struktur) · **B6** (Sprache + Struktur + Weltzustand) · **B6-Kontrolle** (identische Architektur und Trainingsprozedur; Weltzustände innerhalb der Trainingsmenge zufällig permutiert, sodass Verteilung und Rauschen identisch, Zuordnung zerstört).
Entscheidend ist B6 − B6-Kontrolle. B6 − B5 nur sekundär.

## Simulierte Welt (deterministisch, CPU)
Kleines Raster (z. B. 6×6), Entitäten mit Positionen. Ereignisse (Relationen): MOVE(agens,patiens) (Patiens ändert Position in Richtung weg von Agens), PUSH, PULL, CARRY u. a. mit unterschiedlicher Zustandsänderung; Negation = beobachtbare **Nicht-Änderung** bzw. gegenteiliges Ereignis, nie ein Label-Flag. Der Weltzustand enthält Positionen vorher/nachher, **nicht** Rollenlabels, Satzform oder Sprache.
Generator-Entkopplung: Ereignis wird zuerst simuliert, die sprachlichen Konstruktionen werden danach unabhängig gezogen (Aktiv/Passiv/DE/EN), sodass Weltzustand und Satzform statistisch unabhängig sind (Prüfung: gegenseitige Information Satzform↔Weltzustand ≈ 0, als Kontrolle ausgewiesen).
Gefahren und Kontrollen: (1) Positionsshortcut (Agens immer links) → Randomisierung von Positionen/Richtungen, Kontrolle „nur Welt, kein Text“ ≈ Zufall bei Rollenfrage; (2) Weltzustand verrät Negation trivial → Negationsrate und Änderungsmuster ausbalanciert, Kontrolle; (3) Label-Shuffle; (4) Entitäts-/Szenen-Disjunktheit per assert.

## Metrik und Kriterien (vorab)
Primär: Strukturgenauigkeit auf probe und comp (wie SPA-01), B6 vs B6-Kontrolle gepaart. Qualifikation: B6 − B6-Kontrolle ≥ +0,05, KI-Untergrenze > 0, ≥ 7 Seeds; zusätzlich B6 ≥ B5 (kein Nachteil). Sonst: kein Beleg für Nutzen des Groundings. Keine Schwellensenkung nach Einsicht.
Start nur nach: SPA-01-Verdikt, Codex-Unabhängigkeitsprüfung der Welt-Entkopplung (soweit Mailbox verfügbar) und eigener Vorprüfung der Kontrollen (1)–(2).
