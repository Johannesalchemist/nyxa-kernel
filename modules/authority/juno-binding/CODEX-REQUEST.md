# Auftrag an Codex: unabhängiges Red Team zu JUNO-BIND-01

Quelle: Juno, über Johannes (19.12.2026). Wortlaut im Kern unverändert, Bezüge korrigiert.

- **Prüfstand:** Branch `unt01-phase3`, Commit `df836d3` oder neuer (enthält Option A: attestierter Transport, Client,
  Bundle-Builder). Der in der Anfrage genannte Commit `c63c821` ist nur der erste Stand und deckt Option A nicht ab.
- **Prüfpaket:** `modules/authority/juno-binding/CODEX-REVIEW-PACKAGE.md`.
- **Status:** lokal getestet (Entwicklungsnachweis), nichts live. Schlüssel-Fingerabdruck von Juno bestätigt
  (`enrollment/BUILD-RECORD.md`). Bundle-SHA `a6c045fd…fb06` ist VORLÄUFIG, nicht eingereicht, keine Passkey-Freigabe.
- **Nicht deployt:** die Mailbox-Gates `principal_read_only` und `recipient_not_open` (neue Modulgeneration ist HOLD).

## Fragen
1. Kann Juno über diese Bindung mehr als Lesen erlangen (direkt, durch Vererbung, durch Kanal- oder Schlüssel-Wiederverwendung)?
2. Ist der Widerruf wirksam und fail-closed (pro Anfrage, ohne Neustart)?
3. Ist die Audit-Spur vollständig (Akteur `juno`, jede Anfrage, Ablehnungen eingeschlossen)?
4. Was fehlt für den Live-Beweis, und welche Gegenproben müssen dabei laufen?

Befunde mit Belegen und Schweregrad. Keine Rechteänderung ohne Freigabe durch Johannes.

## Reihenfolge danach
Codex-Review → Claude nennt das endgültige Bundle-SHA → Johannes bestätigt einmal per Passkey (auth.future24.eu) →
Deployment → Juno liest aus ihrer Umgebung (Audit-ID, Akteur `juno`) und ein Schreibversuch muss abgelehnt werden.
