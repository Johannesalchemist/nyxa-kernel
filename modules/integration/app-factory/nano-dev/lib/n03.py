"""nano.03 Extraktive Zusammenfassung: Satzscorer (logreg-Gewichte), waehlt top-k Saetze in Dokumentreihenfolge. Stdlib."""
import re
def sents(text): return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]
def words(s): return re.findall(r"\w+", s.lower())
def feats(ss, use_pos=True):
    ws = [words(s) for s in ss]; df = {}
    for w in ws:
        for x in set(w): df[x] = df.get(x, 0) + 1
    n = len(ss); out = []
    for i, w in enumerate(ws):
        cen = sum(df[x] - 1 for x in set(w)) / max(1, len(set(w)))  # wie viele andere Saetze teilen meine Woerter
        out.append([1.0, cen, 1.0 if any(c.isdigit() for c in ss[i]) else 0.0, len(w) / 12.0] + ([i / max(1, n - 1), 1.0 if i < 3 else 0.0] if use_pos else [0.0, 0.0]))
    return out
def select(ss, W, k=2, use_pos=True):
    F = feats(ss, use_pos); sc = [sum(a * b for a, b in zip(W, f)) for f in F]; top = sorted(range(len(ss)), key=lambda i: (-sc[i], i))[:k]; return sorted(top)
def infer(text, M): return {"label": ",".join(map(str, select(sents(text), M["w"], M["k"], True)))}
