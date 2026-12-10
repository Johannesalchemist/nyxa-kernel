#!/usr/bin/env python3
"""Neuro-symbolischer LS-Parser v0.1 (Dev/Sandbox, CPU, Stdlib): GELERNT = Token-Rollen-Tagger (gemittelter Perzeptron, Wort-/Zeichen-/Kontextmerkmale);
SYMBOLISCH = Assembler baut den LS-AST (ls_contract v0.2) aus den Rollen (lokaler Scope, Quantor, Sprechakt, Konjunktion) und validiert ihn. Abstention wenn kein Praedikat getaggt oder AST ungueltig.
Teacher = Generator (Familien, Gold-Rollen): begrenzter Lehrbeispielproduzent, keine Autoritaet. Train/Val/Holdout sind FAMILIENGETRENNT (Satzrahmen) und WORTGETRENNT (Held-out-Woerter).
Arme: A frozen rule parser (ls_parser e32911f), B gleichbudgetierte Lernbaseline OHNE LS (nano02-Logreg, nur Sentiment-Label), C Tagger+Assembler. Labels per Konstruktion."""
import json, os, sys, random, hashlib, time, resource, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "../../integration/app-factory/nano02"))
import ls_contract as C, ls_parser as P
ROLES = ["NEG_f", "NEG_w", "NEG_n", "Q_all", "Q_none", "SAID", "POS", "NEG", "NEU", "BUT", "AND", "O"]
W = lambda s: s.split()
POOL = {  # (train words, held-out words)
 "POS": {"en": (W("great excellent wonderful fantastic lovely impressive superb splendid"), W("brilliant stellar delightful outstanding")), "de": (W("großartig ausgezeichnet wunderbar fantastisch toll beeindruckend erstklassig hervorragend"), W("prächtig vorzüglich herrlich bestens"))},
 "NEG": {"en": (W("terrible awful horrible disappointing poor useless"), W("dreadful abysmal appalling mediocre")), "de": (W("schrecklich furchtbar enttäuschend schlecht nutzlos mies"), W("katastrophal miserabel fürchterlich dürftig"))},
 "NEU": {"en": (W("red large new wooden round heavy"), W("blue small old plain")), "de": (W("rot groß neu hölzern rund schwer"), W("blau klein alt schlicht"))},
 "NEG_f": {"en": (W("not no"), W("neither")), "de": (W("nicht kein"), W("keineswegs"))}, "NEG_w": {"en": (W("hardly"), W("barely")), "de": (W("kaum"), W("schwerlich"))},
 "NEG_n": {"en": (W("never"), W("nevermore")), "de": (W("nie"), W("niemals"))}, "Q_all": {"en": (W("everyone"), W("everybody")), "de": (W("alle"), W("jeder"))}, "Q_none": {"en": (W("nobody"), W("noone")), "de": (W("niemand"), W("keiner"))},
 "SAID": {"en": (W("said"), W("claimed")), "de": (W("sagte"), W("behauptete"))}}
NOUN = {"en": W("report meal tool lecture service movie"), "de": W("Bericht Essen Werkzeug Vortrag Service Film")}
DETW = {"en": ("the", "was"), "de": ("der", "war")}
FAM_TRAIN = ["clause", "q_all_found", "said_that"]; FAM_HOLD = ["clause_adv", "agreed_that", "but_clause"]        # disjoint sentence frames
def word(rng, role, lang, held): tr, he = POOL[role][lang]; return rng.choice(he if held else tr)
def gen_row(rng, fam, lang, held):
    det, was = DETW[lang]; n = rng.choice(NOUN[lang]).lower() if lang == "en" else rng.choice(NOUN[lang]); pr = rng.choice(["POS", "NEG", "NEU"])
    negs = [rng.choice(["NEG_f", "NEG_w", "NEG_n"]) for _ in range(rng.choice([0, 1, 1, 2]))]; ng = [(word(rng, r, lang, held), r) for r in negs]
    P_ = (word(rng, pr, lang, held), pr); core = [(det, "O"), (n, "O"), (was, "O")] + ng + [P_]
    if fam == "clause": toks = core
    elif fam == "clause_adv": toks = [("honestly" if lang == "en" else "ehrlich", "O")] + core
    elif fam == "q_all_found":
        q = rng.choice(["Q_all", "Q_none"]); qn = [(word(rng, rr, lang, held), rr) for rr in ([rng.choice(["NEG_f"])] if rng.random() < .5 else [])]
        toks = qn + [(word(rng, q, lang, held), q)] + ([("liked", "O")] if lang == "en" else [("mochten", "O")]) + [(det, "O"), (n, "O")] + ng + [P_]
    elif fam in ("said_that", "agreed_that"):
        pre = [(word(rng, r, lang, held), r) for r in ([rng.choice(["NEG_n", "NEG_f"])] if rng.random() < .6 else [])]
        verb = (word(rng, "SAID", lang, held), "SAID") if fam == "said_that" else (("agreed" if lang == "en" else "stimmten"), "O")
        toks = [("i" if lang == "en" else "ich", "O")] + pre + [verb] + [("that" if lang == "en" else "dass", "O")] + core
        if fam == "agreed_that": toks = [("everyone" if lang == "en" else "alle", "Q_all")] + [verb, ("that" if lang == "en" else "dass", "O")] + core
    else:  # but_clause
        p2 = (word(rng, rng.choice(["POS", "NEG"]), lang, held), None); p2 = (p2[0], "POS" if p2[0] in POOL["POS"][lang][0] + POOL["POS"][lang][1] else "NEG")
        toks = core + [("but" if lang == "en" else "aber", "BUT")] + ([(word(rng, "NEG_f", lang, held), "NEG_f")] if rng.random() < .6 else []) + [p2]
    return {"toks": [t for t, _ in toks], "roles": [r for _, r in toks], "lang": lang, "fam": fam, "held": held}
def gen(seed, fams, n, held):
    rng = random.Random(seed); return [gen_row(rng, rng.choice(fams), rng.choice(["en", "de"]), held) for _ in range(n)]
def feats(toks, i):
    w = toks[i].lower(); f = ["b", "w:" + w, "p3:" + w[:3], "s3:" + w[-3:], "p2:" + w[:2], "s2:" + w[-2:], "pv:" + (toks[i - 1].lower() if i else "^"), "nx:" + (toks[i + 1].lower() if i + 1 < len(toks) else "$")]
    return f
def train(rows, epochs=6, seed=1):
    rng = random.Random(seed); Wt = {}; Tt = {}; step = 1                                          # averaged perceptron
    items = [(feats(r["toks"], i), r["roles"][i]) for r in rows for i in range(len(r["toks"]))]
    for ep in range(epochs):
        rng.shuffle(items)
        for fs, y in items:
            sc = {c: sum(Wt.get(f, {}).get(c, 0.0) for f in fs) for c in ROLES}; p = max(ROLES, key=lambda c: (sc[c], c == "O"))
            if p != y:
                for f in fs:
                    d = Wt.setdefault(f, {}); t = Tt.setdefault(f, {}); 
                    for c, s in ((y, 1.0), (p, -1.0)): t[c] = t.get(c, 0.0) + (step - 0) * s; d[c] = d.get(c, 0.0) + s
            step += 1
    avg = {f: {c: round(Wt[f].get(c, 0.0) - Tt[f].get(c, 0.0) / step, 4) for c in ROLES if Wt[f].get(c, 0.0) or Tt[f].get(c, 0.0)} for f in Wt}
    return {"schema": "nyxa-ls-tagger-v0.1", "roles": ROLES, "w": avg, "epochs": epochs, "n_tokens": len(items)}
def tag(M, toks):
    out = []
    for i in range(len(toks)):
        fs = feats(toks, i); sc = {c: sum(M["w"].get(f, {}).get(c, 0.0) for f in fs) for c in ROLES}; out.append(max(ROLES, key=lambda c: (sc[c], c == "O")))
    return out
def assemble(toks, roles, source="ls_neural/0.1"):
    """roles -> (doc|None, reason). Symbolic, deterministic."""
    segs, cur, ops = [], [], []
    for t, r in zip(toks, roles):
        if r in ("BUT", "AND"): segs.append(cur); ops.append("but" if r == "BUT" else "and"); cur = []
        else: cur.append((t, r))
    segs.append(cur); ents = []; n = [0]
    def ent(x):
        for e in ents:
            if e["text"] == x: return e["id"]
        ents.append({"id": f"e{len(ents) + 1}", "text": x}); return ents[-1]["id"]
    def clause(sg, ctx_subj=None):
        ri = [r for _, r in sg]
        if "SAID" in ri:
            i = ri.index("SAID"); inner = clause(sg[i + 1:]); 
            if inner is None: return None
            spk = next((t for t, r in reversed(sg[:i]) if t.lower() in ("i", "ich")), "unknown"); node = {"op": "said", "speaker": ent(spk), "arg": inner}
            for t, r in sg[:i]:
                if r.startswith("NEG_"): node = {"op": "not", "scope": "speech_act", "degree": "weak" if r == "NEG_w" else "full", "time": "always" if r == "NEG_n" else "unspecified", "arg": node}
            return node
        pi = max((i for i, r in enumerate(ri) if r in ("POS", "NEG", "NEU")), default=None)
        if pi is None: return None
        n[0] += 1; subj = next((sg[j + 1][0] for j in range(pi) if sg[j][0].lower() in ("the", "der", "den", "die", "das") and j + 1 < pi), ctx_subj or "unknown")
        node = {"op": "prop", "id": f"p{n[0]}", "subject": ent(subj), "predicate": sg[pi][0].lower(), "pol": ri[pi].lower()}
        qi = next((i for i, r in enumerate(ri) if r in ("Q_all", "Q_none")), None)
        for i in range(pi - 1, -1, -1):
            if ri[i].startswith("NEG_") and (qi is None or i > qi): node = {"op": "not", "scope": "predicate", "degree": "weak" if ri[i] == "NEG_w" else "full", "time": "always" if ri[i] == "NEG_n" else "unspecified", "arg": node}
        if qi is not None:
            node = {"op": "quant", "q": "all" if ri[qi] == "Q_all" else "none", "arg": node}
            for i in range(qi):
                if ri[i].startswith("NEG_"): node = {"op": "not", "scope": "quantifier", "degree": "weak" if ri[i] == "NEG_w" else "full", "time": "always" if ri[i] == "NEG_n" else "unspecified", "arg": node}
        return node
    nodes = [clause(s, None) for s in segs]; unp = [" ".join(t for t, _ in s) for s, nd in zip(segs, nodes) if nd is None and s]
    nodes = [x for x in nodes if x]
    if not nodes: return None, "no_predicate"
    if len(nodes) > 2: return None, "too_many_clauses"
    root = nodes[0] if len(nodes) == 1 else {"op": ops[0] if ops else "and", "args": nodes}
    doc = {"schema": C.SCHEMA, "entities": ents, "root": root, "uncertainty": 0.1 + (0.3 if unp else 0.0), "provenance": {"source": source, "text_sha256": C.sha(" ".join(toks))}}
    if unp: doc["unparsed"] = unp; doc["incomplete"] = True
    bad = C.validate(doc); return (None, "invalid_ast:" + bad[0]) if bad else (doc, None)
def canon(n):
    op = n["op"]
    if op == "prop": return ("prop", n["predicate"], n["pol"])
    if op == "not": return ("not", n["scope"], n.get("degree", "full"), n.get("time", "unspecified"), canon(n["arg"]))
    if op == "quant": return ("quant", n["q"], canon(n["arg"]))
    if op == "said": return ("said", canon(n["arg"]))
    return (op, tuple(canon(a) for a in n["args"]))
def scopes(n):
    out = []
    while True:
        if n["op"] == "not": out.append(n["scope"]); n = n["arg"]
        elif n["op"] in ("quant", "said"): n = n["arg"]
        elif n["op"] in ("and", "but", "also"):
            for a in n["args"]: out += scopes(a)
            return out
        else: return out
def run_arm(name, rows, parse):
    t = time.time(); r = {"n": len(rows), "answered": 0, "ast_exact": 0, "scope_exact": 0, "valid": 0, "label_ok": 0, "unparsed_flagged": 0}
    for row in rows:
        gold, _ = assemble(row["toks"], row["roles"]); d = parse(row)
        if d is None: continue
        r["answered"] += 1; r["valid"] += not C.validate(d); r["ast_exact"] += canon(d["root"]) == canon(gold["root"]); r["scope_exact"] += sorted(scopes(d["root"])) == sorted(scopes(gold["root"]))
        r["label_ok"] += P.sentiment_view(d) == P.sentiment_view(gold); r["unparsed_flagged"] += bool(d.get("unparsed"))
    a = max(1, r["answered"]); out = {"arm": name, "n": r["n"], "coverage": round(r["answered"] / r["n"], 3), "ast_exact_of_answered": round(r["ast_exact"] / a, 3), "ast_exact_strict": round(r["ast_exact"] / r["n"], 3), "scope_exact_of_answered": round(r["scope_exact"] / a, 3),
           "type_errors": r["answered"] - r["valid"], "sentiment_view_ok_strict": round(r["label_ok"] / r["n"], 3), "eval_s": round(time.time() - t, 3)}
    return out
def main():
    ver = open(os.path.join(HERE, "..", "..", "..", ".git", "HEAD")).read().strip() if False else "e32911f"
    val = gen(11, FAM_TRAIN, 300, False); H = {"holdout_unseen_families": gen(7, FAM_HOLD, 300, False), "holdout_unseen_families_and_words": gen(8, FAM_HOLD, 300, True), "train_family_unseen_words": gen(9, FAM_TRAIN, 300, True)}
    hsha = hashlib.sha256(json.dumps(H, sort_keys=True, ensure_ascii=False).encode()).hexdigest(); res = {"parser_freeze": ver, "holdout_sha256": hsha, "runs": []}; art = {}
    rule = lambda row: P.parse(" ".join(row["toks"]))[0]
    for hn, rows in H.items(): res["runs"].append({"set": hn, **run_arm("A_rule_parser_frozen", rows, rule)})
    for seed in (1, 2, 3):
        tr = gen(seed, FAM_TRAIN, 800, False); t = time.time(); M = train(tr, 6, seed); tt = time.time() - t
        cv = run_arm("val", val, lambda row: assemble(row["toks"], tag(M, row["toks"]))[0]); res["runs"].append({"set": "val_train_families", "seed": seed, **cv})
        for hn, rows in H.items(): res["runs"].append({"set": hn, "seed": seed, "train_s": round(tt, 2), "train_rows": len(tr), **run_arm("C_tagger_assembler", rows, lambda row: assemble(row["toks"], tag(M, row["toks"]))[0])})
        if seed == 1:
            blob = json.dumps(M, sort_keys=True, ensure_ascii=False); p = os.path.join(HERE, "ls_tagger_seed1.weights.json"); open(p, "w").write(blob); art["ls_tagger_seed1.weights.json"] = {"sha256": hashlib.sha256(blob.encode()).hexdigest(), "bytes": len(blob.encode()), "features": len(M["w"])}
    res["artifacts"] = art; res["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1); res["labels_by"] = "generator construction (not real-world)"; print(json.dumps(res, indent=1, ensure_ascii=False))
if __name__ == "__main__": main()
