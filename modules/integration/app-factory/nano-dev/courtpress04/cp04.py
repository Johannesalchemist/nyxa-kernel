#!/usr/bin/env python3
"""CourtPressGER-04: Bibliothek + Stufen prep/dev/test. Siehe PREREG-COURTPRESS04-20261212.md.
RESEARCH_ONLY_UNCLEARED: Datenlizenz ungeklaert; keine Texte in Logs/Reports, nur Statistik. CPU, numpy."""
import csv, glob, hashlib, json, math, os, random, re, sys, time
from collections import Counter, defaultdict
import numpy as np
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(H, "..", "realtext03")); sys.path.insert(0, os.path.join(H, "..")); sys.path.insert(0, os.path.join(H, "..", "lib"))
sys.path.insert(0, os.path.join(H, "../../../../cognition/lingua-semantica"))
import rt03
import ls_parser as LSP
csv.field_size_limit(10 ** 9)
DATA = "/home/user/data-courtpressger/hf-german-courts"; CACHE = "/home/user/data-courtpressger/cache"; os.makedirs(CACHE, exist_ok=True)
ART = os.path.join(H, "..", "..", "nano-artifacts-courtpressger"); K = 5
SPL = {"train": "train", "validation": "val", "test": "test"}
NEG = {"nicht", "kein", "keine", "keinen", "keinem", "keiner", "keines", "ohne", "nie", "niemals", "weder", "nichts"}
CUES = {"revision", "berufung", "klage", "beschwerde", "aufgehoben", "zurückgewiesen", "verworfen", "stattgegeben", "unbegründet", "unzulässig", "begründet", "verfassungswidrig", "anspruch", "entscheidung"}
STOPDE = set("der die das den dem des ein eine einen einem einer eines und oder aber auch als bei mit von zu zum zur im in ist sind war waren wird werden wurde wurden hat haben hatte hatten nicht sich es sie er wir ihr auf an für aus nach über um vor durch dass daß wenn dann so nur noch schon sein seine ihre dieser diese dieses diesem diesen kann können soll sollen muss müssen".split())
ABBR = ["Abs", "Nr", "Art", "Rn", "vgl", "bzw", "ggf", "z.B", "u.a", "d.h", "usw", "ca", "S", "Az", "Urt", "Beschl", "Rdnr", "Aufl", "BGB", "StGB", "Bd", "str", "Dr", "Prof", "i.V.m", "i.S.d", "sog", "etc", "BGBl", "ZPO", "StPO", "Anm", "Buchst", "Ziff", "lit"]
ABBR_RE = re.compile(r"\b(" + "|".join(re.escape(a) for a in ABBR) + r")\.")
def sha_file(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
def load_split(split):
    sums = dict(l.split("  ", 1)[::-1] for l in open(f"{DATA}/SHA256SUMS").read().splitlines() if l.strip())
    out = []
    for f in sorted(glob.glob(f"{DATA}/*_{SPL[split]}.csv")):
        assert sha_file(f) == sums[os.path.basename(f)], f
        court = os.path.basename(f).rsplit("_", 1)[0]
        for r in csv.DictReader(open(f, newline="", encoding="utf-8")): out.append({"id": f"{court}:{r['id']}", "court": court, "summary": r["summary"], "judgement": r["judgement"]})
    return out
HDR = re.compile(r"^\s*(Ausgabejahr|Erscheinungsdatum|Nr\.?\s*\d|Pressemitteilung\s+Nr)", re.I)
def clean_ref(s): return "\n".join(l.strip() for l in s.splitlines() if l.strip() and not HDR.match(l))
def sentences(j):
    out = []
    for para in j.splitlines():
        p = para.strip()
        if not p or len(p.split()) < 2: continue
        p = ABBR_RE.sub(lambda m: m.group(1).replace(".", "§") + "§", p); p = re.sub(r"(\d)\.(?=\s*\d)", r"\1§", p); p = re.sub(r"\b(\d{1,2})\.\s+(?=[A-ZÄÖÜ0-9])", r"\1§ ", p)
        for s in re.split(r"(?<=[.!?])\s+(?=[A-ZÄÖÜ„\"(§0-9])", p):
            s = s.replace("§", ".").strip(); n = len(s.split())
            if 5 <= n <= 100: out.append(s)
    return out
def toks(s): return re.findall(r"\w+", s.lower())
def content(ts): return [w for w in ts if w not in STOPDE and len(w) > 2]
# ---------- Dedup ----------
def norm_hash(t): return hashlib.sha1(re.sub(r"\W", "", t.lower()).encode()).hexdigest()
def sampled(t, mod=8, n=8):
    w = toks(t); return {h for h in ({hash(" ".join(w[i:i + n])) & 0xFFFFFFFF for i in range(max(0, len(w) - n + 1))}) if h % mod == 0}
# ---------- Orakel ----------
def oracle(sent_toks, ref_toks, k=K):
    ref = Counter(ref_toks); sel = Counter(); ov = 0; ls = 0; lr_ = len(ref_toks); chosen = []; cur = 0.0
    if lr_ == 0: return chosen
    cs = [Counter(t) for t in sent_toks]
    for _ in range(k):
        best, bv, bov = None, cur, 0
        for i, c in enumerate(cs):
            if i in chosen or not sent_toks[i]: continue
            d = sum(min(sel[w] + n, ref[w]) - min(sel[w], ref[w]) for w, n in c.items() if w in ref)
            o = ov + d; ln = ls + len(sent_toks[i]); v = 2 * o / (ln + lr_) if o else 0.0
            if v > bv: best, bv, bov = i, v, o
        if best is None: break
        chosen.append(best); cur = bv; ov = bov; ls += len(sent_toks[best]); sel.update(cs[best])
    return sorted(chosen)
# ---------- Merkmale ----------
def feats(ss):
    n = len(ss); T = [toks(s) for s in ss]; C = [content(t) for t in T]; df = Counter(w for c in C for w in set(c)); tf = Counter(w for c in C for w in c); tot = max(1, sum(tf.values()))
    head = set(w for c in C[:5] for w in c); out = []
    for i, (s, t, c) in enumerate(zip(ss, T, C)):
        cen = sum(tf[w] / tot for w in c) / max(1, len(c)); ho = len(set(c) & head) / max(1, len(set(c)))
        out.append([1.0, i / max(1, n - 1), math.log1p(i) / 6.0, len(t) / 50.0, 1.0 if re.search(r"\d", s) else 0.0, 1.0 if "§" in s or "Art." in s else 0.0,
                    1.0 if any(w in NEG for w in t) else 0.0, cen * 100.0, ho, sum(w in CUES for w in t) / 3.0])
    return np.array(out, dtype=float)
FN = ["bias", "pos_rel", "pos_log", "len", "has_num", "has_para", "neg", "centroid", "head_overlap", "cue"]
def ls_feats(ss):
    out = []
    for s in ss:
        try: doc, _ = LSP.parse(s)
        except Exception: doc = None
        js = json.dumps(doc) if doc else ""
        out.append([1.0 if doc else 0.0, 1.0 if '"op": "not"' in js else 0.0, float(doc.get("uncertainty", 0.0)) if doc else 0.0, 1.0 if '"op": "quant"' in js else 0.0])
    return np.array(out, dtype=float)
def build(F, L, kind):
    if kind == "posonly": return F[:, [0, 1, 2, 3]]
    if kind == "base": return F
    if kind == "sem": return np.hstack([F, L])
    raise ValueError(kind)
def select_top(sc, k=K): return sorted(sorted(range(len(sc)), key=lambda i: (-sc[i], i))[:k])
def textrank(ss, k=K, d=0.85, it=30):
    S = [set(content(toks(s))) for s in ss]; n = len(S)
    if n <= k: return list(range(n))
    W = np.zeros((n, n))
    for i in range(n):
        for j in range(i + 1, n):
            u = len(S[i] | S[j]); w = len(S[i] & S[j]) / u if u else 0.0; W[i, j] = W[j, i] = w
    rs = W.sum(1); rs[rs == 0] = 1.0; P = W / rs[:, None]; r = np.ones(n) / n
    for _ in range(it): r = (1 - d) / n + d * P.T @ r
    return select_top(r, k)
# ---------- Metriken ----------
def doc_metrics(ss, sel, ref):
    text = " ".join(ss[i] for i in sel); a, b = toks(text), toks(ref); m = {}
    m["r1"] = rt03.f_from(sum((Counter(a) & Counter(b)).values()), len(a), len(b))
    m["r2"] = rt03.f_from(sum((rt03.ngr(a, 2) & rt03.ngr(b, 2)).values()), max(0, len(a) - 1), max(0, len(b) - 1))
    m["rl"] = rt03.f_from(rt03.lcs(a[:400], b[:800]), min(len(a), 400), min(len(b), 800))
    cw = content(b); ca = set(a); m["content_recall"] = sum(w in ca for w in cw) / len(cw) if cw else float("nan")
    sets = [set(content(toks(ss[i]))) for i in sel]; pr = [(x, y) for x in range(len(sets)) for y in range(x + 1, len(sets))]
    m["redundancy"] = float(np.mean([len(sets[x] & sets[y]) / max(1, len(sets[x] | sets[y])) for x, y in pr])) if pr else float("nan")
    n = len(ss); m["pos_mean"] = sum(i / max(1, n - 1) for i in sel) / max(1, len(sel)); m["in_first_quarter"] = sum(i < n / 4 for i in sel) / max(1, len(sel))
    rn = any(w in NEG for w in b); m["neg_kept"] = float(any(w in NEG for w in a)) if rn else float("nan")
    nums = [w for w in b if w.isdigit()]; m["number_recall"] = sum(w in ca for w in nums) / len(nums) if nums else float("nan")
    return m
def boot(vals, B=2000, seed=5):
    v = np.array([x for x in vals if x == x], dtype=float); rng = np.random.default_rng(seed); n = len(v)
    if n == 0: return (float("nan"),) * 3
    ms = [v[rng.integers(0, n, n)].mean() for _ in range(B)]; return float(v.mean()), float(np.percentile(ms, 2.5)), float(np.percentile(ms, 97.5))
def paired(a, b, B=2000, seed=5):
    d = np.array(a) - np.array(b); rng = np.random.default_rng(seed); n = len(d); ms = [d[rng.integers(0, n, n)].mean() for _ in range(B)]
    return float(d.mean()), float(np.percentile(ms, 2.5)), float(np.percentile(ms, 97.5))
