"""nano.08 NER BIO-Tagger (averaged perceptron, greedy), Stdlib. Tokens = whitespace; Ausgabe label = 'TYP:text|...'."""
import re
def shape(w):
    s = re.sub("[A-Z]", "X", w); s = re.sub("[a-z]", "x", s); s = re.sub("[0-9]", "d", s); return re.sub(r"(.)\1+", r"\1\1", s)
def feats(toks, i, prev):
    w = toks[i]; lw = w.lower(); f = ["b", "w=" + lw, "sh=" + shape(w), "p3=" + lw[:3], "s3=" + lw[-3:], "s2=" + lw[-2:], "cap=" + str(w[:1].isupper()), "prev=" + prev, "st=" + str(i == 0)]
    for o in (-2, -1, 1, 2):
        j = i + o; ok = 0 <= j < len(toks); f.append(f"w{o}=" + (toks[j].lower() if ok else "<p>"))
        if o in (-1, 1): f.append(f"sh{o}=" + (shape(toks[j]) if ok else "<p>"))
    return f
def tag(toks, W, tags):
    out = []; prev = "<s>"
    for i in range(len(toks)):
        f = feats(toks, i, prev); best = max(tags, key=lambda t: (sum(W[t].get(x, 0.0) for x in f), t)); out.append(best); prev = best
    return out
def spans(tg):
    res = []; cur = None
    for i, t in enumerate(tg + ["O"]):
        if cur and not (t.startswith("I-") and t[2:] == cur[0]): res.append((cur[0], cur[1], i)); cur = None
        if t.startswith("B-") or (t.startswith("I-") and not cur): cur = (t[2:], i)
    return res
def infer(text, M):
    toks = text.split(); tg = tag(toks, M["w"], M["tags"]); return {"label": "|".join(f"{ty}:{' '.join(toks[a:b])}" for ty, a, b in spans(tg))}
