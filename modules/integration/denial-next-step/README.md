# Ablehnung mit nächstem Schritt

Verantwortlich: Johannes Süss. Erzeugt von Claude (Opus 5.6), 01.01.2027, Europe/Berlin, Auftrag im Gespräch ("kannst du das umsetzen?").
Status: ENTWICKLUNGSNACHWEIS, **nicht installiert**, unabhängige Prüfung offen. Basis: 8baf479.

## Problem
Ari beendet die Arbeit nach einer Ablehnung, statt den erlaubten anderen Weg zu nehmen. Regeln im Prompt sind Bitten.
ChatGPT ist von außen nicht anstoßbar (`../agent-mailbox/INBOX-ALERT-DESIGN.md`). Ein n8n-Workflow kann ihr deshalb nichts zurückgeben. Sicher erreicht sie nur die Antwort von NYXA selbst.
`governance/guidance.js` nennt schon Schritte, aber nur nach Gamma und am Execution Gate, und nennt kein Werkzeug.

## Inhalt
- `nextStep.js` (Ziel: `dist/governance/nextStep.js`): ergänzt jede Fehlerantwort um `next_step`. Ab der dritten gleichen Ablehnung in 30 Minuten: Johannes fragen, mit Link. Bei Schutzgrenzen nie ein anderer Weg und kein Link.
- `server_patch.py`: ein Import und zwei Zeilen in `toolJsonResult`. Eingangs-Hash fest.
- `openDenials.mjs`: Wächter-Kern. Findet Ablehnungen, auf die nach 30 Minuten nichts folgte. Nur Logik, **noch nicht angeschlossen**.
- Test: `node --test denialNextStep.test.mjs` (braucht ein lesbares Runtime-`dist`).

## Grenzen
- Keine Entscheidung ändert sich, es wird nichts freigegeben oder verschickt.
- Der Hinweis zwingt Ari nicht. Ob sie ihm folgt, muss ein Vorher-Nachher-Vergleich zeigen.
- Ablehnungen, die ChatGPT selbst ausspricht, sieht NYXA nicht.
- Der Zähler lebt im Prozess und beginnt nach einem Neustart neu.
- Der Wächter erkennt nur Folgeaufrufe am selben Ziel. Ein geglückter anderer Weg erscheint weiter als offen.

## Vor der Installation
1. Unabhängige Prüfung durch Codex.
2. Neustart der Runtime-Dienste: `service-lifecycle` in der geprüften Fassung, dann Paket und Passkey.
3. Wächter: braucht Lesezugang zum Audit von `data-tunnel-v2` (nur `nyxamcp`) und einen Meldeweg an Johannes.
