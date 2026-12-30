# γ-Gate: unbekannte Werte werden abgelehnt

Status: ENTWICKLUNGSNACHWEIS, **nicht installiert**. Freigabe zum Bauen und Testen: Johannes, 27.12.2026. Autor: Claude (Opus 5.6).

**Problem:** Kennt `governance/gamma.js` einen Wert nicht, laufen Vergleiche ins Leere und das Ergebnis kann `ALLOW` sein. Der Server prüft Vorschläge vorher mit einem strengen Schema und setzt die übrigen Werte selbst; ein ausnutzbarer Weg ist nicht bekannt. Gefunden bei der Rust-Portierung (`../gamma-rs`).
**Änderung:** `harden_gamma.py` verweigert jede andere Eingabe als die geprüfte Live-Datei (`23cef241…`) und erzeugt `4ff62ec3…`. Die Reihenfolge C1 bis C5 bleibt.
- Unbekannte Klasse, Risiko, Mindestmodus, Freigabestatus, Ziel oder Beleg: `DENY`.
- Vertrauenssignale (`allowedInV01`, `mandateAuthorized`, `backendDegraded`, `effectRadiusUnknown`) zählen nur als echte Booleans, sonst gilt die strengere Seite.
- Belegzeit: nur echte UTC-Kalenderzeiten, Uhr nur als Zahl. Auflösung 1 ms wie bisher.

**Neue Begründungen:** `target_unrecognized`, `tool_policy_unrecognized`, `human_grant_status_unrecognized`, `capability_class_unrecognized`, `claims_missing`, `claim_unrecognized_<n>`, `execution_risk_unrecognized`. Das Audit ordnet nach dem Ergebnis zu, `deriveGuidance` hat für unbekannte Begründungen einen Zweig ohne Ausführung.

## Nachweis (Server B, 27.12.2026)
- 39.647.456 Fälle altes gegen neues Gate: 0 Unterschiede (`node ../gamma-rs/parity/parity.mjs <live dist> --candidate=<neues dist>`).
- `hardening.test.mjs` 12/12.
- Vorhandene Tests mit altem und neuem Gate gleich: governance 17/17, effect-radius 5/5, self-model 11/11, repair-f1-f2 9/9, instinct-adversarial 7/7. In der Testkopie scheitern mit beiden Fassungen gleich: direct-authority-parity (6/7), evidence-passport-regression (0/1). Ursache nicht untersucht.

## Codex-Reviews
1. `m-c7841420…`: REVIEW_INCOMPLETE (Dateien fehlten). Kalendertage, Booleans, Belege und Ziel bestätigt und behoben.
2. `m-ec3749cb…`: REVIEW_COMPLETED mit vollständigem Text. Uhr als Text behoben, 1 ms Auflösung festgelegt.
3. `m-61ac1390…`: REVIEW_INCOMPLETE, die echte Datei fehlte.
4. `m-dbaf655e…` (Commit `9cc6e5a`): REVIEW_COMPLETED. **Gate:** beide Prüfsummen nachvollzogen, kein blockierender Befund. **Paket:** Nein, vier Befunde (Sicherung bei gleichzeitigen Läufen, Verknüpfungen statt Dateien, ungeprüftes Arbeitsverzeichnis und Verhaltensprobe, falsche Erfolgsmeldung bei der Rücknahme). Alle behoben und mit Tests belegt, von Codex noch nicht nachgeprüft.
5. `m-e8a0c35e…` (Commit `96cbbbb`): REVIEW_COMPLETED. Die vier Befunde aus Nr. 4 sind geschlossen. **Nein** wegen zweier neuer: Die Verhaltensprobe übersah einen Fehlercode von Node (mittel), und die automatische Rücknahme konnte unter einem unbekannten Dienst arbeiten (schwer, in `service-lifecycle`). Beide behoben mit Tests, von Codex noch nicht nachgeprüft.

6. `m-9afa4e91…`, `m-153c937a…` (Commits `e6af42e`, `019b610`): **GO** für Gate-Paket und Lifecycle.
**Trotz GO nicht vorgelegt (30.12.2026):** Beim Abgleich mit den laufenden Diensten fand Claude zwei Fehler im Lifecycle, die weder Codex noch die Tests zeigten. `nyxa-claude-mcp-bridge-bound` läuft mit ausgeschaltetem Autostart und wäre gestoppt, aber nicht wieder gestartet worden. Und die Funktionsprobe fragte 127.0.0.1, beide Bridges lauschen nur auf der Tailscale-Adresse. Beide behoben; zusätzlich muss jede Probe jetzt VOR dem Stoppen am laufenden Dienst bestehen. Neue Prüfung durch Codex offen.

## Installationspaket (vorbereitet, nicht installiert)
`build_gamma_hardening_bundle.py <out.sh>` erzeugt das Admin-Paket. Es enthält nur `harden_gamma.py`, patcht die Live-Datei und nimmt ausschließlich das geprüfte Ergebnis an. Vorher und nachher laufen 13 Verhaltensproben, bei Fehlern kommt das alte Gate byte-genau zurück. Sandbox-Test: `bundle.test.sh <Live-Runtime>` 28/28 auf Server B.

## Offen
1. Codex prüft die Korrekturen an Paket und Lifecycle R5 mit neuem Projektstand. 2. Danach Passkey von Johannes.
- Die TypeScript-Datei `governed-dev:/src/governance/gamma.ts` ist **nicht** die Quelle des Live-Gates: Sie enthält zusätzlich Evidence-Passports. Ein Neubau aus ihr ergäbe ein anderes Gate. Die Härtung gehört dort gesondert eingebaut, wenn dieser Stand live gehen soll.
- `dist/governance/` gehört dem Dienstnutzer `nyxamcp`, die Datei `gamma.js` root. Die drei Dienste mit Gate laufen mit `ProtectSystem=strict` und haben dort kein Schreibrecht (geprüft 27.12.2026); das Verzeichnis allein wäre kein Schutz.
