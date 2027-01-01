#!/usr/bin/env python3
"""nano.02 Fehleranalyse (lokal, synthetisch). Hyperparameter NUR auf Validation; Holdouts nur zur Bewertung. Keine Gate-Absenkung."""
import json, sys, nano02 as n

def confusion(y, p):
    return {a: {b: sum(1 for u, v in zip(y, p) if u == a and v == b) for b in n.LABELS} for a in n.LABELS}

def evaluate(seed, lr=0.2, epochs=12, l2=1e-5):
    d = n.generate(seed); W = n.train_lr(d["train"], seed, epochs, lr, l2)
    out = {"val_f1": None, "subsets": {}}
    y = [r["label"] for r in d["val"]]; out["val_f1"] = n.metrics(y, [n.lr_predict(W, r["text"]) for r in d["val"]])["macro_f1"]
    for s in ("test", "ho_unseen", "ho_negation", "ho_mixed"):
        y = [r["label"] for r in d[s]]
        out["subsets"][s] = {"logreg": n.metrics(y, [n.lr_predict(W, r["text"]) for r in d[s]])["macro_f1"],
                             "rule": n.metrics(y, [n.rule_predict(r["text"], False) for r in d[s]])["macro_f1"],
                             "rule_neg": n.metrics(y, [n.rule_predict(r["text"], True) for r in d[s]])["macro_f1"]}
    if seed == 1:
        out["confusion_ho_unseen_logreg"] = confusion([r["label"] for r in d["ho_unseen"]], [n.lr_predict(W, r["text"]) for r in d["ho_unseen"]])
        out["confusion_ho_negation_logreg"] = confusion([r["label"] for r in d["ho_negation"]], [n.lr_predict(W, r["text"]) for r in d["ho_negation"]])
    return out

if __name__ == "__main__":
    grid = [(lr, ep, l2) for lr in (0.05, 0.2, 0.5) for ep in (6, 12, 24) for l2 in (1e-5, 1e-3)]
    best = max(grid, key=lambda g: evaluate(1, *g)["val_f1"])       # Auswahl nur nach Validation, Seed 1
    seeds = {s: evaluate(s, *best) for s in (1, 2, 3, 4, 5)}
    print(json.dumps({"best_by_val": {"lr": best[0], "epochs": best[1], "l2": best[2]}, "seeds": seeds}, indent=1))
