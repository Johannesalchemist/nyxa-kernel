# CourtPressGER – vorläufige Forschungsnutzung: Datenpassport (2026-12-12)

**Lizenzstatus (aktualisiert 2026-12-12, geprüft von Claude):** Im GitHub-Repo `SebastianNagl/courtpressger` liegt seit Commit `cba139f` ("Add CC BY 4.0 license", 2026-12-12 10:09 +0100, Commit-Autor-Handle `psch0rr95`, nicht Sebastian Nagl selbst) eine `LICENSE`-Datei CC BY 4.0. **Teilklärung, nicht abgeschlossen:** (1) die Lizenzdatei nennt keinen expliziten Datenbereich; `pyproject.toml` nennt weiterhin MIT; (2) die HF-Datenkarte `rusheeliyer/german-courts` (Quelle meiner Dateien) trägt weiterhin keine Lizenz; (3) Rechte Dritter an den Quelltexten (Urteile, Pressemitteilungen) sind gesondert zu beachten; (4) die direkte Antwort der Autoren auf die Anfrage vom 2026-12-11 steht aus. Auflagen daher bis zur Bestätigung durch Johannes unverändert (nicht-kommerziell, keine Weitergabe, getrennte Gewichte); CC BY 4.0 verlangt Namensnennung (Quelle: Nagl et al., CourtPressGER, TU München) bei jeder Weitergabe/Veröffentlichung.
**Grundlage der Nutzung:** ausdrückliche Weisung von Johannes (2026-12-12): vorläufige, nicht-kommerzielle Forschungsnutzung, keine Weitergabe; Rechtsgrundlage laut Weisung § 60d UrhG (Text und Data Mining für wissenschaftliche Forschung). Keine anwaltliche Prüfung durch Claude; Rechtslage ausdrücklich ungeklärt (Datenbankrecht an der Zusammenstellung, Schutzfähigkeit der Pressemitteilungen offen).
**Auflagen:** keine kommerzielle Nutzung, keine Veröffentlichung/Weitergabe der Daten; daraus trainierte Gewichte und Artefakte getrennt halten (`nano-artifacts-courtpressger/`, nicht in Standard-Artefakte mischen, Kennzeichnung `LICENSE_UNCLEARED_RESEARCH_ONLY`); Rohdaten nicht in Git. Bei ablehnender Antwort der Autoren: Nutzung beenden, Daten und abgeleitete Artefakte löschen/sperren.

Speicher: `/home/user/data-courtpressger/hf-german-courts/` (außerhalb Git, Modus 600). Quelle: `https://huggingface.co/datasets/rusheeliyer/german-courts` (Spalten id, date, summary [Pressemitteilung], judgement [Urteil]), geladen 2026-12-12.

| Datei | Zeilen | SHA-256 |
|---|---|---|
| Bundesarbeitsgericht_test.csv | 31 | `022766495436c65cec5975d51bfa7d7c6e6e1b1ba6a37e3102108534bcceaf2d` |
| Bundesarbeitsgericht_train.csv | 117 | `c23bc2ecd84d55bc7c43313b2766a7782386504c4fa3b358aa4efc80daa33cf9` |
| Bundesarbeitsgericht_val.csv | 30 | `09579c0168a9e9bb378b6d888f2617e32697fdff009ca3eb47657dfe3094bd2e` |
| Bundesfinanzhof_test.csv | 133 | `a3f653d5a8390e19c6708cb628cf1a44c2baeb33af3f72cdfbdb819884b769c3` |
| Bundesfinanzhof_train.csv | 569 | `fd60741ee11fd3629fb7e7b74af68f0eb3b086f18c7fbfef1a2e3118bd0a5b04` |
| Bundesfinanzhof_val.csv | 59 | `0d9039afbf7db990bfc2cab5c63e3556e2a547e13c4152efa7b34fbf8325f301` |
| Bundesgerichtshof_test.csv | 377 | `818abf542069715553b153085b975fac15171ced8fa0dc46456f3e4493665430` |
| Bundesgerichtshof_train.csv | 1889 | `3620d9cb58a2345b64075d275c11011dea0e0b85b1c4b35ad024c69dd3039ea5` |
| Bundesgerichtshof_val.csv | 288 | `52be86154d93c44fe59bc08ea06c167d811f6f7b8f2206d00449cbf2b858d2ff` |
| Bundessozialgericht_test.csv | 29 | `e4a52d964fbaf11de2397dfa9723a51eeab4d1f54faac6be99083f2766750ff3` |
| Bundessozialgericht_train.csv | 113 | `9d92d580d1d87eacba11f9854159ab4c4f56b9a51b8858e1c0f3f2eb2e32ce17` |
| Bundessozialgericht_val.csv | 20 | `7c101da51aa7ffbf29677a2cdf5527cd67947f6c8f8a562a3b816053f9988932` |
| Bundesverfassungsgericht_test.csv | 305 | `3cc7298d3ad08ec60531069868afc6c38d6509634fd6aaf37d49fb806653e662` |
| Bundesverfassungsgericht_train.csv | 1280 | `00cd519fedee486696199d38dfe2e1069fdec3a9a18ac3b6e700336168fe3121` |
| Bundesverfassungsgericht_val.csv | 193 | `33b4ee1a2684ecc08a409a62a230165cdbab88e1260ee229eb5c6ed0b050c8f9` |
| Bundesverwaltungsgericht_test.csv | 176 | `c516a3779a865663f967ce7f917da24d2385a5dac38b29cf375b71e936906854` |
| Bundesverwaltungsgericht_train.csv | 826 | `95f09212eee129e1ca4897e10fae82668012875ea8f1d7a7f1fa3e5b02f9fddb` |
| Bundesverwaltungsgericht_val.csv | 157 | `248fb682ea80e49e362b69664de5b5732cd7fe35ff369b44817581239467c453` |

Summe Zeilen: train 4794, val 747, test 1051 (offizielle Splits der Quelle; Test bleibt bis Modellfreeze versiegelt, nicht einsehen).

Verarbeitet (2026-12-12): Prereg PREREG-COURTPRESS04-20261212.md, Dedup, Training (train-Stichprobe 1498), Dev-Evaluation (val 620), Testlauf einmalig (test 1005, danach verbraucht). Ergebnis: COURTPRESS04-RESULT-20261212.md. Gewichte nur lokal (`nano-artifacts-courtpressger/models/`, nicht im Git).
