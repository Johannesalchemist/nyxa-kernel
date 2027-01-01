# Nano.02 Sentiment — Qualifikation mit härterem Benchmark v3 (2026-12-11)

Dev/Shadow, lokal, CPU 1 Thread (numpy), 3 Seeds, ~10 s + ~57 s (LOCO), Peak-RSS 42/52 MiB, keine Kosten, kein Server B, keine Downloads. **Synthetisch; Spezifikation, Generator und Orakel stammen vom selben Autor (Claude). Keine Realweltleistung, kein Produktiv-GO.** Ergebnisse sind lokale Entwicklungsnachweise und noch nicht von Codex reproduziert.

Dateien: `nano02/nano02_v3.py`, `nano02/nano02_v3_loco.py`, `nano02/evidence_v3_local_20261211.json`, `nano02/evidence_v3_loco_20261211.json`. Reproduktion: `python3 nano02_v3.py > evidence_v3_local_20261211.json` (numpy ≥ 1.26; Daten-Hashes je Seed und Split in der Evidenz).

## Warum v3
v2 stand an der Decke (rule_neg 1,0; +0,05 nicht zeigbar). v3 prüft **kompositionale Generalisierung**: Konstruktionen (Negation, `never`/`nie`, Intensivierer, Abschwächer, `but`/`aber`, `although`/`obwohl`, Negationsreichweite „I don't think …", Distraktorsatz, Frage), die im Training fehlen, plus ungesehenes Polaritätslexikon, neue Nomen und neue Satzfamilien. Training enthält nur `plain` und einfache Negation `not`/`nicht` (Familien/Nomen disjunkt zum Test).

Arme: A Mehrheit · B Lexikonregel · C rule_neg (nur not/nicht/never/nie) · **D rule_spec = ORAKEL** (kennt alle Konstruktionen, Obergrenze, kein fairer Gegner) · E logreg Wort+Bigramm · F logreg + Zeichen-3..5-Gramme · G Hybrid (F + Regelmerkmale) · H gelerntes Lexikon + feste Kompositionsoperatoren (Operatoren von mir geschrieben, ebenfalls Spezifikationswissen). Hyperparameter nur auf Validation.

## Ergebnis (Accuracy, Mittel über Seeds 1–3; n je Set in der Evidenz)
| Set | n | A | B | C | D* | E | F | G | H |
|---|---|---|---|---|---|---|---|---|---|
| Training-nahe Konstruktionen, neue Familie/Nomen | 240 | 0.32 | 0.75 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| ungesehenes Lexikon (plain/neg) | 240 | 0.35 | 0.36 | 0.36 | 0.36 | 0.33 | 0.37 | 0.36 | 0.36 |
| `although`/`obwohl` | 120 | 0.38 | 0.32 | 0.32 | 1.00 | 0.69 | 0.70 | 0.33 | 1.00 |
| `but`/`aber` | 120 | 0.34 | 0.33 | 0.33 | 1.00 | 0.33 | 0.64 | 0.34 | 1.00 |
| Intensivierer / Abschwächer | 120+120 | 0.33 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Distraktorsatz | 120 | 0.33 | 0.00 | 0.00 | 1.00 | 0.30 | 0.65 | 0.00 | 1.00 |
| `never`/`nie` | 72 | 0.50 | 0.00 | 1.00 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 |
| Negationsreichweite | 72 | 0.50 | 0.00 | 0.00 | 1.00 | 0.17 | 0.50 | 0.00 | 1.00 |
| Frage | 72 | 0.00 | 0.00 | 0.00 | 1.00 | 0.01 | 0.00 | 0.00 | 1.00 |
| **Stress gepoolt, gesehenes Lexikon** | 480 | 0.31 | 0.42 | 0.42 | 1.00 | 0.57 | 0.72 | 0.43 | 1.00 |
| Stress gepoolt, ungesehenes Lexikon | 240 | 0.31 | 0.42 | 0.42 | 0.46 | 0.34 | 0.34 | 0.42 | 0.46 |
*D und H sind Spezifikationsorakel: Sie zeigen die Obergrenze bei bekannter Komposition, nicht Lernfähigkeit.

## LOCO (Leave-One-Construct-Out), Arm F, Accuracy
| Konstruktion | im Training gesehen | ausgelassen |
|---|---|---|
| although | 1.00 | 0.63 |
| but | 1.00 | 0.66 |
| dim | 1.00 | 0.92 |
| distr | 0.94 | 0.71 |
| intens | 1.00 | 0.91 |
| never | 1.00 | 0.42 |
| scope | 1.00 | 0.50 |
| question | 0.66 | 0.00 |

## Befunde
1. **Das alte Gütesignal war ein Deckeneffekt.** Auf Konstruktionen ohne Training fällt jeder gelernte Arm (E, F, G) auf 0,3–0,7 gepoolt; die einzige robuste Komponente ohne Training sind die Regeln für genau die Konstruktionen, für die sie geschrieben wurden (C bei `never`).
2. **Kein gelerntes Nano.02-Modell zeigt kompositionale Übertragung.** Wird eine Konstruktion gesehen, ist sie fast perfekt lernbar (LOCO „gesehen" 0,94–1,0); fehlt sie, bricht das Modell ein (0,0–0,92). Das Modell lernt Konstruktionsmuster, keine Operatoren. Ausnahme `dim`/`intens` (Polarität bleibt erhalten, Wortmerkmale reichen).
3. **Das Lexikon ist der zweite Engpass:** ungesehene Polaritätswörter liegen bei Zufall (0,33–0,37) für ALLE Arme, auch für H. Ohne vortrainierten Prior (nicht lokal verfügbar) ist das auf CPU ohne Pretraining nicht lösbar; morphologische Hinweise (F) helfen kaum (0,37).
4. **Gelerntes Lexikon + feste Operatoren (H)** erreicht die Orakelwerte, aber nur weil die Operatoren aus der Spezifikation stammen. Das stützt die Hypothese „Struktur + gelerntes Lexikon", **belegt sie nicht**: H ist von D nicht unabhängig.
5. **Bewertung:** Nano.02 bleibt `QUALIFIED_NATURAL` **nur im eng begrenzten Sinn** (plain + einfache Negation, gesehenes Lexikon; Decke). Die v3-Evidenz bestätigt keine Erweiterung der Qualifikation; sie zeigt, dass ein Modellvorteil über Regeln im Konstruktionsholdout **nicht** vorliegt (Gate: Modell ≥ beste Regel + 0,05 auf gepooltem Stress: F 0,72 > C 0,42, aber D = 1,0 und H = 1,0; ohne unabhängigen Holdout ist das kein belastbares GO). **Keine Produktionsfreigabe.**

## Messartefakte und Einschränkungen (offen benannt)
- Generator, Konventionen (`not+neg → neu`, `never+neg → neu`) und Orakel vom selben Autor; keine unabhängige Annotation. Unabhängige Paraphrasen/Annotation durch Codex steht aus.
- In einer Zwischenversion verhungerten `never`/`scope` auf n=2 (Labelzyklus ohne erzeugbares Label); behoben (`FEASIBLE`), die Zwischenwerte sind verworfen und nicht berichtet. Ein Assert (n ≥ 48 je Set) verhindert das Verhungern jetzt; die tatsächlichen n stehen in der Evidenz.
- 3 Seeds, jeweils Set-n 72–480; Konfidenzintervalle in der Evidenz (Wilson), keine Mehrfachtestkorrektur.

## Nächste Schritte (alle lokal, kostenfrei)
1. Codex reproduziert v3 und schreibt unabhängige Paraphrasen je Konstruktion (≥ 20 pro Konstruktion/Sprache, ohne Kenntnis der Regeln).
2. Curriculum-Arm: Training mit allen Konstruktionen außer einer pro Lauf ist die LOCO-Grenze; als Gate für ein später „kompositionales" Modell gilt: Held-out-Konstruktion ≥ 0,85 ohne Regelmerkmale.
3. Lexikonabdeckung nur über einen lizenzgeklärten vortrainierten Prior (z. B. kleine Wortvektoren, Quelle/Lizenz/SHA vorab) oder reale Polaritätsdaten (GermEval-Passport vorhanden) — Owner-Entscheid, kein Download ohne Passport.
4. Verbund-Frage (Nano.02 + Struktur/LS): gehört zu RFI-02, nicht zu RFI-01.

Installierbares Entwicklungsartefakt: `nano-artifacts/nano02-sentiment-hybrid-dev1` (Status `DEV_ARTEFACT`, Produktion NO-GO, Grenzen im Manifest).
