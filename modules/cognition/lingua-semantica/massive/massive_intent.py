#!/usr/bin/env python3
"""MASSIVE v1.1 intent (60 classes), REAL data (CC BY 4.0; raw not in git; path via MASSIVE_DIR). CPU, stdlib multiclass averaged perceptron.
Arms: B_word (uni+bigram), B_char (char 2-4gram), controls BEFORE interpretation: worker_id-only, length-only, shuffled-labels. Transfer: train en->test de (zero-shot), train de->test de.
Leak check: same id across locales means translation family; en train ids and de test ids are checked for overlap. No LS arm here (LS parser has no intent semantics); reported as not applicable."""
import os, json, random, re, math, time, resource, hashlib
D = os.environ.get("MASSIVE_DIR", "/tmp/claude-0/data/massive/1.1/data")
def load(loc): return [json.loads(l) for l in open(os.path.join(D, loc + ".jsonl"), encoding="utf8")]
def wf(u):
    t = re.findall(r"\w+", u.lower()); return ["b"] + ["w:" + w for w in t] + ["g:" + a + "_" + b for a, b in zip(t, t[1:])]
def cf(u):
    s = f" {u.lower()} "; return ["b"] + [f"c{n}:" + s[i:i + n] for n in (2, 3, 4) for i in range(len(s) - n + 1)]
def train(X, Y, C, seed, epochs=5):
    rng = random.Random(seed); idx = {}; data = []
    for fs, y in zip(X, Y):
        for f in fs: idx.setdefault(f, len(idx))
        data.append(([idx[f] for f in fs], C.index(y)))
    W = [dict() for _ in C]; T = [dict() for _ in C]; step = 1
    for _ in range(epochs):
        rng.shuffle(data)
        for ft, y in data:
            sc = [sum(W[k].get(i, 0.0) for i in ft) for k in range(len(C))]; p = max(range(len(C)), key=lambda k: (sc[k], -k))
            if p != y:
                for i in ft:
                    for k, s in ((y, 1.0), (p, -1.0)): W[k][i] = W[k].get(i, 0.0) + s; T[k][i] = T[k].get(i, 0.0) + step * s
            step += 1
    A = [{i: W[k][i] - T[k].get(i, 0.0) / step for i in W[k]} for k in range(len(C))]
    return idx, A
def predict(M, C, fs):
    idx, A = M; ft = [idx[f] for f in fs if f in idx]; return C[max(range(len(C)), key=lambda k: (sum(A[k].get(i, 0.0) for i in ft), -k))]
def mf1(y, p, C):
    f = []
    for c in C:
        tp = sum(a == c and b == c for a, b in zip(y, p)); fp = sum(a != c and b == c for a, b in zip(y, p)); fn = sum(a == c and b != c for a, b in zip(y, p)); f.append(0 if tp == 0 else 2 * tp / (2 * tp + fp + fn))
    return sum(f) / len(C)
def main():
    en, de = load("en-US"), load("de-DE"); C = sorted({r["intent"] for r in en})
    sp = lambda rows, p: [r for r in rows if r["partition"] == p]
    leak = {"en_train_ids_in_de_test": len({r["id"] for r in sp(en, "train")} & {r["id"] for r in sp(de, "test")}), "en_train_ids_in_en_test": len({r["id"] for r in sp(en, "train")} & {r["id"] for r in sp(en, "test")})}
    out = {"data": "MASSIVE 1.1 (CC BY 4.0)", "n": {"en_train": len(sp(en, "train")), "en_test": len(sp(en, "test")), "de_train": len(sp(de, "train")), "de_test": len(sp(de, "test"))}, "n_intents": len(C), "leak_check": leak, "runs": []}
    ytr = [r["intent"] for r in sp(en, "train")]
    tests = {"en->en": (sp(en, "train"), sp(en, "test"), wf, cf), "de->de": (sp(de, "train"), sp(de, "test"), wf, cf), "en->de zero-shot": (sp(en, "train"), sp(de, "test"), wf, cf)}
    t0 = time.time()
    for name, (tr, te, f1, f2) in tests.items():
        yt = [r["intent"] for r in te]
        for seed in (1, 2, 3):
            for an, fn in (("B_word", f1), ("B_char", f2)):
                M = train([fn(r["utt"]) for r in tr], [r["intent"] for r in tr], C, seed); p = [predict(M, C, fn(r["utt"])) for r in te]
                out["runs"].append({"transfer": name, "seed": seed, "arm": an, "acc": round(sum(a == b for a, b in zip(yt, p)) / len(yt), 4), "macro_f1": round(mf1(yt, p, C), 4)})
    tr, te = sp(en, "train"), sp(en, "test"); yt = [r["intent"] for r in te]
    for cn, fn in (("CTRL_worker_id_only", lambda r: ["b", "wk:" + r["worker_id"]]), ("CTRL_length_only", lambda r: ["b", "len:" + str(min(len(r["utt"].split()), 30))])):
        M = train([fn(r) for r in tr], [r["intent"] for r in tr], C, 1); p = [predict(M, C, fn(r)) for r in te]; out["runs"].append({"transfer": "en->en", "seed": 1, "arm": cn, "acc": round(sum(a == b for a, b in zip(yt, p)) / len(yt), 4), "macro_f1": round(mf1(yt, p, C), 4)})
    sh = ytr[:]; random.Random(5).shuffle(sh); M = train([wf(r["utt"]) for r in tr], sh, C, 1); p = [predict(M, C, wf(r["utt"])) for r in te]; out["runs"].append({"transfer": "en->en", "seed": 1, "arm": "CTRL_shuffled_labels", "acc": round(sum(a == b for a, b in zip(yt, p)) / len(yt), 4), "macro_f1": round(mf1(yt, p, C), 4)})
    out["majority_acc_en_test"] = round(max(sum(y == c for y in yt) for c in C) / len(yt), 4); out["wall_s"] = round(time.time() - t0, 1); out["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1); print(json.dumps(out, indent=1))
main()
