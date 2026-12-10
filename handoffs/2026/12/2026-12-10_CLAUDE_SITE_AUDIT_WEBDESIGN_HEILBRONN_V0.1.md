# HANDOFF: Claude Code → Site-Audit webdesign-heilbronn.com V0.1

**Datum:** 2026-12-10 17:54 CET (Europe/Berlin)  
**Verantwortlicher Mensch:** Johannes Süß  
**Erzeugendes System:** Claude Code (Anthropic), Cloud-Session; Modellkennung wird gemäß Laufzeitvorgabe nicht in Repository-Artefakte geschrieben (`unknown` im Sinne dieses Repositories)  
**Repository:** `Johannesalchemist/nyxa-kernel`  
**Branch:** `claude/hopeful-fermi-h8ncnc`  
**Bekannter Vorgänger:** keiner (erstes Audit dieser Domain in diesem Repository)  
**Quellenstatus:** `SOURCE-BOUND` (Live-Abruf der Website und OpenSEO-Crawl vom 2026-12-10)  
**Artefaktstatus:** `DRAFT`  
**Reviewstatus:** nicht reviewt  
**Epistemischer Status:** Beobachtung (Crawl- und Abrufdaten) plus Ableitung (Empfehlungen). Empfehlungen sind nicht umgesetzt und nicht verifiziert.  
**Status:** `ACTION-REQUIRED`

## 1. Zweck

Übergabe der Ergebnisse eines SEO- und Technik-Audits der Website `https://webdesign-heilbronn.com/` (Webdesign Digitalleria), damit eine nachfolgende Instanz die Befunde ohne erneute Recherche umsetzen oder prüfen kann.

Abgrenzung: Die gleichnamige Domain `webdesign-heilbronn.de` ist ein fremder Auftritt und wurde ausdrücklich **nicht** auditiert.

Hinweis: Die Website ist kein NYXA-Kernbestandteil. Dieser Handoff dokumentiert eine Session-Arbeit, damit sie nicht nur in der Session existiert. Er beansprucht keine Governance- oder Freeze-Autorität.

## 2. Methode und Quellen

| Quelle | Art | Status |
|---|---|---|
| OpenSEO Site Audit `c1e9462a-a585-47af-b748-84bbbeeaa840`, Projekt `12c0b46e-5c89-482a-b254-e847d615d81d` (Markt DE, Sprache de) | Crawl, Scope `domain`, 22 Seiten, 2026-12-10 16:50:36–16:51:01 UTC, ohne Lighthouse | `SOURCE-BOUND` |
| `curl`-Abruf von Startseite, Headern, Redirects, `robots.txt`, `sitemap.xml` | eigene Prüfung | `SOURCE-BOUND` |
| Playwright/Chromium, Geräteprofil iPhone 13, Startseite | eigene Messung, einmalig, keine Wiederholungen | `SOURCE-BOUND`, Einzelmessung |

Evidenz-Hashes der abgerufenen Dateien (SHA-256, Abruf 2026-12-10 ca. 16:54 UTC; Dateien selbst nicht im Repository abgelegt):

- `robots.txt`: `bd5809e914429262c0941002548ecc871d694fa5370b8cddeb59b7fc594e6369`
- `sitemap.xml`: `dd83cefa363581575fbe78406eec06481bda1f3e0590ac2fe9d06156f388b856`
- Startseite HTML: `302aaf569406195a94b22b82369e53cde81a15abb4c5810a654d90581cfbb429`

Online-Bericht (Zugang nur mit OpenSEO-Konto): `https://app.openseo.so/p/12c0b46e-5c89-482a-b254-e847d615d81d/audit?auditId=c1e9462a-a585-47af-b748-84bbbeeaa840`

## 3. Gesamtbefund

Keine kritischen Fehler. Alle 22 Seiten liefern HTTP 200, keine defekten internen Links, keine Redirect-Ketten, keine fehlenden Titel, Canonicals gesetzt, nicht existierende URLs liefern 404. `http://` → 308 und `www.` → 301 auf `https://webdesign-heilbronn.com/`. Startseite mobil: TTFB ca. 540 ms, Load ca. 1,6 s, ca. 114 KB, keine Konsolenfehler, kein horizontaler Überlauf. CMS nach Pfadstruktur vermutlich Grav (`unverified`).

## 4. Befunde nach Priorität

### P1 — robots.txt sperrt CSS

`robots.txt` enthält `Disallow: /user/` und nur `Allow: /user/pages/`. Die Stylesheets liegen unter `/user/themes/webdesign/css/` (`custom.css`, `home-20261031-v4.css`) und sind damit für Crawler gesperrt; Google kann die Seite nicht vollständig rendern.

Empfehlung: `Allow: /user/themes/` ergänzen. Danach mit der URL-Prüfung der Google Search Console verifizieren (`unverified`, nicht durchgeführt).

### P1 — Englische Future24-Inhalte auf deutscher Lokal-Domain

`/hub` und `/books`, `/books/identity-trap`, `/books/same-version`, `/books/wrong-people` sind englisch (`lang="en"`), tragen die Marke Future24, stehen in der Sitemap und verwässern den lokalen Fokus „Webdesign Heilbronn“. `/hub` hat 0 interne Links; `/books` ist als Orphan-Page markiert; die Buchseiten haben 35–41 Wörter.

Empfehlung: auf eigene Domain verlagern oder `noindex` setzen und aus der Sitemap entfernen. Entscheidung liegt beim Menschen.

### P2 — Doppelte Meta-Description

Identische generische Description („Webdesign Digitalleria – Moderne Webseiten mit Fokus auf Struktur, Ästhetik und Performance.“) auf `/impressum`, `/datenschutz`, `/books`, `/digitalprodukte/business-vehicle`.

### P2 — Zwei H1 auf `/digitalprodukte/business-vehicle`

Zusätzlich fehlt die Seite in der Sitemap.

### P3 — Kleinere Punkte

- Dünner Inhalt: `/kontakt` 120, `/digitalprodukte` 147, `/ueber-uns` 154 Wörter; Ortsseiten Neckarsulm, Öhringen, Weinsberg je ca. 220 Wörter.
- Startseite verlinkt im ausgelieferten HTML nicht auf `/leistungen`, `/ueber-uns`, `/digitalprodukte`, `/leistungen/entwicklung` (ob das Hamburger-Menü diese Links clientseitig ergänzt: `unverified`).
- Meta-Description zu lang: `/` (180 Zeichen), `/hub` (198). Zu kurz: `/kontakt` (49), `/ueber-uns` (63), `/leistungen/entwicklung` (67).
- Titel zu lang: `/leistungen/seo` (72), `/leistungen/webdesign` (63).
- `/hub`: Überschriftenebenen springen.
- Startseite hat nur `og:url`; `og:title`, `og:description`, `og:image` fehlen.
- Startseite sendet keine HSTS-, CSP-, X-Content-Type-Options- oder Referrer-Policy-Header.
- `cache-control: max-age=604800` auf der Startseite: Inhaltsänderungen erreichen wiederkehrende Besucher bis zu 7 Tage verzögert.

## 5. Nicht durchgeführt

- Lighthouse / Core Web Vitals (bewusst nicht beauftragt).
- Barrierefreiheitsprüfung über Alt-Texte hinaus.
- Backlink-, Ranking- und Keyword-Analyse.
- Google Search Console / Analytics (nicht verbunden).
- Keine Änderung an der Website.

## 6. Seiteneffekte dieser Session

- Neues OpenSEO-Projekt `webdesign-heilbronn.com` (ID `12c0b46e-5c89-482a-b254-e847d615d81d`) angelegt; Crawl hat OpenSEO-Credits verbraucht.
- Im Repository nur diese Datei neu.

## 7. Konflikte und Abweichungen

- **Branchpräfix:** `AGENTS.md` erlaubt `gpt/`, `kimi/`, `human/`, `agent/`, `bootstrap/`. Diese Session ist auf den Branch `claude/hopeful-fermi-h8ncnc` festgelegt. Der Konflikt wird hier als Befund dokumentiert und nicht eigenmächtig aufgelöst.
- **Modellangabe:** Die Herkunftspflicht verlangt das Modell „soweit bekannt“; die Laufzeitvorgabe der Session untersagt Modellkennungen in Repository-Artefakten. Eingetragen als `unknown`.
- **Validatoren/Manifest:** Im Repository existieren keine Validatoren und kein Hash-Manifest für Handoffs; es wurde keines neu eingeführt.

## 8. Vollständige Dateiliste

- `handoffs/2026/12/2026-12-10_CLAUDE_SITE_AUDIT_WEBDESIGN_HEILBRONN_V0.1.md` (neu)

## 9. Offene Blocker

- Entscheidung Johannes Süß: Verbleib der Future24-Inhalte (`/hub`, `/books/*`) auf dieser Domain.
- Zugang zum Website-Quellcode beziehungsweise CMS für die Umsetzung (in dieser Session nicht vorhanden).

## 10. Nächster zulässiger Schritt

1. Mensch entscheidet über P1 „Future24-Inhalte“.
2. Umsetzende Instanz behebt P1 `robots.txt`, danach P2.
3. Nach Umsetzung erneuten OpenSEO-Crawl im selben Projekt ausführen, optional mit Lighthouse, und Ergebnis als Nachfolge-Handoff mit Verweis auf diese Datei ablegen.

**Reviewziel:** Johannes Süß als menschlicher Entscheidungspunkt.
