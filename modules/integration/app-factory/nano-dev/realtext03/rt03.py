#!/usr/bin/env python3
"""Nano.03 Realtext (LR-Sum eng): Bibliothek. Siehe PREREG-NANO03-REALTEXT-20261211.md. CPU, 1 Thread, numpy. Keine Netz-/Schreibzugriffe ausser Cache-Verzeichnis."""
import hashlib, json, math, os, re, sys, random
from collections import Counter
import numpy as np
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(H, "..")); sys.path.insert(0, os.path.join(H, "..", "lib")); sys.path.insert(0, os.path.join(H, "../../../../cognition/lingua-semantica"))
import n03, slots as S, ls_parser as LSP
import pyarrow.parquet as pq
DATA = "/home/user/data-nano03/lrsum-eng"; CACHE = "/home/user/data-nano03/cache"; os.makedirs(CACHE, exist_ok=True)
SHA = {"train": "2df16925911f6c0df1e39091509fcc1881cf7f810165a65ba83921ee30f447f2", "validation": "a1952d57879f7e22d0fd986cbf52aedb7d68ff3fb542b8012a5702864a3e3e0c", "test": "28ecfe90eea70859e7e2de387580f5a39722a2ec2f1952252c1ce2a4b52dd18e"}
def sha_file(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
def load(split):
    p = f"{DATA}/{split}.parquet"; assert sha_file(p) == SHA[split], split; return pq.read_table(p).to_pylist()
def toks(s): return re.findall(r"\w+", s.lower())
STOP = set("the a an of to in and or for on at by with from as is are was were be been it its this that these those he she they his her their we you i not no has have had will would can could said says say also but than then so if about after before over into more most than who whom which what when where while there here".split())
NEGCUE = {"not", "no", "never", "none", "nor", "neither", "without", "n't", "cannot", "nobody", "nothing"}
# ---------- Datenqualitaet ----------
def norm_hash(t): return hashlib.sha1(re.sub(r"[^a-z0-9]", "", t.lower()).encode()).hexdigest()
def shingles(t, n=8):
    w = toks(t); return {hash(" ".join(w[i:i + n])) & 0xFFFFFFFF for i in range(max(0, len(w) - n + 1))}
def sampled(t, mod=8): return {h for h in shingles(t) if h % mod == 0}
# ---------- Orakel / Metriken ----------
def rf1(sel, ref):
    a, b = toks(sel), toks(ref)
    if not a or not b: return 0.0
    o = sum((Counter(a) & Counter(b)).values()); return 0.0 if o == 0 else 2 * o / (len(a) + len(b))
def oracle(ss, ref, k=2):
    chosen, cur = [], 0.0
    for _ in range(k):
        best, bv = None, cur
        for i in range(len(ss)):
            if i in chosen: continue
            v = rf1(" ".join(ss[j] for j in sorted(chosen + [i])), ref)
            if v > bv: best, bv = i, v
        if best is None: break
        chosen.append(best); cur = bv
    return sorted(chosen)
def ngr(w, n): return Counter(zip(*[w[i:] for i in range(n)]))
def f_from(o, a, b): return 0.0 if o == 0 or a == 0 or b == 0 else 2 * (o / a) * (o / b) / ((o / a) + (o / b))
def lcs(a, b):
    if not a or not b: return 0
    prev = [0] * (len(b) + 1)
    for x in a:
        cur = [0]
        for j, y in enumerate(b): cur.append(prev[j] + 1 if x == y else max(prev[j + 1], cur[j]))
        prev = cur
    return prev[-1]
ENT_RE = re.compile(r"\b([A-Z][a-z]+|[A-Z]{2,})\b")
def entities(s):
    ws = re.findall(r"[A-Za-z][\w'-]*", s); out = set()
    for i, w in enumerate(ws):
        if i > 0 and ENT_RE.fullmatch(w): out.add(w.lower())
    return out
def doc_metrics(ss, sel, ref):
    text = " ".join(ss[i] for i in sel); a, b = toks(text), toks(ref); m = {}
    m["r1"] = f_from(sum((Counter(a) & Counter(b)).values()), len(a), len(b))
    m["r2"] = f_from(sum((ngr(a, 2) & ngr(b, 2)).values()), max(0, len(a) - 1), max(0, len(b) - 1))
    m["rl"] = f_from(lcs(a, b), len(a), len(b))
    cw = [w for w in b if w not in STOP]; ca = set(a); m["content_recall"] = sum(w in ca for w in cw) / len(cw) if cw else float("nan")
    m["r1_recall"] = sum((Counter(a) & Counter(b)).values()) / len(b) if b else float("nan")
    if len(sel) == 2:
        s1, s2 = set(toks(ss[sel[0]])), set(toks(ss[sel[1]])); m["redundancy"] = len(s1 & s2) / max(1, len(s1 | s2))
    else: m["redundancy"] = float("nan")
    n = len(ss); m["pos_mean"] = sum(i / max(1, n - 1) for i in sel) / max(1, len(sel)); m["first_sent"] = float(0 in sel); m["in_first3"] = sum(i < 3 for i in sel) / max(1, len(sel))
    re_ = entities(ref) | {w.lower() for w in re.findall(r"\b[A-Z]{2,}\b", ref)}; m["entity_recall"] = sum(e in ca for e in re_) / len(re_) if re_ else float("nan")
    pairs = [(x, y) for x in sorted(re_) for y in sorted(re_) if x < y]
    if pairs:
        sets = [set(toks(ss[i])) for i in sel]; m["relation_kept"] = sum(any(x in s and y in s for s in sets) for x, y in pairs) / len(pairs)
    else: m["relation_kept"] = float("nan")
    refneg = any(w in NEGCUE for w in b) or "n't" in ref.lower() or bool(re.search(r"\w n't\b|\bn't\b", ref.lower()))
    m["neg_doc"] = float(refneg); m["neg_kept"] = float(any(w in NEGCUE for w in a) or "n't" in text.lower()) if refneg else float("nan")
    nums = [w for w in b if w.isdigit()]; m["number_recall"] = sum(w in ca for w in nums) / len(nums) if nums else float("nan")
    return m
# ---------- Merkmale ----------
def base_feats(ss, use_pos=True): return np.array(n03.feats(ss, use_pos), dtype=float)
def semrel_feats(ss):
    n = len(ss); ents = [entities(s) for s in ss]; allents = Counter(e for E in ents for e in E); out = []
    for i, s in enumerate(ss):
        try: doc, _ = LSP.parse(s)
        except Exception: doc = None
        js = json.dumps(doc) if doc else ""
        ok = 1.0 if doc else 0.0; unc = float(doc.get("uncertainty", 0.0)) if doc else 0.0
        ws = toks(s); neg = 1.0 if any(w in NEGCUE for w in ws) or "n't" in s.lower() else 0.0
        E = ents[i]; share = sum(1 for j in range(n) if j != i and ents[j] & E) / max(1, n - 1) if E else 0.0
        cover = sum(allents[e] for e in E) / max(1, sum(allents.values())) if E else 0.0
        out.append([ok, 1.0 if '"op": "not"' in js else 0.0, 1.0 if '"op": "quant"' in js else 0.0, 1.0 if '"op": "said"' in js else 0.0, unc, neg, min(len(E), 5) / 5.0, share, cover, 1.0 if len(E) >= 2 else 0.0])
    return np.array(out, dtype=float)
SEM_NAMES = ["ls_parsed", "ls_not", "ls_quant", "ls_said", "ls_uncertainty", "neg_cue", "n_entities", "entity_centrality", "entity_coverage", "has_entity_pair"]
def pos_only(ss): b = base_feats(ss, True); return b[:, [0, 4, 5]]
def build(ss, kind):
    if kind == "base": return base_feats(ss, True)
    if kind == "base_nopos": return base_feats(ss, False)
    if kind == "sem": return np.hstack([base_feats(ss, True), semrel_feats(ss)])
    if kind == "sem_nopos": return np.hstack([base_feats(ss, False), semrel_feats(ss)])
    if kind == "posonly": return pos_only(ss)
    raise ValueError(kind)
# ---------- Logreg (numpy, minibatch Adam, L2) ----------
class LR:
    def __init__(self, d, seed): self.w = np.random.default_rng(seed).normal(0, 0.01, d); self.mu = np.zeros(d); self.sd = np.ones(d)
    def std(self, X): return (X - self.mu) / self.sd
    def fit(self, X, y, l2, seed, epochs=12, lr=0.05, bs=512, init=None, norm=None):
        if norm is not None: self.mu, self.sd = norm
        else: self.mu = X.mean(0); self.sd = X.std(0); self.sd[self.sd < 1e-6] = 1.0; self.mu[0] = 0.0; self.sd[0] = 1.0
        Z = self.std(X)
        if init is not None: self.w = init.copy()
        rng = np.random.default_rng(seed); m = np.zeros_like(self.w); v = np.zeros_like(self.w); t = 0; n = len(y)
        for ep in range(epochs):
            idx = rng.permutation(n)
            for s in range(0, n, bs):
                b = idx[s:s + bs]; p = 1 / (1 + np.exp(-np.clip(Z[b] @ self.w, -30, 30))); g = Z[b].T @ (p - y[b]) / len(b) + l2 * self.w; t += 1
                m = 0.9 * m + 0.1 * g; v = 0.999 * v + 0.001 * g * g; self.w -= lr * (m / (1 - 0.9 ** t)) / (np.sqrt(v / (1 - 0.999 ** t)) + 1e-8)
        return self
    def score(self, X): return self.std(X) @ self.w
def select_top(scores, k=2): return sorted(sorted(range(len(scores)), key=lambda i: (-scores[i], i))[:k])
def topic(title, text):
    s = (title + " " + text[:400]).lower()
    for name, kws in [("conflict_security", "war army military troops attack missile killed bomb terror police"), ("politics_government", "president minister government election parliament senate congress law court vote"),
                      ("economy_business", "economy economic market trade bank inflation price oil company business"), ("health_science", "health virus covid vaccine disease hospital scientists climate study"), ("sports_culture", "sport football olympic team match film music art festival")]:
        if sum(w in s for w in kws.split()) >= 2: return name
    return "other"
def doc_id_num(r):
    m = re.search(r"_(\d+)$", r["id"]); return int(m.group(1)) if m else 0
