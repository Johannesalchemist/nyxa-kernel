#!/usr/bin/env python3
"""SPA-02 per-seed run: 02B micro-language, 02C grounding, 02A/D natural (SPA-01 data). usage: spa02_run.py SEED..."""
import os, sys, json, hashlib, random, time, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spa01"))
from opl import OpL, obs_of, OPS; from micro import Lang, make, TRAIN_T, TEST_T, mi_voice_obs; from tag_base import Tag; from harness import Harness, save_atomic
import spa_gen as SG
SM = bool(os.environ.get("SPA2_SMOKE")); OUT = os.environ.get("SPA2_OUT", "evidence_spa02_smoke" if SM else "evidence_spa02"); KS = [8, 16, 32, 64, 256]; NLANG = 1 if SM else 3; NT = 60 if SM else 200
class Gold:     # blinded evaluation: gold written to a separate file (hash logged) before any training; models only ever see token lists
    def __init__(self, path, ids, meanings): save_atomic(path, {"ids": ids, "meanings": meanings}); self.path = path; self.sha = hashlib.sha256(open(path, "rb").read()).hexdigest()
    def score(self, preds): g = json.load(open(self.path))["meanings"]; norm = lambda m: json.loads(json.dumps(m)); return [int(norm(p) == m) for p, m in zip(preds, g)]
def acc(x): return float(np.mean(x)) if len(x) else float("nan")
def micro_episode(seed, j, H_, odir):
    lang = Lang(seed * 100 + j); tr_all = make(lang, seed * 100 + j + 1, 256, TRAIN_T); trs = {tuple(s["toks"]) for s in tr_all}; other = Lang(seed * 100 + (j + 1) % 3 + 50); tro = make(other, seed * 100 + 9, 256, TRAIN_T)
    tests = {}; 
    for ci, (cat, types) in enumerate(TEST_T.items()):
        ts = [s for s in make(lang, seed * 100 + j + 500 + ci, NT * 2, types) if cat != "seen" or tuple(s["toks"]) not in trs][:NT]; tests[cat] = ts
    allt = [(cat, i, s) for cat, ts in tests.items() for i, s in enumerate(ts)]; gold = Gold(os.path.join(odir, f"gold_s{seed}_l{j}.json"), [f"{c}-{i}" for c, i, _ in allt], [s["meaning"] for _, _, s in allt])
    toks_only = [s["toks"] for _, _, s in allt]; cats = [c for c, _, _ in allt]
    def evalm(pred_fn): ok = gold.score([pred_fn(t) for t in toks_only]); return {c: acc([o for o, cc in zip(ok, cats) if cc == c]) for c in tests} | {"unseen_mean": acc([o for o, cc in zip(ok, cats) if cc != "seen"])}
    rng = random.Random(seed * 7 + j); R = {"lang": {"neg_pos": lang.neg_pos, "pass_pos": lang.pass_pos}, "gold_sha256": gold.sha, "mi_voice_obs_bits": mi_voice_obs(lang, seed), "by_k": {}}; eq = lambda p, t: p == t; wc = lambda p, o: p is not None and obs_of(p) == o
    op_other = OpL(other.lexd).fit([s["toks"] for s in tro], [s["meaning"] for s in tro], eq); tag_other = Tag(other.lexd).fit([s["toks"] for s in tro], [s["tags"] for s in tro]); H_.check()
    # frozen/other: applied to this language's tokens, lexicon of the *current* language is needed to parse -> give current lexd but other's learned counts
    fo = OpL(lang.lexd); fo.cnt = op_other.cnt; R["frozen_other"] = {"OpL": evalm(fo.predict)}; tg = Tag(lang.lexd); tg.W = tag_other.W; R["frozen_other"]["TAG"] = evalm(tg.predict)
    for k in KS:
        tr = tr_all[:k]; X = [s["toks"] for s in tr]; r = {}
        opl = OpL(lang.lexd).fit(X, [s["meaning"] for s in tr], eq); r["OpL"] = evalm(opl.predict)
        tag = Tag(lang.lexd).fit(X, [s["tags"] for s in tr]); r["TAG"] = evalm(tag.predict); tag2 = Tag(lang.lexd, variant="sp01").fit(X, [s["tags"] for s in tr]); r["TAG_sp01"] = evalm(tag2.predict)
        perm = list(range(k)); rng.shuffle(perm); r["OpL_shuffle"] = evalm(OpL(lang.lexd).fit(X, [tr[i]["meaning"] for i in perm], eq).predict)
        W = [obs_of(s["meaning"]) for s in tr]; r["OpL_world"] = evalm(OpL(lang.lexd).fit(X, W, wc).predict)
        pm = list(range(k)); rng.shuffle(pm); r["OpL_permworld"] = evalm(OpL(lang.lexd).fit(X, [W[i] for i in pm], wc).predict)
        r["OpL_textonly"] = evalm(OpL(lang.lexd).fit(X, [None] * k, lambda p, t: True).predict)
        if k == 256: R["learned_ops"] = {"correct": sum(1 for w, o in lang.truth.items() if any(key[0] == w and key[1] is None and OPS[int(np.argmax(a))] == o for key, a in opl.cnt.items())), "n": len(lang.truth), "world_correct": None}
        R["by_k"][str(k)] = r; H_.check()
    return R
def natural(seed, H_, odir):
    base = SG.build(seed * 1000 + 1, 2400 if not SM else 300, "train"); lexd = {k: v for k, v in SG.LEX.items()}; ops3 = ["ID", "NEG", "PASS"]; X = [s["toks"] for s in base]; M = [s["struct"] for s in base]; trs = {tuple(s["toks"]) for s in base}
    sets = {nm: SG.build(seed * 1000 + 10 + i, 600 if not SM else 100, nm) for i, nm in enumerate(["train", "lex", "syn", "syn_probe", "comp", "probe"])}
    for nm, ss in sets.items():
        if nm != "train": assert not (trs & {tuple(s["toks"]) for s in ss}), "leak"
    gold = {nm: Gold(os.path.join(odir, f"gold_nat_s{seed}_{nm}.json"), list(range(len(ss))), [s["struct"] for s in ss]) for nm, ss in sets.items()}
    t0 = time.time(); opl = OpL(lexd, ops3).fit(X, M, lambda p, t: p == t, epochs=5); R = {"fit_s": round(time.time() - t0, 1), "base": {}, "kshot": {}, "learned": {}}; H_.check()
    tag0 = Tag(lexd).fit(X, [s["tags"] for s in base]); tag0b = Tag(lexd, variant="sp01").fit(X, [s["tags"] for s in base])
    for nm, ss in sets.items(): R["base"][nm] = {"OpL": acc(gold[nm].score([opl.predict(s["toks"]) for s in ss])), "TAG": acc(gold[nm].score([tag0.predict(s["toks"]) for s in ss])), "TAG_sp01": acc(gold[nm].score([tag0b.predict(s["toks"]) for s in ss]))}
    tab = opl.table(); R["learned"] = {w: tab.get(f"{w}|{c}") for w, c in [("not", (1, 1)), ("nicht", (1, 2)), ("by", (1, 1)), ("von", (0, 1)), ("wird", (0, 1)), ("never", (0, 1)), ("nie", (1, 2)), ("is", (0, 1))]}
    for nm in ("syn", "syn_probe", "probe"):
        pool = SG.build(seed * 1000 + 900 + hash(nm) % 1 + len(nm), 16, nm); te = {tuple(s["toks"]) for s in sets[nm]}; pool = [s for s in pool if tuple(s["toks"]) not in te]; R["kshot"][nm] = {}
        for k in (0, 4, 8, 16):
            sup = pool[:k]; o = opl.copy()
            if k: o.fit([s["toks"] for s in sup] + X[:150], [s["struct"] for s in sup] + M[:150], lambda p, t: p == t, epochs=4, keep=True)
            a = {"OpL": acc(gold[nm].score([o.predict(s["toks"]) for s in sets[nm]]))}
            if k:
                for vn, var in (("TAG", "a"), ("TAG_sp01", "sp01")): tg = Tag(lexd, variant=var).fit(X + [s["toks"] for s in sup], [s["tags"] for s in base] + [s["tags"] for s in sup]); a[vn] = acc(gold[nm].score([tg.predict(s["toks"]) for s in sets[nm]]))
            else: a["TAG"] = R["base"][nm]["TAG"]; a["TAG_sp01"] = R["base"][nm]["TAG_sp01"]
            R["kshot"][nm][str(k)] = a; H_.check()
    return R
def run_seed(seed, H_):
    key = f"seed{seed}"
    if H_.done(key): return H_.load_unit(key)
    H_.timeout = 1500; H_.start_unit(key); out = {"seed": seed, "smoke": SM, "micro": [micro_episode(seed, j, H_, H_.dir) for j in range(NLANG)]}; H_.stage = key + ":natural"; out["natural"] = natural(seed, H_, H_.dir); H_.save_unit(key, out); return out
if __name__ == "__main__":
    H_ = Harness(OUT, "spa02")
    for s in [int(a) for a in sys.argv[1:]] or [1]:
        try: r = run_seed(s, H_); m = r["micro"][0]["by_k"]["64"]; print("seed", s, {a: round(m[a]["unseen_mean"], 2) for a in m}, {n: v for n, v in r["natural"]["base"].items()}, file=sys.stderr, flush=True)
        except TimeoutError as e: print("TIMEOUT", e, file=sys.stderr)
    H_.stop()
