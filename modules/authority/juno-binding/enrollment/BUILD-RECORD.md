# Enrollment juno-read-2026-12 — Build-Aufzeichnung (nur öffentliche Daten)

Eingabe: `juno-read-2026-12.public.json` (Public Key von Juno, Ed25519, aus dessen Nachricht vom 19.12.2026 übernommen, **Abgleich bestätigt (19.12.2026): Junos lokale `fingerprint`-Ausgabe stimmt mit base64 und SHA-256 unten überein; kein Diktatfehler**).
Roher öffentlicher Schlüssel (base64): `c/IEy+eBM+Wpmeunz1sczHAGDxjTJJ+0DzdgeAyGCrY=` · SHA-256 roh: `60e7e0fd71fbe26002312cf694ebaa2a327cd7d61bb4a8f8259814855075ac1b`.
Gültigkeit: `not_before` 1797638400 (2026-12-19 00:00Z) bis `not_after` 1805414400 (2027-03-19) = 90 Tage.

Build (reproduzierbar, zweimal identisch):
`python3 -I deploy/build_juno_access_bundle.py enrollment/juno-read-2026-12.public.json <out> --not-before 1797638400 --not-after 1805414400`

| Stand | Bundle-SHA-256 | Status |
|---|---|---|
| Repo `cff2a51` + Enrollment-Eingabe | `a6c045fdd0b92b26761f5168d0bca259c076ecbf27dd83ee07bb7832be28fb06` (65 076 B) | **VORLÄUFIG, nicht zur Passkey-Bestätigung freigegeben.** Ändert sich, sobald Codex etwas an den gebündelten Dateien beanstandet. Nicht eingereicht. |
