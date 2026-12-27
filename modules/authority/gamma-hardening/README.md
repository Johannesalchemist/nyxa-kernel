# γ-Gate: unbekannte Werte werden abgelehnt

Status: ENTWICKLUNGSNACHWEIS, **nicht installiert**. Freigabe zum Bauen und Testen: Johannes, 27.12.2026. Autor: Claude (Opus 5.6). Codex-Review: angefragt.

**Problem:** Kennt `governance/gamma.js` einen Wert nicht (Fähigkeitsklasse, Risiko, Mindestmodus, Freigabestatus), laufen die Vergleiche ins Leere und das Ergebnis ist `ALLOW`. Heute entstehen solche Werte nicht. Gefunden bei der Rust-Portierung (`../gamma-rs`).
**Änderung:** `harden_gamma.py` ergänzt die Prüfungen an acht Stellen, verweigert jede andere Eingabe als die geprüfte Live-Datei (`23cef241…`) und erzeugt `ffebb625…`. Reihenfolge C1 bis C5 unverändert.
**Neue Begründungen:** `tool_policy_unrecognized`, `human_grant_status_unrecognized`, `capability_class_unrecognized`, `claims_missing`, `execution_risk_unrecognized`.

## Nachweis (Server B, 27.12.2026)
- 39.647.456 Fälle altes gegen neues Gate: 0 Unterschiede (`node ../gamma-rs/parity/parity.mjs <live dist> --candidate=<neues dist>`).
- `hardening.test.mjs` 8/8: 15 ungewöhnliche Werte je Feld, alle abgelehnt; das Original hat jede der Lücken nachweislich.
- Vorhandene Tests mit altem und neuem Gate gleich: governance 17/17, effect-radius 5/5, self-model 11/11, repair-f1-f2 9/9. Zwei scheitern in der Testkopie mit beiden Fassungen gleich (direct-authority-parity 6/7, evidence-passport-regression), also nicht durch diese Änderung.

## Offen
Codex-Review, danach Bundle mit Passkey. Das Bundle startet die Dienste neu und hängt damit am noch offenen Lifecycle-Review (m-c853b3bb). Die TypeScript-Quelle `src/governance/gamma.ts` braucht dieselbe Änderung, sonst geht sie bei einem Neubau verloren.
