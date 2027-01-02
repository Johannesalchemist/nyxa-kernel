# Thinking 2.0: gemeinsame Schicht mit Ausschaltern

Verantwortlich: Johannes Süss (Auftrag im Gespräch, 01.01.2027). Erzeugt von Claude (Opus 5.6), Europe/Berlin. Basis 8baf479.
Status: SIMULATION, vom Autor getestet (9 Tests), unabhängige Prüfung offen, **nicht im laufenden System**.

`stack.mjs` verbindet sechs vorhandene Module unverändert, jedes hinter einem Schalter: rehydration, continuity, strategy, loop, regeneration, cooperation. Ohne Angabe ist alles aus.
"rehydration" heißt hier: gespeicherten Zustand in eine neue Sitzung laden, nur wenn der ganze Zustand zu seiner Prüfsumme passt und die Hashkette des Protokolls stimmt. Das Werkzeug `nyxa_rehydrate` ist etwas anderes und nicht angeschlossen.
`simulate.mjs <n> <datei> [startzahl]`: vier Situationen, 14 Schalterstellungen, 120 Schritte.

## Ergebnis (100 Durchgänge je Zelle, gepaart, 95-%-Intervall)
Lauf 1 (`result-20270101.json`, Startzahl 1000): Regeneration schadet in allen Situationen (ohne sie +0,06 bis +0,07 Erfolg). Ursache: Der Auslöser dämpfte auch eine gute Lösung nach einem einzelnen Fehlschlag.
Korrektur in `stack.mjs`: nur dämpfen, wenn die letzten vier Versuche alle fehlschlugen. Modul unverändert.
Lauf 2 (`result-20270101-r2.json`, neue Startzahl 50000), Situation "alles zusammen":

| Schalter | Erfolg | wiederholte Fehler | falsch "fertig" |
|---|---|---|---|
| nichts | 0,175 | 0,627 | 0,254 |
| alles | 0,513 | 0,263 | 0,027 |
| ohne rehydration | 0,244 | 0,550 | 0,044 |
| ohne cooperation | 0,338 | 0,459 | 0,202 |
| ohne strategy | 0,387 | 0,402 | 0,035 |
| ohne continuity | 0,419 | 0,353 | 0,034 |
| ohne regeneration | 0,510 | 0,266 | 0,027 |
| ohne loop | 0,515 | 0,264 | 0,026 |

Loop: kein messbarer Beitrag. Regeneration nach der Korrektur: höchstens 0,002, praktisch null.

## Grenzen
- Die Welt ist erfunden: fünf Lösungen, vier Themen, Gewohnheit dreifach gewichtet, 10 % Rauschen, 30 % unbemerkte Fehler, Prüfer findet 80 %. Andere Annahmen können die Reihenfolge ändern.
- Gemessen ist das Zusammenspiel der Module, nicht ein Nutzen für Ari oder Claude.
- Der Loop wirkt hier nur über `restart` und das Abrufbudget. In echten Aufgaben kann er mehr oder weniger leisten.

## Vorschlag
In den Schattenbetrieb mit echten Ereignissen: rehydration, cooperation, strategy, continuity. Loop und regeneration bleiben ausgeschaltet.

## Berichtigung 02.01.2027
Bis 88f7e63 prüfte das Laden nur das Loop-Protokoll. Veränderte Erinnerungen wurden ohne Meldung übernommen (gefunden von Claude im regelmäßigen Lauf). Jetzt deckt eine Prüfsumme den ganzen Zustand ab. Sie erkennt Schäden, aber niemanden, der auch die Prüfsumme ersetzen kann: Vor dem Schattenbetrieb muss sie getrennt vom Zustand liegen.
