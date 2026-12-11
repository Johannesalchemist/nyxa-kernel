"""nano.02 relationaler Arm R (v5), Stdlib-Inferenz. Getrennte Repraesentationen: Lexikon (kontextabhaengig), Operatoren (NEG/AFTER/SUBORD/NEUT), Negationsreichweite, KB-Klasse + Antonyme (autorenseitig)."""
import re
PUNCT = {".", "?", "!", ","}
def tok(t): return re.findall(r"[\wäöüßÄÖÜ]+|[?.!,]", t.lower())
def last_sentence(ts):
    ss, cur = [], []
    for x in ts:
        cur.append(x)
        if x in (".", "?", "!"): ss.append(cur); cur = []
    if cur: ss.append(cur)
    ss = [s for s in ss if any(t not in PUNCT for t in s)]
    return ss[-1] if ss else []
def cls_of(ts, M):
    for w in ts:
        if w in M["kb"]: return M["kb"][w]
    return None
def pol(w, cls, M):
    L = M["lex"]
    if cls is not None and f"{w}|{cls}" in L: return L[f"{w}|{cls}"]
    if w in M["ant"] and cls is not None and f"{M['ant'][w]}|{cls}" in L: return -L[f"{M['ant'][w]}|{cls}"]
    return L.get(f"{w}|None", 0)
def evaluate(ts, M):
    s = last_sentence(ts); cls = cls_of(s, M); ops = M["ops"]
    if any(ops.get(w) == "NEUT" for w in s): return "neu", 0
    for i, w in enumerate(s):
        if ops.get(w) == "SUBORD":
            comma = next((j for j in range(i, len(s)) if s[j] == ","), None); s = s[comma + 1:] if (i == 0 and comma is not None) else s[:i]; break
    for i, w in enumerate(s):
        if ops.get(w) == "AFTER": s = s[i + 1:]; break
    score, neg, n = 0, 0, 0
    for w in s:
        if ops.get(w) == "NEG": neg += 1; continue
        p = pol(w, cls, M)
        if p:
            n += 1
            for _ in range(neg): p = -1 if p == 1 else 0
            neg = 0; score += p
    return ("pos" if score > 0 else "neg" if score < 0 else "neu"), n
def infer(text, M): return {"label": evaluate(tok(text), M)[0]}
