# OpenRouter-Textadapter (Movie Factory) – Entwicklungsstand

Zweck: Drehbuch-/Textteile (concept, cards, subs je Sprache) fuer Film- und Reel-Produktion ueber OpenRouter erzeugen und
in eine bestehende Spec (`../social/specs/<figur>.json`) einsetzen. Quellen, Pfade, Lizenzen, Timeline, Stimme und Musik
bleiben aus der Basis-Spec; das Modell erfindet nichts davon. Ergebnis ist immer `status: candidate`.

Aufruf (Dry-Run ist Standard, kein Netz, kein Schluessel):
`python3 script_adapter.py ../social/specs/meet-sophia.json "Briefing" --langs en,de`

Live (kostet Geld) nur mit allen Gates: `--live --owner-approved --model <id> --max-eur <x> --price-eur-per-mtok <y>` und
`OPENROUTER_API_KEY` in der Umgebung (nie als Argument, nie in Dateien/Logs). Worst-Case-Kosten ueber der Obergrenze -> Abbruch.
Die Texte werden vor dem Einsetzen geprueft (Sprachen vollstaendig, Untertitel sortiert, ueberlappungsfrei, innerhalb der
Filmlaenge, max. 84 Zeichen). Untertitel-Timing ist NICHT gegen die Sprache geprueft (UNVERIFIED).

Tests: `python3 script_adapter_test.py` (offen, ohne Netz, mit Fake-Transport).

## Nicht Teil dieses Moduls (bewusst getrennte Freigaben)
- Bezahlte Videoerzeugung (Flow/Veo, Higgsfield, HeyGen, vidIQ): braucht Kostenangebot und deine ausdrueckliche Freigabe je Lauf.
- Veroeffentlichung (Reels/Social): nur mit Johannes' ausdruecklicher Freigabe, unabhaengiger Review durch Codex.
- Der Schluessel liegt auf Server B in einer root-geschuetzten Datei und wird von Diensten geladen; dieses Modul liest ihn nicht.
  Wie der Adapter dort mit dem Schluessel laufen darf (Dienst/Bridge), ist eine eigene, governte Entscheidung.
