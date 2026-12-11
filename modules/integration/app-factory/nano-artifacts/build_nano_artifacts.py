#!/usr/bin/env python3
"""Baut installierbare ENTWICKLUNGSARTEFAKTE fuer Nano-Slots (Status DEV_ARTEFACT, NICHT produktiv, kein Deployment).
Jedes Artefakt: manifest.json (Hashes, Limits, Metriken, Status), weights.json, infer.py (nur Stdlib, kein numpy/torch, Laufzeit = Python),
vectors.json (Testvektoren), selftest.py (laedt Artefakt frisch, prueft Hashes + Vektoren). Deterministisch (Seed, sortierte JSON).
Slots: 05 language (NB aus nano05), 02 sentiment (Hybrid G aus nano02_v3). Aufruf: build_nano_artifacts.py <outdir>"""
import hashlib, json, os, sys, shutil, zlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "nano02"), os.path.join(HERE, "..", "..", "..", "cognition", "lingua-semantica", "nano05")]
import nano02_v3 as v3, nano05 as n5
def sha(b): return hashlib.sha256(b).hexdigest()
def jdump(o): return (json.dumps(o, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n").encode()

INFER05 = '''"""nano.05 language-id inference (Stdlib). Input: text. Output: {"lang": code|None, "margin": float}. None = abstain."""
import json, os
_H = os.path.dirname(os.path.abspath(__file__)); M = json.load(open(os.path.join(_H, "weights.json")))
def grams(t):
    t = f" {t.lower()} "; return [t[i:i + n] for n in (1, 2, 3) for i in range(len(t) - n + 1)]
def infer(text, min_margin=0.0):
    sc = {l: sum(M["logp"][l].get(g, M["unk"][l]) for g in grams(text)) for l in M["langs"]}; b = sorted(sc, key=sc.get, reverse=True)
    m = sc[b[0]] - sc[b[1]]; return {"lang": b[0] if m >= min_margin * max(1, len(text)) else None, "margin": round(m, 4)}
'''
INFER02 = '''"""nano.02 sentiment inference (Stdlib, hashed logreg + rule features). Output: label neg|neu|pos + scores.
SCOPE: nur einfache Aussagesaetze mit gesehenem Polaritaetslexikon und einfacher Negation; ausserhalb (but/although/scope/question/never/ungesehene Woerter) NICHT zuverlaessig (siehe manifest.limits)."""
import json, os, re, zlib
_H = os.path.dirname(os.path.abspath(__file__)); M = json.load(open(os.path.join(_H, "weights.json"))); D = M["dim"]; LABELS = M["labels"]
POS = set(M["lexicon"]["pos"]); NEG = set(M["lexicon"]["neg"])
def toks(s): return re.findall(r"[\\wäöüßÄÖÜ]+", s.lower())
def h(s): return 1 + zlib.crc32(s.encode()) % (D - 1)
def pol(t): return 1 if t in POS else -1 if t in NEG else 0
def rule_B(text):
    s = sum(pol(t) for t in toks(text)); return "pos" if s > 0 else "neg" if s < 0 else "neu"
def rule_C(text):
    t = toks(text); s = 0
    for i, w in enumerate(t):
        p = pol(w)
        if p and i > 0 and t[i - 1] in {"not", "nicht", "never", "nie"}: p = -1 if p == 1 else 0
        s += p
    return "pos" if s > 0 else "neg" if s < 0 else "neu"
def feats(t):
    w = toks(t); f = {0}; f |= {h("u:" + x) for x in w}; f |= {h("b:" + a + "_" + b) for a, b in zip(w, w[1:])}
    for x in w:
        y = f"<{x}>"
        for n in (3, 4, 5):
            for i in range(len(y) - n + 1): f.add(h("c:" + y[i:i + n]))
    f.add(h("rB:" + rule_B(t))); f.add(h("rC:" + rule_C(t))); return sorted(f)
def infer(text):
    z = [0.0, 0.0, 0.0]
    for i in feats(text):
        for k, wv in M["w"].get(str(i), {}).items(): z[int(k)] += wv
    k = max(range(3), key=lambda j: (z[j], -j)); return {"label": LABELS[k], "scores": [round(x, 4) for x in z]}
'''
SELFTEST = '''#!/usr/bin/env python3
"""Frischer Selbsttest: Hashes aus manifest.json, dann alle Testvektoren. Exit 0 nur bei vollstaendiger Uebereinstimmung."""
import hashlib, json, os, sys, importlib.util
H = os.path.dirname(os.path.abspath(__file__)); man = json.load(open(os.path.join(H, "manifest.json"))); bad = []
for name, want in man["files"].items():
    got = hashlib.sha256(open(os.path.join(H, name), "rb").read()).hexdigest()
    if got != want: bad.append(("HASH_MISMATCH", name))
if bad: print(json.dumps(bad)); sys.exit(2)
spec = importlib.util.spec_from_file_location("infer", os.path.join(H, "infer.py")); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
vec = json.load(open(os.path.join(H, "vectors.json"))); fails = 0
for v in vec["cases"]:
    out = m.infer(v["text"]); got = out.get("lang", out.get("label"))
    if got != v["expect"]: fails += 1
print(json.dumps({"slot": man["slot"], "cases": len(vec["cases"]), "fail": fails, "status": man["status"]}))
sys.exit(0 if fails == 0 else 1)
'''
def write_bundle(out, slot, name, weights, infer_src, cases, metrics, limits, extra):
    d = os.path.join(out, name); shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    files = {"weights.json": jdump(weights), "infer.py": infer_src.encode(), "vectors.json": jdump({"cases": cases}), "selftest.py": SELFTEST.encode()}
    for k, b in files.items(): open(os.path.join(d, k), "wb").write(b)
    man = {"schema": "nyxa-nano-artifact-v0", "slot": slot, "name": name, "status": "DEV_ARTEFACT", "production": "NO-GO", "install": "kein Deployment; lokal entpacken und selftest.py ausfuehren",
           "runtime": "python>=3.9 stdlib only", "files": {k: sha(b) for k, b in sorted(files.items())}, "metrics": metrics, "limits": limits, "synthetic_only": True, **extra}
    open(os.path.join(d, "manifest.json"), "wb").write(jdump(man)); return d, man

def build05(out):
    rows = [r for r in n5.teacher(1, 1500, False) if n5.checker(r)]
    M = n5.train(rows); H = n5.holdouts()
    metrics = {}
    for k, rs in H.items():
        p = [n5.predict(M, r["text"]) for r in rs]; ans = [(r, q) for r, q in zip(rs, p) if q]
        metrics[k] = {"n": len(rs), "coverage": round(len(ans) / len(rs), 3), "acc_answered": round(sum(q == r["lang"] for r, q in ans) / max(1, len(ans)), 3)}
    cases = [{"text": r["text"], "expect": n5.predict(M, r["text"])} for k in ("unseen_templates", "short_2_3_words", "foreign_word") for r in H[k][:12]]
    return write_bundle(out, "nano.05", "nano05-language-nb-dev1", M, INFER05, cases, metrics,
        ["nur en/de/es/fr", "synthetisches Vokabular (36 Woerter je Sprache): Realtext nicht belegt", "ungesehene Woerter 0,68-0,75 (en/de, es/fr verwechselt)", "kein Holdout von Codex versiegelt"],
        {"source_script": "cognition/lingua-semantica/nano05/nano05.py", "seed": 1, "n_train": len(rows)})

def build02(out):
    d = v3.gen(1); WHy = v3.tomat(d["train"], lambda t: v3.feats_char(t, True)); I, y = WHy
    W = v3.train_lr(I, y, epochs=10, lr=0.1, seed=1)
    nz = {str(i): {str(k): round(float(W[i, k]), 6) for k in range(3) if W[i, k] != 0.0} for i in range(v3.DIM_F) if (W[i] != 0.0).any()}
    weights = {"schema": "nyxa-nano02-hybrid-v3", "dim": v3.DIM_F, "labels": v3.LABELS, "w": nz, "lexicon": {"pos": sorted(v3.POSW), "neg": sorted(v3.NEGW)}}
    metrics = {}
    for k in ("t0_plain_neg_newfam", "t1_unseen_lexicon", "t2_never", "t2_but", "t2_scope", "t2_pooled_seen_lexicon"):
        rows = d[k]; p = v3.pred_lr(W, rows, lambda t: v3.feats_char(t, True)); metrics[k] = {"n": len(rows), "acc": round(sum(a == r["label"] for a, r in zip(p, rows)) / len(rows), 3)}
    cases = [{"text": r["text"], "expect": p} for k in ("t0_plain_neg_newfam", "t2_never", "t2_but") for r, p in zip(d[k][:12], v3.pred_lr(W, d[k][:12], lambda t: v3.feats_char(t, True)))]
    return write_bundle(out, "nano.02", "nano02-sentiment-hybrid-dev1", weights, INFER02, cases, metrics,
        ["nur plain + einfache Negation (not/nicht) zuverlaessig", "never/nie, but/aber, although, Negationsreichweite, Fragen, Distraktor: unzuverlaessig (v3-Evidenz)", "ungesehene Polaritaetswoerter: Zufallsniveau", "KEIN Modellvorteil gegenueber rule_neg (C) auf Decken-Test; Artefakt dient als Installations-/Evaluationsnachweis, nicht als Qualitaetsnachweis"],
        {"source_script": "integration/app-factory/nano02/nano02_v3.py", "seed": 1})

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True); res = {}
    for f in (build05, build02):
        d, man = f(out); res[man["name"]] = {"dir": d, "files": man["files"], "metrics": man["metrics"]}
    print(json.dumps(res, indent=1, sort_keys=True))
