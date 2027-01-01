"""nano.03 Realtext (LR-Sum eng) extraktive Zusammenfassung, k=2, Stdlib. infer(text) -> {"label": "i,j", "sentences": [...]} (Satzindizes in Dokumentreihenfolge).
Modelle: weights.json {"PreSem": {...}, "RealBase": {...}} (frozen best = PreSem). Merkmale identisch zu nano-dev/realtext03/rt03.py (Paritaet im Build getestet)."""
import json, math, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import ls_parser as LSP
W = json.load(open(os.path.join(H, "weights.json")))
NEGCUE = {"not", "no", "never", "none", "nor", "neither", "without", "n't", "cannot", "nobody", "nothing"}
ENT_RE = re.compile(r"\b([A-Z][a-z]+|[A-Z]{2,})\b")
def sents(text): return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]
def words(s): return re.findall(r"\w+", s.lower())
def entities(s):
    ws = re.findall(r"[A-Za-z][\w'-]*", s); return {w.lower() for i, w in enumerate(ws) if i > 0 and ENT_RE.fullmatch(w)}
def base_feats(ss):
    ws = [words(s) for s in ss]; df = {}
    for w in ws:
        for x in set(w): df[x] = df.get(x, 0) + 1
    n = len(ss); out = []
    for i, w in enumerate(ws):
        cen = sum(df[x] - 1 for x in set(w)) / max(1, len(set(w)))
        out.append([1.0, cen, 1.0 if any(c.isdigit() for c in ss[i]) else 0.0, len(w) / 12.0, i / max(1, n - 1), 1.0 if i < 3 else 0.0])
    return out
def semrel_feats(ss):
    n = len(ss); ents = [entities(s) for s in ss]; allents = {}
    for E in ents:
        for e in E: allents[e] = allents.get(e, 0) + 1
    tot = sum(allents.values()); out = []
    for i, s in enumerate(ss):
        try: doc, _ = LSP.parse(s)
        except Exception: doc = None
        js = json.dumps(doc) if doc else ""; unc = float(doc.get("uncertainty", 0.0)) if doc else 0.0
        ws = words(s); neg = 1.0 if any(w in NEGCUE for w in ws) or "n't" in s.lower() else 0.0; E = ents[i]
        share = sum(1 for j in range(n) if j != i and ents[j] & E) / max(1, n - 1) if E else 0.0; cover = sum(allents[e] for e in E) / max(1, tot) if E else 0.0
        out.append([1.0 if doc else 0.0, 1.0 if '"op": "not"' in js else 0.0, 1.0 if '"op": "quant"' in js else 0.0, 1.0 if '"op": "said"' in js else 0.0, unc, neg, min(len(E), 5) / 5.0, share, cover, 1.0 if len(E) >= 2 else 0.0])
    return out
def infer(text, arm="PreSem"):
    ss = sents(text)
    if len(ss) <= 2: return {"label": ",".join(map(str, range(len(ss)))), "sentences": ss}
    m = W[arm]; F = base_feats(ss)
    if arm in ("PreSem", "RealSem"): F = [a + b for a, b in zip(F, semrel_feats(ss))]
    sc = [sum((x - mu) / sd * w for x, mu, sd, w in zip(f, m["mu"], m["sd"], m["w"])) for f in F]
    top = sorted(sorted(range(len(ss)), key=lambda i: (-sc[i], i))[:2]); return {"label": ",".join(map(str, top)), "sentences": [ss[i] for i in top]}
