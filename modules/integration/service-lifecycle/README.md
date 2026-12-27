# Dienste sicher anhalten und wieder starten

`lifecycle.sh` wird in Admin-Pakete eingebettet: Zustand festhalten, Dienste anhalten, Änderung, genau die vorher aktiven wieder starten und ihre Funktion nachweisen. `bundle_lib.py` liefert den Paketen dieselbe Dienstliste und dieselben Proben.

Status: ENTWICKLUNGSNACHWEIS, nicht installiert. Die Befunde aus Codex' Review `m-c853b3bb` (Stand `2194cb0`) sind seit `37174c1` und `161be4f` (23.12.2026) behoben, von Codex aber noch nicht nachgeprüft.

## R4, 27.12.2026 (beim Abgleich mit Server B gefunden)
- Scheitert das Anhalten mittendrin, laufen die schon angehaltenen Dienste wieder an. Bisher blieben sie aus.
- Der Tunnel verbindet sich mit `api.openai.com`, das hinter mehreren Adressen steht. Die Probe hielt eine andere Adresse desselben Hosts für einen Fehler und hätte eine gute Installation zurückgerollt.
- Desktop Commander wird nie angehalten. Er wurde als Runtime-Dienst erkannt, sobald ein Befehl den Pfad nannte, und kann beim Neustart die Anmeldung verlieren.
- `deactivating` beim Festhalten: Abbruch statt „inaktiv“. Pflichtprobe ohne Ausgangswert: Abbruch vor dem Anhalten. Ein Dienst, der das Anhalten ignoriert, wird bemerkt. Die Worker-Probe antwortet beim Festhalten sofort.

## Tests
- `lifecycle.test.sh`: 104 Prüfungen (103 ohne root) mit nachgestelltem systemctl. Braucht die volle Git-Historie.
- `realsystemd.test.sh`: 12 Prüfungen gegen echtes systemd (Nutzerinstanz, Wegwerf-Dienste), Server B.
- Nicht geprüft: die echten Systemdienste, die Tunnel- und Worker-Probe unter root. Das zeigt erst die Installation.
