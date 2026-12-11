"""SPA-03A runner. usage: python spa03a_run.py [seeds...] ; evidence in evidence_spa03/a_seed{n}.json"""
import sys, os, json, time, hashlib, random
from opl3 import *
from harness import Harness, save_atomic
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evidence_spa03"); os.makedirs(OUT, exist_ok=True)
def sha(o): return hashlib.sha256(json.dumps(o, sort_keys=True).encode()).hexdigest()
def acc(model, items): return sum(model.predict(it["toks"]) == it["meaning"] for it in items) / len(items)
def run_seed(seed, ks=(64, 128, 256), nt=72):
    lang = Lang3(seed); other = Lang3(seed + 1000); res = {"seed": seed, "k": {}}
    tests = {g: make(lang, 90000 + seed * 10 + gi, nt, ts) for gi, (g, ts) in enumerate(TEST_T.items())}
    gold = {g: [it["meaning"] for it in its] for g, its in tests.items()}; res["gold_sha256"] = sha(gold)      # fixed BEFORE training
    pairs = [(g, tuple(it["toks"])) for g, its in tests.items() for it in its]
    for k in ks:
        tr = make(lang, 1000 + seed, k, TRAIN_T); trs = {tuple(it["toks"]) for it in tr}
        for g, its in tests.items():
            if g != "seen": assert not any(tuple(it["toks"]) in trs for it in its), "test/train sentence leak"
        S = [it["toks"] for it in tr]; T = [it["meaning"] for it in tr]
        opl = OpL3(lang.lexd).fit(S, T); tag = TagOp(lang.lexd).fit_gold(S, [it["ops"] for it in tr])
        rr = random.Random(seed); sh = T[:]; rr.shuffle(sh); shuf = OpL3(lang.lexd).fit(S, sh)
        oth = [it for it in make(other, 2000 + seed, k, TRAIN_T)]; frozen = OpL3(other.lexd).fit([it["toks"] for it in oth], [it["meaning"] for it in oth])
        # frozen_other: model learned on another language's words, evaluated on this language (lexicon of this lang given)
        frozen.lexd = lang.lexd
        arms = {"OpL": opl, "TAG_op": tag, "OpL_shuffle": shuf, "frozen_other": frozen}
        r = {a: {g: acc(m, its) for g, its in tests.items()} for a, m in arms.items()}
        # per-type accuracy on seen types (A2)
        seen = tests["seen"]; per = {}
        for t in TRAIN_T:
            its = [it for it in seen if it["type"] == t]; per[t] = {a: acc(m, its) for a, m in (("OpL", opl), ("TAG_op", tag))}
        wt = opl.word_ops(); corr = sum(wt.get(w) == o for w, o in lang.truth.items()) / len(lang.truth)
        res["k"][k] = {"acc": r, "seen_by_type": per, "word_table_correct": corr, "word_table": {w: [wt.get(w), o] for w, o in lang.truth.items()}}
        # per-item correctness for bootstrap (OpL, TAG_op) on main k
        if k == 128: res["k"][k]["items"] = {a: {g: [int(m.predict(it["toks"]) == it["meaning"]) for it in its] for g, its in tests.items()} for a, m in (("OpL", opl), ("TAG_op", tag))}
    return res
if __name__ == "__main__":
    seeds = [int(x) for x in sys.argv[1:]] or [1, 2, 3, 4, 5, 6, 7]; H = Harness(OUT, "spa03a", timeout=1500)
    for s in seeds:
        if H.done(f"a_seed{s}"): print("skip", s); continue
        H.start_unit(f"a_seed{s}"); t = time.time(); res = run_seed(s); H.save_unit(f"a_seed{s}", res); print("seed", s, round(time.time() - t), "s", {a: res["k"][128]["acc"][a] for a in res["k"][128]["acc"]}, flush=True)
    H.stop()
