# Dienste sicher anhalten und wieder starten

`lifecycle.sh` wird in Admin-Pakete eingebettet: Zustand festhalten, Dienste anhalten, Änderung, genau die vorher aktiven wieder starten und ihre Funktion nachweisen. `bundle_lib.py` liefert den Paketen dieselbe Dienstliste und dieselben Proben.

Status: ENTWICKLUNGSNACHWEIS, nicht installiert. Codex-Review `m-cbfe6b7f` zu R4 (Commit `9cc6e5a`): REVIEW_COMPLETED, Einsatz auf Server B **Nein**. Die Befunde sind in R5 behoben und von Codex bestätigt (`m-e8a0c35e`). Neuer schwerer Befund dort: Die automatische Rücknahme prüfte nicht auf unbekannte Dienste. In R6 behoben (Prüfung vor dem Stoppen und danach), von Codex noch nicht nachgeprüft.

## R5, 27.12.2026 (Befunde aus `m-cbfe6b7f`)
- Jeder Eintrag der Dienstliste wird beim Schreiben geprüft, die Anzahl danach verglichen.
- Erster Halt, Wiederholung und Rücknahme nutzen denselben Code: Er hält jeden gelisteten laufenden Dienst an und weist den Stillstand nach. Kennt die offene Transaktion einen Dienst nicht, wird abgelehnt.
- Fehlt eine Pflichtprobe, ist sie nicht ausführbar oder scheitert sie, bricht der Vorgang vor dem Anhalten ab.
- Tunnel: Es zählen nur Verbindungen zum benannten Host. Andere Verbindungen des Dienstes beweisen nichts.
- Proben werden nur unter der Sperre und atomar ersetzt. Können Dienste nach einem gescheiterten Halt noch aus sein, endet das Paket mit Code 8.

## R4, 27.12.2026 (beim Abgleich mit Server B gefunden)
- Scheitert das Anhalten mittendrin, laufen die schon angehaltenen Dienste wieder an. Bisher blieben sie aus.
- Der Tunnel verbindet sich mit `api.openai.com`, das hinter mehreren Adressen steht. Die Probe hielt eine andere Adresse desselben Hosts für einen Fehler und hätte eine gute Installation zurückgerollt.
- Desktop Commander wird nie angehalten. Er wurde als Runtime-Dienst erkannt, sobald ein Befehl den Pfad nannte, und kann beim Neustart die Anmeldung verlieren.
- `deactivating` beim Festhalten: Abbruch statt „inaktiv“. Pflichtprobe ohne Ausgangswert: Abbruch vor dem Anhalten. Ein Dienst, der das Anhalten ignoriert, wird bemerkt. Die Worker-Probe antwortet beim Festhalten sofort.

## Tests
- `lifecycle.test.sh`: 111 Prüfungen (110 ohne root) mit nachgestelltem systemctl. Braucht die volle Git-Historie.
- `realsystemd.test.sh`: 12 Prüfungen gegen echtes systemd (Nutzerinstanz, Wegwerf-Dienste), Server B.
- Nicht geprüft: die echten Systemdienste, die Tunnel- und Worker-Probe unter root. Das zeigt erst die Installation.
