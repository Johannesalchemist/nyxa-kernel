#!/usr/bin/env python3
"""Shortcut-Audit fuer Generatoren (Pflicht-Gate fuer v-next): Wie gut sagen triviale Teil-Merkmale das Label voraus? Ausgabe JSON.
Regel fuer neue Generatoren (siehe PREREG-NANO-NEXT): jedes triviale Merkmal-Modell <= Mehrheitsklasse + 0,10 auf den Holdouts."""
import json, os, random, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "lib"))
import slots as S, n09, n03
def majority_acc(y_tr, y_te):
    m = max(set(y_tr), key=y_tr.count); return round(sum(v == m for v in y_te) / len(y_te), 3)
def table_acc(f_tr, y_tr, f_te, y_te):
    d = {}
    for f, y in zip(f_tr, y_tr): d.setdefault(f, []).append(y)
    best = {f: max(set(v), key=v.count) for f, v in d.items()}; m = max(set(y_tr), key=y_tr.count)
    return round(sum(best.get(f, m) == y for f, y in zip(f_te, y_te)) / len(y_te), 3)
out = {}
for seed in (1, 2, 3):
    r = random.Random(seed + 40); tr = S.mk9(r, S.TR, S.REL_TRAIN, 1500); ytr = [l for _, l in tr]; res = {}
    typ = lambda t: "%s_%s" % n09.parse(t)[:2]; first = lambda t: " ".join(n09.parse(t)[2][n09.parse(t)[3] + 1:n09.parse(t)[4]]).split(" ")[0] if n09.parse(t)[4] - n09.parse(t)[3] > 1 else "<none>"
    for k, spec in list(S.H9.items()) + [("in_dist", S.REL_TRAIN)]:
        te = S.mk9(r, S.TR, spec, 200); yte = [l for _, l in te]
        res[k] = {"majority": majority_acc(ytr, yte), "type_pair_only": table_acc([typ(t) for t, _ in tr], ytr, [typ(t) for t, _ in te], yte)}
    out.setdefault("nano09_relation", {})[f"seed{seed}"] = res
    rr = random.Random(seed + 70); tr3 = S.gen03(rr, 800); te3 = {"in_dist": S.gen03(rr, 300), "pos_holdout": S.gen03(rr, 300, [5, 6, 7])}; r3 = {}
    for k, docs in te3.items():
        def feat(docs_, fn):  # Satzebene
            X = []; Y = []
            for t, g in docs_:
                ss = n03.sents(t)
                for i, s in enumerate(ss): X.append(fn(i, s)); Y.append(1 if i in g else 0)
            return X, Y
        fns = {"digit_only": lambda i, s: any(c.isdigit() for c in s), "position_only": lambda i, s: i, "length_only": lambda i, s: len(s.split()) // 2}
        r3[k] = {}
        for nm, fn in fns.items():
            Xa, Ya = feat(tr3, fn); Xb, Yb = feat(docs, fn); d = {}
            for x, y in zip(Xa, Ya): d.setdefault(x, []).append(y)
            # top-2 pro Dokument nach Tabellenwahrscheinlichkeit
            p = {x: sum(v) / len(v) for x, v in d.items()}; hit = 0; n = 0
            for t, g in docs:
                ss = n03.sents(t); sc = [p.get(fn(i, s), 0.0) for i, s in enumerate(ss)]; top = sorted(range(len(ss)), key=lambda i: (-sc[i], i))[:2]; hit += len(set(top) & set(g)) / 2; n += 1
            r3[k][nm] = round(hit / n, 3)
    out.setdefault("nano03_summary", {})[f"seed{seed}"] = r3
print(json.dumps(out, indent=1, sort_keys=True))
