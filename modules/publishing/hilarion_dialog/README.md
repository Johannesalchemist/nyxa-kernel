# HILARION-PUBLIC-3D-01 – governte Veröffentlichung von `hilarious-in-hilarion/dialog/`

Eng begrenzter Freigabeweg für genau **ein** öffentliches Verzeichnis auf Server A:
`/var/www/news.digitalleria.com/user/pages/hilarious-in-hilarion/dialog/`.

## Kette
1. Release bauen (Server B): `build_bundles.py release --src <dir> ...` → deterministisches Tar (content-addressed) + Admin-Bündel.
2. Bündel in die Admin-Inbox → **Passkey auf genau diesen Bündel-SHA** (der das Tar-SHA und jedes Datei-SHA pinnt).
3. Admin-Runner (root, Server B) führt `--apply` aus: Tar-Hash prüfen → ssh mit dem Executor-Schlüssel → Server A Forced Command.
4. `dialog_publisher.py receive` (deploy, kein root) prüft selbst: Host/User, Schema, Release-Hash, Manifest, Dateipolitik,
   Replay-Ledger (Bündel-SHA), legt eine Sicherung an, tauscht atomar, schreibt Quittung.
5. `--verify` prüft die öffentliche URL (reise.html-Hash); bei Fehler `--rollback` (stellt die vorige Fassung wieder her).

## Dateipolitik (auf Server A erzwungen)
Nur Kleinbuchstaben-Pfade, max. Tiefe 4, keine versteckten Namen, kein `..`, nur reguläre Dateien; Endungen
html, md, js, mjs, css, json, jpg/jpeg/png/webp/avif, mp4/webm, mp3/ogg/m4a, glb, woff2, txt, vtt. Kein PHP, kein YAML,
kein `.htaccess`, keine Twig-Verarbeitung in `.md` (`process:`, `{{`, `{%`). `digitalleria-category.md` ist Pflicht.
Grenzen: 60 MB je Datei, 250 MB gesamt, 200 Dateien.

## Einmalige Aktivierung
- Server B: `hilarion-dialog-activate.sh` (Admin-Bündel, Passkey) erzeugt nur den Executor-Schlüssel (root 0600) und pinnt den Host-Key von A.
- Server A (deploy): `install-server-a.sh --apply` installiert den Publisher und eine `authorized_keys`-Zeile
  `restrict,from="<Server B>",command="... dialog_publisher.py receive"`.

## Restrisiken
- Inhalt einer Release ist so mächtig wie freigegeben (öffentliches HTML/JS im eigenen Verzeichnis). Grenze: Passkey + Review.
- Der erste Tausch kann das root-eigene Altverzeichnis nicht in den State verschieben; es bleibt als verstecktes
  Geschwisterverzeichnis `.dialog-prev-*` liegen (Kopie im State). Entfernen braucht root.
- `deploy` hat auf Server A sudo-Gruppenmitgliedschaft; der Publisher nutzt sie nicht.

## Tests
`python3 -m unittest test_dialog_publisher` (13 Tests).
