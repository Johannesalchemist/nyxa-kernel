# PREREG Nano.02 v6 (2026-12-11, VOR dem ersten Modelllauf; Auftrag "NYXA – Cognitive Research: naechste Iteration", Punkt 2)

Generator `nano02_v6_gen.py`, Modelle `nano02_v6.py`, Audit `nano02_v6_audit.py`. Seeds 21, 22, 23 (neu). Das v5-Ergebnis (NOT_QUALIFIED nach Posthoc-Befund) bleibt unveraendert.
## Aenderungen gegenueber v5 (aus dem v5-Posthoc-Audit auf Trainings-/Testfamilien-Struktur, nicht aus Modellergebnissen von v6)
1. **Nomenklassen-Shortcut beseitigt:** jede Klasse traegt in Training UND Test beide Adjektive ihrer Achse (long/short fuer TIME, LASTING; loud/quiet fuer MACHINE, LEISURE; de analog), 50/50. Label = XOR(Klasse, Adjektiv): weder Klasse noch Adjektiv allein sagt das Label voraus (im Audit bestaetigt: 0,5 = Mehrheitsrate).
2. **F3b/F3c bedeutungsvoll neu:** ungesehene Adjektive sind **Synonyme** der Trainingsadjektive (extended/brief/noisy/silent; ausgedehnt/knapp/geraeuschvoll/lautlos). Die Synonymrelation `KB_SYN` ist **autorenseitig geliefert** (wie Antonyme/Nomenklassen); R leitet die Polaritaet des ungesehenen Wortes aus dem gelernten Trainingsadjektiv ab. Das ist die einzige Modellaenderung (R.pol). Ohne KB ist F3b/c unloesbar (Ablation).
3. F3a = ungesehene Nomen + Trainingsadjektive; F3b = Trainingsnomen + ungesehene Adjektive; F3c = beides ungesehen. n: F3a ≈ 160, F3b ≈ 280, F3c ≈ 160 (je Seed, eindeutige Saetze; Wilson berichtet).
4. Neuer Kontrollarm **D3** = handgeschriebene Regeln D2 **plus dieselbe Synonymrelation** (KB-Kontrolle). Zeigt, ob R mehr kann als die KB allein. D3 gehoert nicht zu den Gate-Vergleichsarmen (G1/G4: N1, N2, D1, D2), aber ein Ergebnis R ≤ D3 wird im Bericht als "kein Vorteil ueber KB-Regeln" ausgewiesen und begrenzt die Aussage.
## Gates (verbindlich, vor Lauf; G1–G3 wie v4/v5, G4/G5 NEU und strenger)
G0 F0 ≥ 0,95. G1 gepoolt F1+F2+F3a+F3b+F3c: R oder H ≥ bester von N1/N2/D1/D2 + 0,10, Wilson-Untergrenze von R > bester Vergleichspunkt, alle 3 Seeds. G2 KB-Ablation senkt gepooltes F3abc um ≥ 0,2; Operatoren-Ablation senkt F1 oder F2 um ≥ 0,2. G3 R ≤ 64 KiB, ≤ 120 s CPU, ≤ 512 MiB.
**G4 (F3b/c verbindlich):** in JEDER der Familien F3a, F3b, F3c einzeln: R ≥ bester von N1/N2/D1/D2 + 0,10 UND Wilson-Untergrenze von R ≥ 0,70, in allen 3 Seeds.
**G5 Shortcut-Gate:** Audit `evidence_v6_shortcut_audit_20261211.json` mit Merkmal Nomenklasse, Adjektiv, Nomen, Rahmen, (Klasse, Funktionswort): 0 Verletzungen (≤ In-Familie-Mehrheit + 0,10) auf F1, F2, F3a–c. **Ergebnis: 0 Verletzungen in allen 3 Seeds (vor Modelllauf).** Wird nach dem Lauf ein weiterer Shortcut gefunden, gilt wie bei v5: Status NOT_QUALIFIED (strenger als das Gate).
Ergebnis `DEV_QUALIFIED_SYNTHETIC` nur bei G0–G5; sonst `NOT_QUALIFIED`. F4, F6 berichtet, nicht gegated.
## Grenzen
Generator, KB, Gold vom selben Autor ("Autor-Holdout"); KB_SYN ist autorenseitig; "synthetisch qualifiziert" ist weder Produktivqualifikation noch Beleg fuer natuerliche Texte. Keine unabhaengige Reproduktion durch Codex.
