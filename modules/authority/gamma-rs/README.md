# γ-Gate in Rust mit Paritätsbeweis

Status: ENTWICKLUNGSNACHWEIS, **nicht installiert**, kein Codex-Review. Auftrag: Johannes, 27.12.2026. Methode: Vorschlag von Juno (Übergabe-Ordner, 27.12.2026).
Autor: Claude (Opus 5.6), 27.12.2026, Europe/Berlin.

## Ergebnis
| Prüfstein | Wert |
|---|---|
| Original | `governance/gamma.js` live auf Server B, sha256 `23cef241…` |
| Rust-Gate | `nyxa_gamma.wasm`, 32 KB, sha256 `6fdbc2e8…`, zweimal gebaut und byte-gleich, keine Importe |
| Vergleich auf Server B, Node 22.23.3 | **39.647.456 Fälle, 0 Unterschiede** in Ergebnis, Domäne und Begründung |
| Abdeckung | alle 22 möglichen Entscheidungen erreicht, alle Kombinationen der endlichen Zustände |
| Test des Tests | 22 absichtliche Fehler eingebaut, alle 22 entdeckt (Schnelllauf) |

Vollständig aufgezählt sind die endlichen Zustände, mit Vertretern je Klasse für Ziele, Quellen und Radius. Bei Texten ist das eine sehr dichte Stichprobe, kein mathematischer Beweis:
jede UTF-16-Einheit an mehreren Stellen, alle Folgen feindlicher Pfadteile bis Länge 4, jeder Tag von Jahr 0 bis 9999 mit Grenzen auf die Millisekunde.

## Kosten (Server B, Nanosekunden je Entscheidung)
| Fall | Original | Rust aus Node |
|---|---|---|
| typische Mailbox-Nachricht | 839 | 892 |
| Dateipfad, 3 Belege | 1.591 | 1.365 |
| geschützter Pfad, abgelehnt | 980 | 789 |
| 50 Belege mit langen Quellen | 1.734 | 9.000 |

Speicher: Rust braucht zusätzlich rund 1,2 MB. Das Kriterium "nur schneller und mit weniger Speicher" ist damit **nicht erfüllt**. Der Weg der Texte von Node nach WebAssembly
kostet, was Rust gewinnt; ohne diesen Weg liegt eine Entscheidung bei etwa einem Drittel der Zeit (Entwicklungsrechner). Eine ganze Mailbox-Aktion dauerte im Audit 22 ms,
das Gate davon weniger als ein Tausendstel. **Für das Tempo lohnt eine Umstellung nicht.**

## Was die Portierung gezeigt hat
Außerhalb seines Vertrags erlaubt das Original in sieben geprüften Fällen (`ALLOW`), etwa bei einer unbekannten Fähigkeitsklasse `I4`, dem Freigabestatus `revoked` oder dem Risiko `critical`.
Heute ist das nach Lesen von Schema, Richtlinien und Freigabeprüfung nicht erreichbar, weil dort nur bekannte Werte entstehen. Gefährlich wird es, wenn jemand einen neuen Wert ergänzt und das Gate vergisst.
Das Rust-Gate verweigert in allen sieben Fällen; bei neuen Werten baut es gar nicht erst. Im Original lässt sich dieselbe Lücke mit wenigen Zeilen schließen (unbekannter Wert -> DENY).

Nachgebildete Eigenheit: Node 22 liest Zeitstempel ab 10 Nachkommastellen falsch (`.0001111111` als 1 ms). Abweichung unter einer Sekunde. Absichtlich gleich gehalten, siehe `src/time.rs`.

## Prüfen
```
cargo test                                             # 6
cargo build --release --target wasm32-unknown-unknown  # muss sha256 6fdbc2e8… ergeben (Rust 1.100.1)
node parity/parity.mjs <runtime>/dist                  # Vollbeweis, knapp 3 Minuten; --quick für den Schnelllauf
parity/mutants.sh <runtime>/dist                       # Test des Tests
node --expose-gc parity/bench.mjs <runtime>/dist
```
Der Beweis gilt für genau diese beiden Dateien und diese Node-Version. Ändert sich eine davon, muss er neu laufen.

## Vor einer Umstellung nötig
Codex-Review an einem Snapshot, Schattenbetrieb neben dem Original (Rust entscheidet mit, wirkt aber nicht), eigenes Bundle mit Passkey.
