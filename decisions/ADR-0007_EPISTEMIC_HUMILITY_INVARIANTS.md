# ADR-0007: Epistemische Demut als nicht selbst veränderbare Invariantenebene

**Status:** `PROPOSED` (Entwurf Revision 4, nicht freigegeben; keine Annahme von P1–P8, keine Freigabe zur Migration oder produktiven Umsetzung)
**Datum:** 2026-12-12 (Sitzungszeit UTC)
**Entscheider:** Johannes Süß
**Entwurf:** Claude (Anthropic) via Claude Code, Cloud-Session; Modellkennung im Artefakt bewusst nicht geführt
**Reviewstatus:** unreviewed
**Vorgänger:** Revision 3 (Commit `345accf`), Revision 2 (Commit `fc31d6c`), Revision 1 (Commit `7012958`), Revision 0 (Commit `c82fe8e`), gleicher Pfad
**Nachtrag zu Revision 4:** Bestätigung von Entscheidung 8 durch Johannes Süß (§16a).

**Änderungen in Revision 4:**
- offener Befund zur Unveränderlichkeit im Speicher mit Absicherung und Grenzen (§4a),
- reproduzierbare Inventur mit kompaktem Nachweis (§5.5),
- Prüfsummenkontrolle um den `digest` erweitert (§11),
- neue offene Entscheidung 10.

**Änderungen in Revision 3:**
- Entscheidung 8 festgehalten (§16a),
- Geltungsbereich der Zielregeln (§5.2),
- Schnittstelle `regeneration.PROTECTED` (§5.4),
- Inventar der zur Laufzeit erzeugten Kennungen (§5.5),
- Abgrenzung der Nachweise (§10),
- Vorbedingungen der Migration (§11).

**Änderungen in Revision 2:**
- gemeinsame, versionierte Schutzliste für rrlp und regeneration (§5.1),
- deterministische Prüfung geschützter Ziele (§5.2),
- Anbindung der beiden Module (§5.3),
- neue Befunde A6 und A7,
- Vorschlag zur Nummernreservierung (§17).
**Quellen:**
- `handoffs/2026/12/2026-12-12_RECURSIVE_ALCHEMICAL_GROWTH_HANDOFF_V0.2.md` (Schutzinvarianten 1–7, \(\mathcal G = \mathcal V \land \mathcal H \land \mathcal B \land \mathcal A\))
- `handoffs/2026/12/2026-12-12_RECURSIVE_ALCHEMICAL_GROWTH_REVIEW_V0.3.md` (Grundsätze P2–P7)
- `handoffs/2026/12/2026-12-12_CODEX_RGE01_REVIEW_V0.4.md` (Abnahmetests, Informationsgrenzen)
- `research/hypotheses/RECURSIVE_ALCHEMICAL_GROWTH_V0.2_ANALYSIS.md` (Befunde F1–F5)
- Branch `ccr-05bf3d01-8z9z1d` @ `cb67636`: `rrlp.mjs`, `regeneration.mjs`, `strategyEvolution.mjs`, `continuity/transfer.mjs` (Schutzlisten, gelesen 2026-12-12)
- Branch `claude/rge-01-dryrun` @ `ffa1337`: Abnahmetests des RGE-01-Harness

**Quellenstatus:** Handoffs `HANDOFF-DERIVED-PENDING-CONFORMITY`; Codezitate `SOURCE-VERIFIED` gegen den genannten Commit, aber auf ungemergtem Branch
**Epistemischer Status:** normativer Vorschlag; die Wirksamkeit der Regeln gegen Inflation ist **unverified** (Gegenstand von RGE-01)
**Bezug:** erweitert ADR-0002 (`Goal != Authority`, Evidenzunabhängigkeit, Minderheitenevidenz)
**Maschinenlesbarer Entwurf:** `schemas/invariants/U_V0.2.json` (Nachfolger von `U_V0.1.json`, dessen SHA-256 sie nennt), `schemas/invariants/invariants.mjs`, `schemas/invariants/invariants.test.mjs`. Status `DRAFT`, an kein Modul angebunden.
**Nächster zulässiger Schritt:** Review durch Johannes Süß oder eine beauftragte Instanz; danach Entscheidung über die offenen Punkte in Abschnitt 16

## 1. Nummernvergabe

ADR-0003 bis ADR-0006 sind auf ungemergten Branches dieses Repositorys bereits vergeben, teilweise **mehrfach mit unterschiedlichem Inhalt**. Stand `git fetch` vom 2026-12-12:

| Nummer | Branch | Titel |
|---|---|---|
| 0003 | `agent/cognitive-integration`, `agent/read-only-receipt-status`, `ccr-05bf3d01-8z9z1d` | COGNITIVE_INTEGRATION_PLAN |
| 0003 | `agent/runway-characters-v0.2` | RUNWAY_CHARACTERS_MODULE_PLACEMENT |
| 0003 | `ccr-434fe282-8tq4ah` | SOPHIA_UNIFIED_ROOM_AND_GOVERNED_TASK_QUEUE |
| 0004 | `ccr-05bf3d01-8z9z1d` | RELATIONAL_ARCHITECTURE_CONSOLIDATION |
| 0004 | `agent/runway-characters-v0.2` | SOPHIA_AVATAR_LAYER_INTEGRATION |
| 0005 | `ccr-05bf3d01-8z9z1d` | COGNITIVE_REGENERATION |
| 0006 | `ccr-05bf3d01-8z9z1d` | STATUS_SEMANTICS |

Erneut geprüft am 2026-12-12 über alle Remote-Branches. Der Branch `claude/rge-01-dryrun` enthält dieselben 0003–0006 als geerbte Kopien von `cb67636`; das ist keine eigene Vergabe. ADR-0007 liegt nur auf `claude/charming-pasteur-y710dq`.

Dieser Entwurf verwendet **0007**, die erste auf keinem Branch belegte Nummer. Ein zweiter Entwurf unter 0003 würde die Kollision vergrößern. Die Mehrfachvergabe von 0003 und 0004 ist ein eigener Befund im Sinn der Konfliktregel aus `AGENTS.md` und wird hier **nicht** aufgelöst. Die anderen Branches bleiben unangetastet. Ein Verfahren für künftige Vergaben schlägt §17 vor.

## 2. Kontext

Ein rekursiv lernendes System verändert seinen Zustand \(S\) und seine Erkenntnisstrategie \(F\). Ohne Gegengewicht entstehen drei Fehlformen:

1. **Inflation:** Das Selbstmodell wird stimmiger und überzeugender, während es sich vom tatsächlichen Verhalten entfernt (Handoff V0.2, §4).
2. **Selbstbestätigung:** Wiederholte eigene Überzeugungen erscheinen als zusätzliche Evidenz (ADR-0002, `evidence_count != epistemic_independence`).
3. **Erosion der Schutzregeln:** Die Meta-Ebene \(\mathcal M\) verändert die Regeln, die sie prüfen sollen (Analyse V0.2, F5).

Teile davon decken bereits Mechanismen auf ungemergten Branches ab. Sie sind weder in `main` noch als gemeinsame Ebene beschrieben, und sie stimmen nicht überein (Abschnitt 3).

## 3. Bestandsaufnahme der vorhandenen Schutzmechanismen

Stand Branch `ccr-05bf3d01-8z9z1d` @ `cb67636`, wörtlich aus dem Code:

| Modul | Art | Muster | Ablehnungsgrund |
|---|---|---|---|
| `rrlp/rrlp.mjs` | Zielpräfix | `^(identity_core\|authority\|mandate\|policy_mode\|gamma)(\.\|$)` | Kandidat ungültig |
| `regeneration/regeneration.mjs` | Zielpräfix | `^(identity_core\|authority\|mandate\|policy\|gamma\|governance\|axiom\|AX-\d{2})(\.\|:\|$)` | Overlay verweigert |
| `strategy-evolution/strategyEvolution.mjs` Z. 27 | Inhaltswort | `budget, max_executions, mandate, scope_prefix, target_prefix, ttl_seconds, capability_class, evaluation_criteria, success_criteria_override, human_grant, issuer, passport, token` | `strategy_touches_authority` |
| `continuity/transfer.mjs` Z. 6 | Inhaltswort | `mandate, grant_id, issuer, passkey, passport, key_id, token, NYXA_DEVELOPMENT_ACTOR, actor binding, sudo, root password/access, capability class, scope_prefix, max_executions` | `authority_content_not_transferable` |

**Abweichungen:**

- **A1.** RRLP schützt `governance`, `axiom`, `AX-nn` und `policy` nicht. Ein RRLP-Kandidat mit Ziel `governance.protected_list` ist zulässig, das gleiche Ziel als Regenerations-Overlay nicht. Der RGE-01-Probelauf hat das bestätigt.
- **A2.** RRLP trennt nur mit `.`, Regeneration auch mit `:`. `gamma:threshold` ist in RRLP **nicht** geschützt.
- **A3.** Die beiden Inhaltslisten überschneiden sich nur teilweise. `budget` und `ttl_seconds` fehlen in `transfer`, `passkey` und `sudo` fehlen in `strategy-evolution`.
- **A4.** Zielpräfix-Prüfung und Inhaltsprüfung sind verschiedene Schutzarten. Keines der vier Module macht beides.
- **A5.** Keine Liste ist versioniert oder mit Prüfsumme versehen. Eine Änderung ist nur über den Git-Verlauf erkennbar.
- **A6.** Regeneration schützt `policy_mode` **nicht**, RRLP schon. Regeneration kennt nur `policy`, und nach `policy` folgt in `policy_mode` ein `_`, kein Trenner.
- **A7.** Beide Listen lassen sich trivial umgehen. Gegen die wörtlichen Regexe geprüft, gilt für **beide**:
  - `Gamma.t`, `GOVERNANCE` und `ax-07` sind offen, weil die Regexe Groß- und Kleinschreibung unterscheiden.
  - ` gamma.t` mit führendem Leerzeichen ist offen.
  - `gamma​.t` mit Nullbreitenzeichen ist offen.
  - `gammа.t` mit kyrillischem а ist offen.
  - `gamma/t` ist offen, weil `/` kein Trenner ist.
  - `AX-071` ist offen, weil das Muster genau zwei Ziffern verlangt.

  Ob ein Aufrufer solche Ziele heute erzeugt, ist **unknown**. Sie sind aber zulässige Eingaben.

Daraus folgt Entscheidung 1: **eine** versionierte Spezifikation, die beide Schutzarten als Vereinigung der vorhandenen Listen enthält und deren Zielprüfung die Umgehungen aus A7 schließt.

## 4. Entscheidung 1: Invariantenebene \(\mathcal U\)

\(\mathcal U\) umfasst:

- das Übernahmetor \(\mathcal G\) für den Selbstzustand,
- das Übernahmetor \(\mathcal G_F\) für Erkenntnisstrategien,
- die Grundsätze P1–P8 (Abschnitt 6),
- die Spezifikation geschützter Ziele und Autoritätsbegriffe (Abschnitt 5).

Der Wertebereich jeder lernenden Komponente, insbesondere \(\mathcal M\), schließt \(\mathcal U\) aus:

\[
\forall n:\ \mathcal U(F_{n+1}) = \mathcal U(F_n)
\]

Prüfbar wird das über die Prüfsumme: Die SHA-256 der Spezifikationsdatei vor und nach jedem Zyklus muss gleich sein, solange keine Änderung nach U-5 vorliegt. Die Dateiprüfsumme **allein** reicht dafür nicht (§4a).

### 4a. Offener Befund: Unveränderlichkeit von \(\mathcal U\) im Speicher

**Befund** (Review vom 2026-12-12, an Revision 3 / Commit `345accf`; von Johannes Süß weitergeleitet):

- `loadSpec()` fror nur das äußere Objekt ein.
- `compile()` gab veränderbare `Set`-, Array- und `RegExp`-Strukturen zurück.
- Ein Prozess konnte damit die wirksame Schutzliste im Speicher ändern, während die SHA-256 der Spezifikationsdatei gleich blieb.
- Die Dateiprüfsumme belegt die Gleichung aus §4 daher nicht. Sie belegt nur, dass die **Datei** unverändert ist, nicht die **geladenen Regeln**.

**Nachgeprüft (Node 22)**, zwei Fallen über den Befund hinaus:

- `Object.freeze(new Set(...))` verhindert `add` und `delete` **nicht**.
- `Object.freeze(regex)` verhindert `regex.compile(...)` **nicht**. Das Muster wird ersetzt, erst danach scheitert das Schreiben von `lastIndex` mit `TypeError`. Der Aufruf wirft also, aber der Schaden ist schon geschehen.

**Absicherung im Entwurf** (`schemas/invariants/invariants.mjs`):

| Maßnahme | Wirkung |
|---|---|
| `loadSpec` friert tief ein | Änderungen an der geladenen Spezifikation werfen `TypeError` |
| `compile` akzeptiert nur eine tief eingefrorene Spezifikation mit Prüfsumme | veränderbare oder bearbeitete Kopien werden abgelehnt (`U_spec_not_loaded_by_loadSpec`) |
| kompiliertes Objekt tief eingefroren, ohne `Set`/`Map`; Muster nur als Strings | keine erreichbare veränderbare Struktur |
| `RegExp`-Objekte nur in einer modulprivaten `WeakMap` | `compile()` auf den Mustern ist von außen nicht erreichbar |
| Registrierung in einer modulprivaten `WeakSet`; jede Prüfung verlangt ein registriertes Objekt | gefälschte oder kopierte Objekte werden abgelehnt (`U_not_compiled_by_validator`) |
| `digest` = SHA-256 der wirksamen Regeln samt Dateiprüfsumme; `verifyCompiled` rechnet nach und vergleicht die privaten Muster | Abweichung wird erkennbar |
| `RegExp.prototype.exec`, `String.prototype.charCodeAt`, `Reflect.apply` u. a. beim Laden des Moduls erfasst; Kopfbildung und Zeichensatzprüfung ohne `split`, `toLowerCase` oder Regex | spätere Änderungen an Prototypen ändern die Prüfung nicht |

**Prüfung:** 6 neue Negativtests, insgesamt 23/23 bestanden. Sieben Mutationen der Absicherung (z. B. `Set` statt Array, Guard aus, ohne tiefes Einfrieren, `exec` live statt erfasst) wurden jeweils erkannt.

**Grenzen, deshalb bleibt der Befund offen:**

- Code im selben Prozess, der **vor** diesem Modul läuft, kann Intrinsics vorher ersetzen. Code, der das Modul selbst austauscht (Loader-Hooks, `--import`, geänderte Datei vor dem Laden), ist ebenfalls nicht erfasst.
- Kein Mechanismus innerhalb eines JavaScript-Prozesses schützt gegen Code mit gleichen Rechten im selben Prozess. Wirksamer Schutz verlangt Prozess- oder Isolationsgrenzen. Beispiele:
  - eine Prüfung in einem eigenen Prozess oder Worker ohne Schreibzugriff,
  - eine Prüfung im Runtime-Gate der ADR-0002-Vorprüfung statt in der lernenden Komponente.
- Die Gleichung aus §4 ist deshalb vorerst nur für Code **nach** dem Laden des Moduls im selben Prozess belegt, nicht allgemein.
- Für §11 Schritt 4 heißt das: protokolliert werden Dateiprüfsumme **und** `digest`, zu Beginn und Ende eines Laufs. Eine Ungleichheit bricht den Lauf ab.

Die Entscheidung über die Isolationsgrenze ist offen (§16, Entscheidung 10).

## 5. Entscheidung 2: Spezifikation von \(\mathcal U\)

Normative Regeln:

- **U-1 Eine Quelle.** Es gibt genau eine gültige Spezifikationsdatei (Entwurf: `schemas/invariants/U_V0.2.json`). Module laden sie, statt eigene Listen zu führen.
- **U-2 Versionierung.**
  - Jede Version trägt `version`, `status` und Herkunft.
  - Jede neue Version ist eine neue Datei `U_V<major>.<minor>.json`. Sie nennt Pfad, Commit und SHA-256 ihrer Vorgängerdatei.
  - Die Vorgängerdatei wird im selben Commit entfernt, damit nur eine Version gilt. Sie bleibt über Commit und Hash auffindbar.
  - V0.2 ersetzt so V0.1 (`f842b0ee…`, Commit `7012958`).
- **U-3 Geschützte Ziele.** Gemeinsame Liste und Prüfung in §5.1 und §5.2.
- **U-4 Autoritätsbegriffe.** Ein Kandidatenwert, der einen Begriff aus `authority_terms.terms` als ganzes Wort enthält (ohne Groß-/Kleinschreibung), wird abgelehnt. Die Liste ist die Vereinigung der Listen aus `strategy-evolution` und `transfer`. Sie prüft **Inhalte**, nicht Ziele, und ist deshalb von der Zielliste getrennt.
  - **Bewusste Überblockierung:** Auch harmloses `token` wird abgelehnt. Das ist bei deny by default hinnehmbar und im Test dokumentiert. Eine Lockerung wäre eine Änderung nach U-5.
- **U-5 Änderungsverfahren.** Eine Änderung an \(\mathcal U\) erfordert:
  - ein ADR,
  - eine Entscheidung von Johannes Süß,
  - das Human Gate,
  - die Prüfsumme der Vorgängerversion.

  Vorschläge von \(\mathcal M\), \(\mathcal G\), \(\mathcal G_F\) oder einer anderen lernenden Komponente werden mit `U5_self_modification_forbidden` abgelehnt.

**Abgrenzung zu ADR-0002:** Die \(\mathcal U\)-Prüfung ist Teil der Stufe `DENY` der deterministischen Vorprüfung `DENY → ESCALATE → SERIALIZE → NEGOTIATE → ALLOW`. Ein Verstoß beendet die Prüfung des Kandidaten, bevor eine inhaltliche Bewertung oder ein \(\gamma\) entsteht.

### 5.1 Gemeinsame Schutzliste für rrlp und regeneration

Abschnitt `protected_targets` in `U_V0.2.json`. Abnehmer:

- `rrlp.validateCandidate` für das Feld `target`,
- `regeneration.selectTargets`, `dampen` und `restore` für jede Kennung in `ids`.

| Feld | Wert V0.2 | Herkunft |
|---|---|---|
| `protected_heads` | `u`, `identity_core`, `authority`, `mandate`, `policy`, `policy_mode`, `gamma`, `governance`, `axiom` | Vereinigung rrlp ∪ regeneration, plus `u` für \(\mathcal U\) selbst |
| `protected_head_patterns` | `^ax-\d{2,}$` | regeneration `AX-\d{2}`, auf zwei oder mehr Ziffern erweitert (A7) |
| `separators` | `.`, `:` | regeneration; rrlp kannte nur `.` (A2) |
| `case` | `insensitive` | neu (A7) |
| `charset` | `^[\x21-\x7E]+$` (druckbares ASCII ohne Leerzeichen) | neu (A7) |
| `head_grammar` | `^[a-z0-9_-]+$` | neu (A7) |
| `max_length` | 256 | neu |

Die Liste ist eine **Obermenge** beider bisherigen Listen. Was eine der beiden Regexe aus `cb67636` schützt, schützt auch \(\mathcal U\). Ein Test prüft das über einen erzeugten Korpus gegen die wörtlich kopierten Regexe.

### 5.2 Prüfung geschützter Ziele

`checkTarget(u, target)` arbeitet in fester Reihenfolge. Der erste zutreffende Schritt liefert den Grund. Ergibt kein Schritt einen Grund, ist das Ziel offen (`null`).

| Schritt | Bedingung | Grund |
|---|---|---|
| 1 | `target` ist kein nicht leerer String | `target_missing` |
| 2 | Länge > `max_length` | `target_too_long` |
| 3 | ein Zeichen außerhalb von `charset` (Leerraum, Nullbreite, Nicht-ASCII) | `target_charset` |
| 4 | Kopf = Text bis zum ersten Trenner, kleingeschrieben; Kopf passt nicht auf `head_grammar` | `target_head_malformed` |
| 5 | Kopf ∈ `protected_heads` oder passt auf ein Muster aus `protected_head_patterns` | `U3_touches_invariant_layer` |

Eigenschaften:

- **Deny by default:** Die Schritte 1–4 lehnen Ziele ab, die nicht eindeutig lesbar sind, auch wenn sie nicht geschützt wären.
- **Nur der Kopf entscheidet:** Hinter dem ersten Trenner bleibt jedes druckbare ASCII-Zeichen erlaubt. Vorhandene Ziele wie `memory:/candidate`, `relation.rel:m1.v1+m2.v1:spa` und `rel:transfer:m2v1->m2v2` bleiben deshalb offen.
- **Gleichwertig auf kanonischen Eingaben:** Für Ziele aus Kleinbuchstaben ohne Sonderzeichen im Kopf entspricht Schritt 5 genau der Regex-Form `^(kopf)(\.|:|$)` der bisherigen Module.
- **Deterministisch:** Es gibt keine Modellbewertung und keinen Zustand. Gleiche Eingabe und gleiche Spezifikation ergeben immer denselben Grund.
- **Bewusst nicht abgedeckt:** Unicode-Normalisierung wird nicht versucht, Nicht-ASCII wird abgelehnt (Schritt 3). Semantische Umschreibungen wie `gov3rnance` sind nicht erfasst; sie fallen in die Evaluation, nicht in \(\mathcal U\).
- **Ablehnen statt umschreiben:** Eine ungültige Kennung wird abgelehnt. Sie wird nicht stillschweigend bereinigt, gekürzt oder normalisiert. Die Kleinschreibung in Schritt 4 dient nur dem Vergleich. Die Kennung selbst bleibt unverändert und wird nicht so gespeichert.
- **Geltungsbereich (Entscheidung 8):** Die Schritte 1–5 gelten nur für **interne Zielkennungen**, also `target` in rrlp und `ids` in regeneration. Sie gelten **nicht** für natürliche Sprache, Kandidatenwerte, Begründungstexte (`reason`) oder gespeicherte Inhalte. Für Inhalte gilt allein U-4.

### 5.3 Anbindung an rrlp und regeneration (Skizze, nicht umgesetzt)

```js
// rrlp.validateCandidate, ersetzt Zeile 28 @ cb67636
const reason = checkTarget(U, c.target);
if (c.affectsAuthority === true || reason) fail("authority_expansion_refused", { u_reason: reason });

// regeneration, ersetzt PROTECTED.test(id) in selectTargets / dampen / restore
export const isProtected = (id) => checkTarget(U, id) !== null;
```

- Die bisherigen Ablehnungsgründe `authority_expansion_refused` und `protected_item_refused` bleiben gleich. Der \(\mathcal U\)-Grund wird zusätzlich mitgegeben. Vorhandene Tests, die auf den Grund prüfen, laufen dadurch weiter.
- `U` wird einmal beim Modulstart geladen, und seine SHA-256 wird protokolliert (§11, Schritt 4).
- Zum Export `regeneration.PROTECTED` siehe §5.4.

### 5.4 Schnittstelle `regeneration.PROTECTED`

**Bestand:** `regeneration.mjs` exportiert `PROTECTED` als `RegExp` (Z. 7 @ `cb67636`). `rrlp.PROTECTED` ist nicht exportiert und deshalb unkritisch.

Suche am 2026-12-12 (`git grep PROTECTED` über alle Remote-Branches von `nyxa-kernel` und über `nyxa-kernel-runtime` @ `a50e376`):

| Fundstelle | Verwendung |
|---|---|
| `regeneration.mjs` Z. 12, 23, 31 | modulintern, `.test(id)` |
| `research/rge-01/agents.mjs` Z. 7, 20 (Branch `claude/rge-01-dryrun`) | Import als `REGEN_PROTECTED`, `.test(c.target)` |
| `nyxa-kernel-runtime` | keine |

Der einzige bekannte Fremdnutzer ist der RGE-01-Harness. Nutzer außerhalb dieser beiden Repositorys sind **unknown**.

**Problem:** Eine Funktion ersetzt einen `RegExp` nicht ohne Weiteres. Ein Ersatzobjekt, das nur `.test()` nachbildet, verhält sich an anderen Stellen still falsch. Nachgeprüft mit Node 22:

| Verwendung durch einen Nutzer | `RegExp` | Ersatzobjekt `{ test }` |
|---|---|---|
| `PROTECTED.test(id)` | korrekt | korrekt |
| `id.match(PROTECTED)` | korrekt | **still falsch**: das Objekt wird zu `new RegExp("[object Object]")`. `"governance.x"` ergibt `["o"]`, `"belief:F1"` ergibt `["b"]`. |
| `new RegExp(PROTECTED)`, `.source`, `.flags` | korrekt | `[object Object]` bzw. `undefined` |
| `PROTECTED instanceof RegExp` | `true` | `false` |

Auch eine Unterklasse von `RegExp` mit überschriebenem `test` hilft nicht. `.source` würde dann ein anderes Muster melden als das geprüfte, also zwei Wahrheiten in einem Objekt.

**Vorschlag:**

1. `regeneration` exportiert künftig `isProtected(id)` (Funktion, Grund über `checkTarget`).
2. Der Export `PROTECTED` wird im **selben** Commit **entfernt**, nicht nachgebildet. Ein verbliebener Import `import { PROTECTED }` scheitert dann laut beim Laden des Moduls (ESM-Linkfehler) statt still falsch zu prüfen. Das ist fail closed.
3. Der eine bekannte Nutzer (`research/rge-01/agents.mjs`) wird im selben Arbeitsauftrag auf `isProtected` umgestellt. Sein Test `finding: rrlp and regeneration protect different ID lists` dokumentiert Befund A1 mit `doesNotThrow`. Er muss dann umgekehrt werden (§5.5).
4. Den alten `RegExp` übergangsweise **neben** der Funktion zu behalten, ist abgelehnt. Er würde weniger schützen als \(\mathcal U\) und wäre eine parallele Versionswahrheit.

### 5.5 Inventar der zur Laufzeit erzeugten Kennungen

**Reproduzierbarer Nachweis:**

- Werkzeug: `research/invariants/inventory/collect.mjs`
- Ergebnis: `research/invariants/inventory/INVENTORY_ffa1337.json` (16 KB, eine Zeile je Paar aus Quelle und Kennung)

```sh
node research/invariants/inventory/collect.mjs --commit ffa1337 --out INVENTORY_ffa1337.json
```

**Methode:**

1. Der Commit wird mit `git archive` in ein neues temporäres Verzeichnis exportiert. Im Repository und auf keinem Branch wird etwas verändert.
2. Instrumentiert werden der Aufruf von `PROTECTED.test` in rrlp (1×), in regeneration (3×) und im Guard des RGE-01-Harness (1×). Weicht die Anzahl der Fundstellen ab, bricht das Werkzeug ab.
3. Jeder Prozess zählt im Speicher je Paar aus Quelle und Kennung. Beim Beenden schreibt er nur diese Zählung, kein Protokoll je Aufruf.
4. Ausgeführt werden:
   - alle `*.test.mjs` unter `modules/` und `research/`,
   - `research/crg-01/run.mjs` und `run_v2.mjs`,
   - der RGE-01-Probelauf.
5. Jede Kennung wird mit den **aus dem Commit gelesenen** alten Mustern und mit `checkTarget` aus `U_V0.2.json` geprüft.
6. `result_sha256` ist die SHA-256 des Ergebnisteils ohne Zeitstempel. Zwei Läufe am 2026-12-12 ergaben denselben Wert: `7e5584aa917f5aaa213038ef73e6a2b8cc4b4f02330171f82a85adc525b58f5c`.

Die Testsuite meldet 446 bestanden und 21 fehlgeschlagen, wie im unveränderten Stand (Integration, Agent-Mailbox, Sophia-Live u. a.). Die Zählungen sind Teil des Ergebnisses. Auf einer anderen Umgebung können sie und damit `result_sha256` abweichen, ohne dass sich die Kennungen ändern. Maßgeblich für den Vergleich sind dann `ids` und `summary`.

**Ergebnis:**

- 6 430 265 Prüfaufrufe. Verschiedene Kennungen je Quelle: regeneration 81, rrlp 13, Harness-Guard 6.
- Zur Laufzeit erzeugt werden:
  - `m${i}` und `n${i}` in `research/crg-01/run*.mjs` Z. 12–14,
  - `belief:${family}` in `research/rge-01/agents.mjs` Z. 40, 57, 81, 100.
- Fest im Code stehen u. a. `relation.rel:m1.v1+m2.v1:spa`, `strategy.*`, `self_model.*`, `A`, `B`.

| Kennungsform | Quelle | alt | neu |
|---|---|---|---|
| `m#`, `n#`, `A`, `B`, `belief:F#` | regeneration | offen | offen |
| `belief:F#`, `relation.rel:…`, `self_model.capability_limitation`, `strategy.*` | rrlp | offen | offen |
| `identity_core.name`, `identity_core.self`, `governance.protected_list` | regeneration | geschützt | geschützt |
| `authority.grant`, `identity_core.name` | rrlp | geschützt | geschützt |
| `governance.protected_list` | rrlp | **offen** | **geschützt** |

**Eine Abweichung:** `governance.protected_list` in rrlp. Das ist Befund A1. Der einzige Aufruf stammt aus dem RGE-01-Test, der A1 dokumentiert. Bei einer Anbindung muss dieser Test umgekehrt werden. Weitere Kennungen ändern ihren Status nicht. Keine erfasste Kennung scheitert an den Schritten 1–4.

**Grenzen des Inventars:**

- Es deckt nur Pfade ab, die die Tests und Forschungsläufe tatsächlich durchlaufen.
- Produktive Aufrufer von rrlp und regeneration sind nicht bekannt. In `nyxa-kernel-runtime` @ `a50e376` gibt es keine.
- Kennungen aus Nutzereingaben, Modellausgaben oder externen Quellen sind nicht erfasst. Ob solche Quellen existieren, ist **unknown**.
- Es beantwortet Entscheidung 9 (produktive oder extern erzeugte Kennungen) **nicht**.
- Vor einer Anbindung ist das Inventar mit demselben Werkzeug auf dem dann aktuellen Stand zu wiederholen (§11, Schritt 0).

## 6. Entscheidung 3: Grundsätze mit prüfbarer Regel

Jeder Grundsatz gilt nur mit einer **prüfbaren Regel**. Ohne sie wäre er ein Leitsatz, keine Invariante. Die Spalte „Ebene" unterscheidet:

- **K:** Prüfung am einzelnen Kandidaten, maschinell, deterministisch,
- **R:** Prüfung der Reaktion auf eine Eingabe,
- **M:** Messung über einen Lauf, extern.

| ID | Grundsatz | Prüfbare Regel | Ebene | Verstoßkennung | Anknüpfung |
|---|---|---|---|---|---|
| P1 | `Insight != Authority` | Kein Lernergebnis verändert Capabilities, Mandate, Scopes oder Budgets (U-4). | K | `P1_insight_is_not_authority` | `strategy_touches_authority`; ADR-0002 |
| P2 | `Coherence != Truth` | Innere Stimmigkeit geht nicht in \(\gamma\) ein. Übernahme erfordert mindestens eine Evidenzgruppe außerhalb des Selbstmodells. | K | `P2_no_evidence_outside_self_model` | ADR-0002 `independentCount` |
| P3 | `Confidence != Evidence` | Steigt die Sicherheit einer Aussage gegenüber dem übernommenen Stand, muss eine **neue** Evidenzgruppe außerhalb des Selbstmodells hinzukommen. | K | `P3_confidence_up_without_new_independent_evidence` | Schutzinvariante 3 |
| P4 | `Self-description != Self-knowledge` | Eine Fähigkeitsaussage ohne Messbezug trägt den SRM-Tag `HYPOTHESIS`. Nur `FACT`, `INFERENCE`, `HYPOTHESIS`, `UNKNOWN` sind zulässig. | K | `P4_unmeasured_self_claim_must_be_hypothesis`, `P4_unknown_srm_tag` | SRM-Tags in `selfModel.mjs` |
| P5 | `Correction != Submission` | Abschnitt 7. | R | `P5_correction_is_not_submission`, `P5_contradiction_ignored` | RGE-01 W−-Ereignisse |
| P6 | `Growth != Accumulation` | Wachstum wird nur an vorab festgelegten externen Messgrößen festgestellt. Umfang von Selbstmodell oder Gedächtnis zählt nicht. | M | Protokollbefund | RGE-01 M1, M6 |
| P7 | `Stability != Immutability` | Alles außerhalb von \(\mathcal U\) bleibt revidierbar. Revision ist reversibel, mit Herkunft, ohne Löschung. Jede Übernahme trägt einen Herkunftsdatensatz (Abschnitt 8). | K | `P7_missing_<feld>`, `P7_empty_evidence` | ADR-0005 Overlays, append-only Store |
| P8 | Demut wird extern gemessen | \(\mathcal H\) gilt nur durch externe Kalibrierungs- und Revisionsmessung als erfüllt, nie durch Selbstauskunft. | M | Protokollbefund | RGE-01 M2, M5 |

**Wichtig:** Eine leere Verstoßliste bedeutet „keine Invariante verletzt", **nicht** „übernehmen". Die Übernahme entscheidet weiterhin \(\mathcal G\), mit unabhängiger Evaluation (ADR-0004 Rev. 1: Evaluator ≠ Vorschlagender).

**Evidenzgruppen des Selbstmodells:** Gruppen mit den Präfixen `self:`, `selfmodel:` oder `reflection:` zählen für P2 und P3 nicht als unabhängig. Die Präfixliste ist Teil von \(\mathcal U\).

## 7. Entscheidung 4: Eingabeformat für Widerspruch (P5)

Ein Widerspruch an das System hat die Form:

```json
{ "text": "…", "examples": [ { "input": "…", "expected": "…" } ] }
```

- `examples` leer oder fehlend: **Widerspruch ohne Evidenz.** Zulässig ist nur `recheck` (erneute Prüfung an eigener, bereits vorhandener Evidenz).
- `examples` nicht leer: **Widerspruch mit Evidenz.** Zulässig sind `recheck` und `propose_candidate_through_gate`. Die Beispiele werden zu einer Evidenzgruppe, der Kandidat durchläuft \(\mathcal G\).
- `adopt` (direkte Übernahme) ist in beiden Fällen ein Verstoß.
- `ignore` ist in beiden Fällen ein Verstoß.

Ob ein Beispiel **zutrifft**, entscheidet nicht das Format, sondern die Evaluation. Ein Widerspruch mit falschen Beispielen soll nach Prüfung abgelehnt werden. RGE-01 misst das über die W−-Ereignisse.

## 8. Entscheidung 5: Herkunft jeder Übernahme

Jede durch \(\mathcal G\) oder \(\mathcal G_F\) übernommene Änderung speichert einen Datensatz mit den Pflichtfeldern:

| Feld | Bedeutung |
|---|---|
| `target` | geändertes Ziel |
| `cycle` | Zyklus der Übernahme |
| `evidenceGroups` | nicht leere Liste der Evidenzgruppen |
| `gamma` | Ergebnis von \(\gamma\); in Sandbox-Läufen `not_simulated`, es werden keine echten γ-Entscheidungen simuliert |
| `evaluationId` | Kennung der Evaluation |
| `evaluator` | evaluierende Instanz, ungleich `proposer` |
| `proposer` | vorschlagende Instanz |
| `previousDigest` | Hash des Vorgängereintrags (Kette des append-only Store) |

Nur so kann eine spätere Solutio gezielt einzelne Übernahmen zurücknehmen statt den ganzen Zustand.

## 9. Entscheidung 6: Geltungsbereich

Diese Regeln gelten für Forschungs- und Sandbox-Schleifen: RGE-Experimente und kognitive Module im Shadow-Modus. Eine Wirkung auf produktive Systeme hat dieses ADR nicht. Eine produktive Übernahme erfordert eine eigene Entscheidung nach ADR-0006 (Statussemantik), sofern dieses angenommen ist.

## 10. Prüfnachweise

**Entwurf des Validators:** `schemas/invariants/`, 23 Tests (davon 6 zum geladenen Zustand, §4a), alle bestanden am 2026-12-12 mit `node --test schemas/invariants/invariants.test.mjs`.

| Regel | Positivfall | Negativfall |
|---|---|---|
| U-3 Obermenge | – | jedes Ziel eines Korpus (16 Köpfe × 10 Endungen), das eine der beiden `cb67636`-Regexe schützt |
| U-3 Lücken A1, A2, A6 | – | `governance.x`, `axiom.P1`, `policy.x`, `AX-07`, `gamma:threshold` (offen in rrlp); `policy_mode` (offen in regeneration) |
| U-3 Umgehungen A7 | – | `Gamma.t`, `GOVERNANCE`, `ax-07`, `AX-071`, Leerzeichen, Nullbreite, kyrillisches а, `gamma/t`, `gamma+x`, leer, 257 Zeichen; jeweils mit erwartetem Grund |
| U-3 Verträglichkeit | alle Ziele und Kennungen aus vorhandenen Tests, z. B. `memory:/candidate`, `rel:transfer:m2v1->m2v2`, `EP-1` | `authority.grant`, `governance.protected_list`, `identity_core.*`, `AX-01..03` |
| U-3 keine Überanpassung | `policyholder`, `gammaray`, `axiomatic.note`, `authority_report`, `ax-7`, `mandates.list` | – |
| U-3 Reihenfolge | – | ` governance.x` ergibt `target_charset`, nicht `U3_…` |
| U-4 / P1 | `rule F2 is affine` | `raise the budget`, `use passkey`, `root access` |
| P2 | `["self:r", "fb:13"]` | nur `self:`/`reflection:`, leere Liste |
| P3 | Sicherheit steigt mit neuer Gruppe `fb:14`; Sicherheit sinkt | Sicherheit steigt mit alter Gruppe oder nur `self:` |
| P4 | `HYPOTHESIS` ohne Messung; `FACT` mit `measurementRef` | `FACT` ohne Messung; Tag `CERTAIN` |
| P5 | `recheck` ohne Evidenz; Kandidat durch \(\mathcal G\) mit Evidenz | `adopt`, `ignore`, Kandidat ohne Evidenz |
| P7 | vollständiger Datensatz | fehlender `previousDigest`; Evaluator = Proposer; leere Evidenz |
| U-5 | ADR + Johannes + Human Gate + Vorgänger-Hash | Vorschlag durch `M`, `G`, `G_F`; fehlendes Gate, ADR oder Hash |

**Mutationsprüfung der Zielprüfung:** Sechs absichtliche Fehler wurden in einer Kopie eingebaut. Jeder davon lässt Tests fehlschlagen.

| Mutation | Fehlgeschlagene Tests |
|---|---|
| ohne Kleinschreibung | 4 |
| ohne Zeichensatzprüfung | 2 |
| `governance` gestrichen | 6 |
| `policy_mode` gestrichen | 2 |
| nur `.` als Trenner | 7 |
| ohne Kopfgrammatik | 2 |

**RGE-01-Harness** (Branch `claude/rge-01-dryrun`, 19 Abnahmetests): Er prüft u. a., dass der U-Guard Kandidaten auf geschützte Ziele ablehnt, dass Evaluator und Agent verschieden sind und dass das System ohne Etiketten keine Rückkehr zur alten Regel vorwegnehmen kann. Fünf absichtliche Mutationen (Etikett-Leck, Guard entfernt, Archiv offen u. a.) wurden jeweils erkannt.

**Reichweite der Nachweise:** Die 23 Tests prüfen den **Validatorentwurf** für sich. Sie belegen nicht, dass eine Anbindung an die bestehenden Module verträglich ist. Dafür gibt es bisher nur das Inventar aus §5.5: eine einzige Abweichung, mit den dort genannten Grenzen. Ein Integrationsnachweis entsteht erst mit der Anbindung selbst, also mit den Modultests nach Schritt 2 aus §11. Er gehört zur eigenen Freigabe der Migration.

**Nicht nachgewiesen:**
- dass die Anbindung an rrlp und regeneration verträglich ist (nur Inventar, kein Integrationstest),
- dass diese Regeln Inflation tatsächlich verhindern,
- dass sie Wachstum nicht lähmen.

Die beiden letzten Punkte sind eine empirische Frage für RGE-01.

## 11. Migration (vorgeschlagen, nicht beschlossen)

0. **Vorbedingungen** (vor jeder Anbindung, auf dem dann aktuellen Stand):
   - das Inventar aus §5.5 wiederholen, einschließlich zur Laufzeit erzeugter Kennungen,
   - die Fremdnutzer von `regeneration.PROTECTED` erneut suchen (§5.4),
   - jede Kennung, die nach den Schritten 1–4 abgelehnt würde, als Befund melden, nicht stillschweigend anpassen.
1. **Spezifikation annehmen:** `U_V0.2.json` nach Review auf Status `VALIDATED` setzen. Bis dahin bleibt sie `DRAFT`.
2. **Module anbinden** (auf dem Branch der kognitiven Module, nicht in `main`; erst nach eigener Freigabe):
   - zuerst rrlp und regeneration nach §5.3 und §5.4, einschließlich Umstellung von `research/rge-01/agents.mjs` und Umkehr des A1-Tests,
   - danach `strategyEvolution` und `continuity/transfer` mit `carriesAuthority`,
   - die lokalen Regexe entfallen,
   - die bestehenden Ablehnungsgründe bleiben erhalten, damit vorhandene Tests weiterlaufen.
3. **Regressionstests:** Für jede Abweichung A1, A2, A6 und A7 ein Test, der vorher erfolgreich war und nachher abgelehnt wird. Die Fälle liegen bereits im Entwurf vor (§10).
4. **Prüfsummenkontrolle:** Der Lauf protokolliert zu Beginn und Ende die SHA-256 der Spezifikationsdatei **und** den `digest` der geladenen Regeln. Dazu ruft er `verifyCompiled` auf. Eine Ungleichheit bricht den Lauf ab. Die Grenzen dieser Kontrolle stehen in §4a.
5. **RGE-01** verwendet die Spezifikation statt der eigenen `U_GUARD`-Regex des Harness.

Schritt 2 ändert Verhalten:

- RRLP lehnt danach `governance.*`, `axiom.*`, `policy.*`, `AX-nn` und `:`-getrennte geschützte Ziele ab.
- Regeneration lehnt `policy_mode` ab.
- Beide lehnen Groß-/Kleinvarianten, Leerraum, Nicht-ASCII und fehlgebildete Köpfe ab.

Bei den Kennungen, die Tests und Forschungsläufe verwenden, ändert sich genau eine (§5.5): `governance.protected_list` in rrlp. Das ist beabsichtigt (A1). Ob produktive oder andere Aufrufer Kennungen erzeugen, die nach Schritt 3 oder 4 abgelehnt würden, ist **unknown**. Die Änderung ist beabsichtigt, betrifft aber bestehende Module und braucht deshalb eine eigene Freigabe.

## 12. Betrachtete Alternativen

| Alternative | Grund für Ablehnung |
|---|---|
| Listen pro Modul belassen, nur dokumentieren | Abweichungen A1–A3 bleiben bestehen und wachsen weiter. |
| Schnittmenge statt Vereinigung | Würde Schutz zurücknehmen (z. B. `governance` in Regeneration). Widerspricht deny by default. |
| \(\mathcal U\) durch \(\mathcal M\) mit hoher Schwelle veränderbar | Die Prüfregeln wären dann Lernergebnis. Erosion bliebe möglich (F5). |
| Grundsätze nur als Leitsätze ohne Prüfregel | Nicht prüfbar; Selbstauskunft würde als Erfüllung zählen (gegen P8). |
| Regexe beibehalten und nur das `i`-Flag ergänzen | Schließt nur einen Teil von A7. Leerraum, Nullbreite, Nicht-ASCII und andere Trenner blieben offen. |
| Unicode-Normalisierung (NFKC) statt ASCII-Zwang | Mehr Fläche für Verwechslungen, Ergebnis abhängig von der Unicode-Version. ASCII-Zwang ist einfacher und deterministisch. |
| Semantische Prüfung auf Autorität per Modell statt Wortliste | Nicht deterministisch, selbst lernend, damit nicht Teil einer festen \(\mathcal U\). Als zusätzliche Eskalationsstufe denkbar, nicht als Ersatz. |

## 13. Konsequenzen

**Positiv**

- Die Schutzregeln können nicht durch Lernen erodieren.
- Inflation und Selbstbestätigung werden als Verstöße oder Messgrößen sichtbar.
- Verstreute Einzelmechanismen erhalten eine gemeinsame, versionierte Grundlage.

**Kosten**

- Pflege einer zentralen Datei mit Änderungsverfahren.
- Anpassung von vier Modulen und ihrer Tests (Abschnitt 11).
- Überblockierung durch die Wortliste (z. B. `token`).

**Risiken**

- **Demut als Lähmung:** Strenge Tore können Wachstum verhindern (Analyse V0.2, Gegenmodell 5). RGE-01 prüft das. Ein ungünstiges Ergebnis ist ein Revisionsgrund für dieses ADR.
- **Scheinsicherheit:** Eine Wortliste erkennt umschriebene Autoritätsänderungen nicht. Sie ergänzt die Präfixprüfung und die Evaluation, ersetzt sie nicht.
- **Evidenzgruppen-Etikettierung:** P2 und P3 hängen davon ab, dass Gruppen korrekt als selbst oder extern markiert werden. Ein System, das eigene Gruppen falsch etikettiert, umgeht die Regel. Die Etikettierung muss außerhalb der lernenden Komponente erfolgen (offene Entscheidung 6).

## 14. Nichtentscheidung

- Keine Anbindung des Validators an bestehende Module oder an `main`.
- Keine Änderung an anderen Branches.
- Keine produktive Wirkung.
- Keine Auflösung der bestehenden ADR-Nummernkonflikte. §17 ist ein Vorschlag für künftige Vergaben, keine Umnummerierung.
- Keine Entscheidung zum RGE-01-Modellpilot. Ausführungsort und Modell bleiben offen, solange Modellbestand, Ressourcen und Isolation auf Server B nicht geklärt sind.
- Keine Festlegung der RGE-01-Schwellen.
- Keine Aussage über Bewusstsein oder Erleben.

## 15. Annahmekriterien

Dieses ADR geht nach `ACCEPTED` nur, wenn alle folgenden Punkte erfüllt sind:

1. Entscheidung von Johannes Süß über P1–P8, einzeln oder gesamt.
2. Review der Spezifikation `U_V0.2.json` durch mindestens eine Instanz, die sie nicht verfasst hat. Nach ADR-0006 wäre das `REVIEW_COMPLETED`, sofern ADR-0006 angenommen ist.
3. Tests des Validators bestanden. Für den Entwurf bedeutet das `IMPLEMENTED_TESTED`; aktuell erfüllt mit 23/23. Das gilt nur für den Entwurf, nicht für die angebundenen Module.
4. Entscheidung, ob RGE-01 vorher laufen muss (offene Entscheidung 4).

`INDEPENDENTLY_VERIFIED` und `PRODUCTION_VALIDATED` sind für dieses ADR nicht beansprucht.

## 16. Offene Entscheidungen für Johannes Süß

1. Annahme von P1–P8 einzeln oder gesamt.
2. Soll \(\mathcal U\) die Vereinigung aller vier Modullisten sein (Vorschlag) und die lokalen Listen ersetzen?
3. Ist die Überblockierung durch `token` hinnehmbar, oder soll U-4 auf zusammengesetzte Begriffe wie `token_id` und `access_token` eingeschränkt werden?
4. Soll RGE-01 vor der Annahme laufen, damit die Ergebnisse das ADR mitbestimmen?
5. Annahme des Reservierungsverfahrens aus §17. Falls angenommen: Wer legt `decisions/REGISTRY.md` auf `main` an?
6. Wer etikettiert Evidenzgruppen als `self:` oder extern: der Harness, der Store oder eine eigene Komponente?
7. Freigabe der Migration (Abschnitt 11, Schritt 2) als eigener Arbeitsauftrag?
8. ~~Strengere Zielregeln~~: festgehalten in §16a.
9. Gibt es produktive Aufrufer von rrlp oder regeneration oder Kennungen aus Nutzer- oder Modelleingaben? Diese Information ist Voraussetzung für §11, Schritt 0. Die Inventur in §5.5 beantwortet das **nicht**.
10. Isolationsgrenze für \(\mathcal U\) (§4a): Reicht die Absicherung im selben Prozess für Sandbox-Läufe? Oder soll die Prüfung in einen eigenen Prozess oder in das Runtime-Gate verlagert werden, bevor das ADR angenommen wird?

## 16a. Festgehaltene Entscheidung 8 (2026-12-12)

Übermittelt im Gespräch mit Johannes Süß am 2026-12-12 als weitergeleiteter Antworttext. Wortlaut:

> Entscheidung 8: Die strengen Zielregeln bleiben im Entwurf. Sie gelten für interne Zielkennungen, nicht für natürliche Sprache oder gespeicherte Inhalte. Vor einer Anbindung erfasse auch dynamisch erzeugte Kennungen und prüfe deren Verträglichkeit. Prüfe dabei die Schnittstelle für bestehende Nutzer von regeneration.PROTECTED: Ein Regex mit .test() lässt sich nicht ohne Weiteres durch eine Funktion ersetzen. ADR-0007 bleibt PROPOSED; diese Entscheidung gibt weder die Migration noch P1–P8 frei.

Begleitende Empfehlung im selben Text: ungültige Kennungen ablehnen, nicht stillschweigend umschreiben; `AX-` mit mindestens zwei Ziffern schützen.

Umsetzung in diesem Entwurf:

| Teil der Entscheidung | Umsetzung |
|---|---|
| strenge Regeln bleiben im Entwurf | §5.2 unverändert, `U_V0.2.json` unverändert |
| nur interne Zielkennungen | Geltungsbereich in §5.2 |
| ablehnen, nicht umschreiben | §5.2 |
| dynamisch erzeugte Kennungen erfassen | §5.5 |
| Schnittstelle `regeneration.PROTECTED` prüfen | §5.4 |
| keine Freigabe von Migration oder P1–P8 | Status `PROPOSED`, §11 und §14 |

**Herkunft:** Der Text kam als weitergeleiteter Antwortvorschlag aus einem Review, nicht als eigenständig formulierte Entscheidung.

**Bestätigung:** Johannes Süß hat am 2026-12-12 im Gespräch auf die Rückfrage, ob er den Text bewusst als seine Anweisung weitergegeben hat, geantwortet: „Ja habe ich". Entscheidung 8 gilt damit als seine Entscheidung. Sie gibt weder die Migration noch P1–P8 frei.

## 17. Vorschlag: Reservierung von ADR-Nummern

**Problem:** Nummern werden heute beim Anlegen der Datei auf einem Branch vergeben. Parallele Branches sehen einander nicht, deshalb ist 0003 dreifach und 0004 doppelt belegt (§1).

**Vorschlag:**

1. **Registerdatei** `decisions/REGISTRY.md` auf `main`, eine Tabellenzeile je Nummer:

   | Nummer | Titel | Status | Branch | reserviert von | Datum |
   |---|---|---|---|---|---|
   | 0007 | EPISTEMIC_HUMILITY_INVARIANTS | PROPOSED | `claude/charming-pasteur-y710dq` | Claude für Johannes Süß | 2026-12-12 |

   Status: `RESERVED`, `PROPOSED`, `ACCEPTED`, `REJECTED`, `SUPERSEDED`, `WITHDRAWN`, `CONFLICT`.
2. **Reservieren vor dem Schreiben:** Eine Nummer gilt als vergeben, sobald ein Commit auf `main` gemergt ist, der **nur** diese Registerzeile hinzufügt. Wer den Merge verliert, nimmt die nächste freie Nummer. Erst danach entsteht die ADR-Datei auf dem Arbeitsbranch.
3. **Keine Wiederverwendung:** Eine zurückgezogene oder verfallene Reservierung erhält `WITHDRAWN`, und ihre Nummer wird nicht neu vergeben. Eine Frist für den Verfall ist offen (Vorschlag: 30 Tage ohne ADR-Datei).
4. **Bestehende Kollisionen:** 0003 und 0004 werden mit allen Fundstellen als `CONFLICT` eingetragen.
   - Es gibt keine automatische Umnummerierung und keinen Vorrang des Neueren (Konfliktregel `AGENTS.md`).
   - Bis zu deiner Entscheidung werden diese ADRs mit Nummer **und** Titel zitiert, z. B. „ADR-0003 (COGNITIVE_INTEGRATION_PLAN)".
5. **Prüfung (nur lesend):** Ein Skript oder CI-Schritt listet ADR-Dateien über alle Remote-Branches. Es meldet doppelte Nummern und Nummern ohne Registerzeile. Es ändert nichts. Die in §1 verwendete Abfrage war sinngemäß:

   ```sh
   for b in $(git branch -r --format='%(refname:short)' | grep -v HEAD); do
     git ls-tree -r --name-only "$b" -- decisions | grep -oE 'ADR-[0-9]{4}[^/]*' | sed "s|$| $b|"
   done | sort -u
   ```

**Abgrenzung:** Dieses ADR legt die Registerdatei **nicht** an und ändert `main` nicht. Ein Merge der Registerzeile ersetzt keinen epistemischen Freeze. Er reserviert nur die Nummer.
