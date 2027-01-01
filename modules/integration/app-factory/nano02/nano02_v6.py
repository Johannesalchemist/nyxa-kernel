#!/usr/bin/env python3
"""nano.02 v6 (Modelle wie v4/v5; einzige Modelländerung: KB_SYN-Synonymrelation in R.pol und D3): hybrider relationaler Ansatz mit getrennten Repraesentationen vs. neuronal / deterministisch (CPU, 1 Thread, numpy, synthetisch).
Repraesentationen in R (relational): (1) lexikalisch: gelerntes Polaritaetslexikon, kontextabhaengig (Wort, Nomenklasse); (2) syntaktisch: Satz-/Teilsatzgrenzen und Operatorreichweite;
(3) semantische Komposition: gelernte Operatorzuordnung je Cue-Token aus festem Operatorinventar {IDENT, NEG, AFTER, SUBORD, NEUT}; (4) Negationsreichweite: NEG wirkt auf das naechste Polaritaetswort im Satz
(ueberspringt Grad-Token, ueberschreitet Kommas); (5) Kontext: (Adjektiv, Nomenklasse)-Tabelle + Antonym-Relation aus der KB.
Operatorinventar, Satzaufteilung, KB (Nomen->Klasse, Antonyme) sind AUTORENSEITIG GELIEFERT (offengelegt); gelernt werden Lexikon, Kontexttabelle und die Token->Operator-Zuordnung.
Holdout-Familien und Gates stehen in PREREG-NANO02-V6.md und wurden VOR dem ersten Lauf festgelegt. Keine Optimierung auf Holdouts (nur Val fuer N1/N2-Hyperparameter)."""
import hashlib, json, math, re, resource, sys, time
import numpy as np
import nano02_v3 as v3
import nano02_v6_gen as g

LABELS = g.LABELS; PUNCT = {".", "?", "!", ","}; OPS = ["IDENT", "NEG", "AFTER", "SUBORD", "NEUT"]
def tok(t): return re.findall(r"[\wäöüßÄÖÜ]+|[?.!,]", t.lower())
def sha(b): return hashlib.sha256(b).hexdigest()
KBN = {k.lower(): v for k, v in g.KB_CLASS.items()}

def last_sentence(ts):
    sents, cur = [], []
    for x in ts:
        cur.append(x)
        if x in (".", "?", "!"): sents.append(cur); cur = []
    if cur: sents.append(cur)
    sents = [s for s in sents if any(t not in PUNCT for t in s)]
    return sents[-1] if sents else []

class R:
    def fit(self, rows, min_cue=8, sample=1500, passes=2):
        T = [(tok(r["text"]), r["label"]) for r in rows]
        sums, cnt = {}, {}
        for ts, lab in T:
            if len(ts) > 5 or ts[-1] == "?": continue           # kuerzeste Aussagesaetze (Lexikonlernen); Fragen behaupten keine Polaritaet (Strukturvorwissen)
            cls = self.cls(ts); v = {"pos": 1, "neu": 0, "neg": -1}[lab]
            for w in ts:
                if w in PUNCT or w in KBN: continue
                for key in {(w, cls), (w, None)}:
                    sums[key] = sums.get(key, 0) + v; cnt[key] = cnt.get(key, 0) + 1
        self.lex = {k: (1 if sums[k] / cnt[k] > 0.5 else -1 if sums[k] / cnt[k] < -0.5 else 0) for k in cnt if cnt[k] >= 3}
        # Operatorlernen: gierig je Cue-Token, Genauigkeit nur ueber Saetze, die das Token enthalten
        freq = {}
        for ts, _ in T:
            for w in set(ts):
                if w == "," or w in KBN: continue
                freq[w] = freq.get(w, 0) + 1
        cands = sorted(w for w, n in freq.items() if n >= min_cue and self.lex.get((w, None), 0) == 0)
        self.ops = {w: "IDENT" for w in cands}; S = T[:sample]
        for _ in range(passes):
            for w in cands:
                rows_w = [(ts, lab) for ts, lab in S if w in ts]
                if not rows_w: continue
                best = None
                for op in OPS:
                    self.ops[w] = op; acc = sum(self.eval(ts)[0] == lab for ts, lab in rows_w)
                    if best is None or acc > best[0]: best = (acc, op)
                self.ops[w] = best[1]
        self.ops = {w: o for w, o in self.ops.items() if o != "IDENT"}
        return self
    def cls(self, ts):
        for w in ts:
            if w in KBN: return KBN[w]
        return None
    def pol(self, w, cls):
        if (w, cls) in self.lex and cls is not None: return self.lex[(w, cls)]
        if w in g.KB_ANTONYM and cls is not None and (g.KB_ANTONYM[w], cls) in self.lex: return -self.lex[(g.KB_ANTONYM[w], cls)]
        if w in g.KB_SYN and cls is not None: return self.pol(g.KB_SYN[w], cls)      # v6: autorenseitige Synonym-Relation (ungesehenes Adjektiv -> Trainingsadjektiv)
        return self.lex.get((w, None), 0)
    def eval(self, ts):
        """-> (label, n_polarity_words_in_evaluated_clause)"""
        s = last_sentence(ts); cls = self.cls(s)
        if any(self.ops.get(w) == "NEUT" for w in s): return "neu", 0
        for i, w in enumerate(s):
            if self.ops.get(w) == "SUBORD":
                comma = next((j for j in range(i, len(s)) if s[j] == ","), None)
                s = s[comma + 1:] if (i == 0 and comma is not None) else s[:i]; break
        for i, w in enumerate(s):
            if self.ops.get(w) == "AFTER": s = s[i + 1:]; break
        score, neg, n = 0, 0, 0
        for w in s:
            if self.ops.get(w) == "NEG": neg += 1; continue
            p = self.pol(w, cls)
            if p:
                n += 1
                for _ in range(neg): p = -1 if p == 1 else 0
                neg = 0; score += p
        return ("pos" if score > 0 else "neg" if score < 0 else "neu"), n
    def predict(self, text): return self.eval(tok(text))[0]
    def params(self): return {"lex": {f"{k[0]}|{k[1]}": v for k, v in sorted(self.lex.items(), key=str) if v}, "ops": dict(sorted(self.ops.items()))}

# ---- Deterministisch: D1 = v3-rule_D (festgelegt vor v4), D2 = D1 + handgeschriebene KB-Kontextregeln ----
CTX_ADJ = {"long", "loud", "short", "quiet", "lang", "laut", "kurz", "leise"}
CTX_ADJ3 = CTX_ADJ | set(g.KB_SYN)
def d2(text, adjs=CTX_ADJ, syn=False):
    ts = tok(text); cls = next((KBN[w] for w in ts if w in KBN), None); out = []
    for w in text.split():
        core = re.sub(r"[^\wäöüßÄÖÜ]", "", w).lower()
        if core in adjs and cls:
            c0 = g.KB_SYN.get(core, core) if syn else core
            base = g.KB_ANTONYM.get(c0, c0); p = g.CTX_POL.get((base, cls)); p = ({"pos": "neg", "neg": "pos"}[p] if c0 in g.KB_ANTONYM else p) if p else None
            if p: w = w.replace(core, "great" if p == "pos" else "terrible") if core in w else ("great" if p == "pos" else "terrible")
        out.append(w)
    return v3.rule_D(" ".join(out))

def d3(text): return d2(text, CTX_ADJ3, True)   # v6: KB-Kontrollarm: handgeschriebene Regeln MIT derselben Synonymrelation wie R (zeigt, ob R mehr kann als die KB)
# ---- Neuronal: N1 logreg char (v3-Merkmale), N2 MLP (gehashte Bag-Merkmale) ----
def feats_n2(t, D=1 << 13):
    w = v3.toks(t); f = {0}; f |= {1 + (hash_s("u:" + x) % (D - 1)) for x in w}; f |= {1 + (hash_s("b:" + a + "_" + b) % (D - 1)) for a, b in zip(w, w[1:])}
    return sorted(f)
import zlib
def hash_s(s): return zlib.crc32(s.encode())
class MLP:
    def __init__(self, D=1 << 13, H=64, seed=1):
        r = np.random.default_rng(seed); self.W1 = r.normal(0, 0.05, (D, H)); self.b1 = np.zeros(H); self.W2 = r.normal(0, 0.1, (H, 3)); self.b2 = np.zeros(3)
    def fwd(self, ix):
        h = np.maximum(self.W1[ix].sum(0) + self.b1, 0); z = h @ self.W2 + self.b2; return h, z
    def fit(self, rows, epochs=12, lr=0.05, seed=1):
        rng = np.random.default_rng(seed); X = [feats_n2(r["text"]) for r in rows]; y = [LABELS.index(r["label"]) for r in rows]; order = np.arange(len(y))
        for ep in range(epochs):
            rng.shuffle(order); eta = lr / (1 + 0.2 * ep)
            for k in order:
                ix = X[k]; h, z = self.fwd(ix); z -= z.max(); p = np.exp(z); p /= p.sum(); p[y[k]] -= 1
                gh = (self.W2 @ p) * (h > 0); self.W2 -= eta * np.outer(h, p); self.b2 -= eta * p; self.W1[ix] -= eta * gh; self.b1 -= eta * gh
        return self
    def predict(self, t): return LABELS[int(np.argmax(self.fwd(feats_n2(t))[1]))]

def wilson(k, n, z=1.96):
    if n == 0: return (0.0, 0.0)
    p = k / n; c = (p + z * z / (2 * n)) / (1 + z * z / n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n); return (max(0, c - h), min(1, c + h))
def acc(arm, rows):
    k = sum(arm(r["text"]) == r["label"] for r in rows); lo, hi = wilson(k, len(rows)); return {"n": len(rows), "acc": round(k / len(rows), 3), "ci95": [round(lo, 3), round(hi, 3)], "k": k}

def run_seed(seed):
    d = g.generate(seed); res = {"arms": {}, "resources": {}}; t0 = time.process_time()
    # N1
    I, y = v3.tomat(d["train"], v3.feats_char); best = max(((lr, ep) for lr in (0.1, 0.3) for ep in (10, 20)), key=lambda c: acc(lambda t, W=v3.train_lr(I, y, c[1], c[0], seed=seed): v3.LABELS[int(np.argmax(W[sorted(v3.feats_char(t))].sum(0)))], d["val"])["acc"])
    tt = time.process_time(); W1 = v3.train_lr(I, y, best[1], best[0], seed=seed); res["resources"]["N1_train_cpu_s"] = round(time.process_time() - tt, 2)
    n1 = lambda t: v3.LABELS[int(np.argmax(W1[sorted(v3.feats_char(t))].sum(0)))]
    tt = time.process_time(); mlp = MLP(seed=seed).fit(d["train"], seed=seed); res["resources"]["N2_train_cpu_s"] = round(time.process_time() - tt, 2); n2 = mlp.predict
    tt = time.process_time(); r = R().fit(d["train"]); res["resources"]["R_train_cpu_s"] = round(time.process_time() - tt, 2); rr = r.predict
    def gate(text):
        lab, n = r.eval(tok(text)); return lab if (n > 0 or "?" in text) else n1(text)
    arms = {"N1_logreg_char": n1, "N2_mlp_bag": n2, "D1_rules_v3": v3.rule_D, "D2_rules_v3_KB": d2, "D3_rules_KB_syn": d3, "R_relational": rr, "H_gate_R_then_N1": gate}
    # Ablationen von R
    r_nokb = R().fit([x for x in d["train"]]); r_nokb.cls = lambda ts: None
    arms["R_abl_no_KB_context"] = r_nokb.predict
    r_noops = R().fit(d["train"]); r_noops.ops = {}; arms["R_abl_no_operators"] = r_noops.predict
    for fam in ["val"] + g.FAMILIES: res["arms"][fam] = {a: acc(f, d[fam]) for a, f in arms.items()}
    P = [x for fam in ("F1_concession_reordered", "F2_stacked_negation_interjection", "F3a_context_unseen_nouns", "F3b_context_unseen_adjectives_synonym", "F3c_context_both_unseen") for x in d[fam]]
    res["arms"]["POOLED_F1F2F3abc"] = {a: acc(f, P) for a, f in arms.items()}
    res["arms"]["POOLED_F3abc"] = {a: acc(f, [x for x in P if x["family"].startswith("F3")]) for a, f in arms.items()}
    res["learned"] = {"ops": r.params()["ops"], "lexicon_entries": len(r.params()["lex"])}
    res["sizes"] = {"R_params_json_bytes": len(json.dumps(r.params(), sort_keys=True).encode()), "N1_nonzero_weights": int((W1 != 0).any(1).sum()), "N2_params": int(mlp.W1.size + mlp.W2.size), "N1_hyper": best}
    res["data_sha256"] = {k: sha(("\n".join(json.dumps(x, sort_keys=True, ensure_ascii=False) for x in v)).encode()) for k, v in d.items()}
    res["resources"]["total_cpu_s"] = round(time.process_time() - t0, 1)
    return res, r

if __name__ == "__main__":
    out = {"script_sha256": sha(open(__file__, "rb").read()), "generator_sha256": sha(open(g.__file__, "rb").read()), "synthetic_only": True, "seeds": {}}
    for s in (21, 22, 23):
        res, _ = run_seed(s); out["seeds"][f"seed{s}"] = res
    out["peak_rss_mib"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1); out["threads"] = 1
    print(json.dumps(out, indent=1, sort_keys=True, ensure_ascii=False))
