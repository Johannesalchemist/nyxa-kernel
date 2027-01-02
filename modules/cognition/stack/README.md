# Thinking 2.0: gemeinsame Schicht mit Ausschaltern

Verantwortlich: Johannes Süss (Auftrag im Gespräch, 01.01.2027). Erzeugt von Claude (Opus 5.6), Europe/Berlin. Basis 8baf479.
Status: SIMULATION, vom Autor getestet (20 Tests), unabhängige Prüfung der letzten Änderung offen, **nicht im laufenden System**.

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

## Schutz vor dem Schattenbetrieb (02.01.2027, Befunde aus Codex m-0d4be9fdff57f449847e3ebf80d1ac5a)
Ersetzt die Aussage im Abschnitt davor: Die Prüfsumme liegt jetzt getrennt vom Zustand (`checkpoint.mjs`).
- **Speichern:** `checkpoint()` prüft streng, ob der Zustand verlustfrei als JSON speicherbar ist. Werte wie `undefined`, `NaN`, `Map` oder `Date` werden abgelehnt, nicht umgewandelt. Nach einer abgelehnten Speicherung lädt die nächste Sitzung nichts, statt still einen älteren Stand zu nehmen.
- **Prüfsumme:** entsteht beim Speichern, mit laufender Nummer, in einem eigenen Ablageort. Derselbe Ordner für beides wird abgelehnt. Ein älterer Stand wird erkannt.
- **Laden:** neues Objekt aus den geprüften Bytes. Was nach dem letzten Speichern kam, ist verloren, das meldet `restored_older`.
- **Lernen:** Mit dem Schalter cooperation zählt ein Erfolg nur nach abgeschlossener, unabhängiger, bestandener Prüfung genau dieser Wahl, und nur einmal. Ohne Prüfung wird nichts gelernt (`held`).
- **Abgelehnte Stände** bleiben als Beleg im Arbeitsspeicher, höchstens 20, getrennt von Abruf und Lernen.

Vom Autor getestet (15 Tests). Simulation mit Startzahl 50000 ergibt dieselbe Datei wie `result-20270101-r2.json`.
Offen: Wer beide Ablageorte beschreiben kann, kann auch beide austauschen. Dafür braucht es getrennte Konten. Die Schrittnummer steht nicht im gespeicherten Zustand, nach einem echten Neustart würden sich Kennungen wiederholen. `caseStatus` prüft nicht, ob eine Prüfung wirklich zu diesem Auftrag gehört. Ein selbst beobachteter Fehlschlag wird weiter ohne Prüfung gelernt. Die Belege überleben keinen Neustart.

## Prüfung an Auftrag und Wahl gebunden (02.01.2027, Befunde aus Codex m-e7f44fa279c32793500a20948e53d055)
Ersetzt im Abschnitt davor: Lernen, Schrittnummer, selbst beobachteter Fehlschlag.
- **Bindung:** Jede Wahl bekommt eine eigene Kennung `ref`. Auftrag und Prüfung müssen sie als `correlation_id` tragen. Der Auftragstext muss genau `orderBody(wahl)` sein. Der Prüfer nennt im Ergebnis Kennung, Thema, Lösung und Ausgang: `{"ref", "topic", "option", "outcome": "worked" oder "failed", "findings": [...]}`. Der Stapel behält eine eigene Kopie der Wahl. Veränderte, fremde, verbrauchte oder aus einer früheren Sitzung stammende Wahlen werden nicht gelernt.
- **Fehlschläge:** Auch ein Fehlschlag wird nur gelernt, wenn eine unabhängige Prüfung ausdrücklich "failed" sagt. Ein Befund "blocker" allein sagt nichts über die Lösung und lehrt nichts. Widersprechen sich Agent und Prüfer bei einem Erfolg, wird nichts gelernt.
- **Frist:** Die nächste Wahl nimmt jede ungenutzte Freigabe zurück. Dann muss neu geprüft werden.
- **Schrittnummer** steht im gespeicherten Zustand (Schema v2, ältere Stände werden abgelehnt).
- **Nach abgelehntem Laden** speichert der Stapel nichts mehr, bis jemand `recover()` aufruft. So wird kein Beleg überschrieben.

Vom Autor getestet (20 Tests). Lauf 3 (`result-20270102-r3.json`, Startzahl 50000), "alles zusammen": Erfolg 0,488 statt 0,513, wiederholte Fehler 0,292 statt 0,263, falsch "fertig" 0,029 statt 0,027. Das ist der Preis der strengeren Regel: In der Simulation übersieht der Prüfer 20 % der Fehlschläge, die lernt der Stapel nicht mehr. Die Reihenfolge der Module bleibt gleich: rehydration, cooperation, continuity und strategy tragen, loop und regeneration nicht messbar.
Offen: Die Kennung schützt gegen Verwechslung, nicht gegen einen Prüfer, der falsch urteilt. Mailbox-Nachrichten werden über ihre Ereigniskette geprüft, der Text der ersten Nachricht wird hier nicht neu gehasht. Getrennte Konten für Zustand und Prüfsumme fehlen weiter. Ordner werden nicht synchronisiert (Stromausfall), Belege sind nach Anzahl begrenzt, nicht nach Größe. Höchstens 200 offene Wahlen, die älteste fällt heraus.

Codex m-8246a5edf88fef635b36fc6132af8f37 gab dem ersten Stand (e364624) NO-GO mit drei Befunden HIGH: Freigaben überlebten die nächste Wahl, der Auftragsinhalt war nicht gebunden, ein Verfahrensmangel galt als Fehlschlag der Lösung. Die Punkte darüber beschreiben den Stand danach. Die Simulation ergibt dabei dieselbe Datei wie Lauf 3.
