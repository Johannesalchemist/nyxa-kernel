"""SIL-02 synthetic relation-pair generator (DE/EN). Classes: identical, paraphrase, supplement, contradiction, distractor.
Families: train, val, dev, hold, probe (verbs/shapes/negation/connective/distractor differ per family). Entities split by role (learn vs final)."""
import random
CLASSES = ["identical", "paraphrase", "supplement", "contradiction", "distractor"]
FAMS = ["train", "val", "dev", "hold", "probe"]; FI = {f: i for i, f in enumerate(FAMS)}
# concept -> per-family (en_past, en_inf, de_pp, de_inf); unit (en, de)
V = {
 "produce": [("produced","produce","produziert","produzieren"),("manufactured","manufacture","hergestellt","herstellen"),("built","build","gebaut","bauen"),("assembled","assemble","montiert","montieren"),("fabricated","fabricate","gefertigt","fertigen")],
 "sell":    [("sold","sell","verkauft","verkaufen"),("marketed","market","vermarktet","vermarkten"),("traded","trade","gehandelt","handeln"),("shipped","ship","geliefert","liefern"),("distributed","distribute","vertrieben","vertreiben")],
 "harvest": [("harvested","harvest","geerntet","ernten"),("gathered","gather","eingebracht","einbringen"),("collected","collect","gesammelt","sammeln"),("picked","pick","gepflueckt","pflücken"),("reaped","reap","eingefahren","einfahren")],
 "export":  [("exported","export","exportiert","exportieren"),("dispatched","dispatch","versandt","versenden"),("sent abroad","send abroad","ausgeführt","ausführen"),("forwarded","forward","weitergeleitet","weiterleiten"),("freighted","freight","verfrachtet","verfrachten")],
 "generate":[("generated","generate","erzeugt","erzeugen")]*5, "supply":[("supplied","supply","bereitgestellt","bereitstellen")]*5,
 "enroll":  [("enrolled","enroll","aufgenommen","aufnehmen")]*5, "graduate":[("graduated","graduate","verabschiedet","verabschieden")]*5}
UNITS = {"produce": [("devices", "Geräte"), ("machines", "Maschinen")], "sell": [("devices", "Geräte"), ("parts", "Teile")], "harvest": [("tons of grain", "Tonnen Getreide"), ("crates of fruit", "Kisten Obst")], "export": [("tons of grain", "Tonnen Getreide"), ("crates of fruit", "Kisten Obst")],
         "generate": [("megawatt hours", "Megawattstunden")], "supply": [("megawatt hours", "Megawattstunden")], "enroll": [("students", "Studierende")], "graduate": [("students", "Studierende")]}
DOMS = {"manuf": ["produce", "sell"], "agri": ["harvest", "export"], "energy": ["generate", "supply"], "edu": ["enroll", "graduate"]}
LEARN_DOMS, FINAL_DOMS = ["manuf", "agri"], ["energy", "edu"]
SYL = ["no", "rvi", "ka", "al", "de", "ru", "mi", "ta", "so", "ve", "lu", "ba", "ko", "ri", "ze", "an", "hu", "pe", "fi", "go"]
def entity(rng, role):
    pool = SYL[:10] if role == "learn" else SYL[10:]; n = "".join(rng.choice(pool) for _ in range(3)).capitalize(); return n + rng.choice([" Ltd", " AG", " Corp", " GmbH"])
SHAPES = {"train": ["active", "fronted"], "val": ["active", "fronted"], "dev": ["active", "aside"], "hold": ["aside", "total", "fronted"], "probe": ["active", "fronted", "unk"]}
NEGF = {"train": "did", "val": "did", "dev": "never", "hold": "never", "probe": "failed"}
CONN = {"train": "because", "val": "because", "dev": "since", "hold": "since", "probe": "owing"}
CL = {"train": [("prices rose", "Preise stiegen", "demand fell", "die Nachfrage sank"), ("costs dropped", "die Kosten sanken", "orders increased", "die Aufträge stiegen")],
      "dev": [("stocks ran low", "die Bestände schrumpften", "output slowed", "die Leistung sank")], "hold": [("wages grew", "die Löhne stiegen", "hiring slowed", "die Einstellungen ließen nach")], "probe": [("rents jumped", "die Mieten sprangen", "buyers left", "die Käufer gingen")]}
FILLER = {"en": ["Reports from the region were mixed.", "The debate went on for weeks.", "Experts disagree about the details."], "de": ["Die Berichte aus der Region waren uneinheitlich.", "Die Debatte dauerte Wochen.", "Fachleute streiten über Einzelheiten."]}
QUEST = {"en": ["Who announced this?", "What happens next?"], "de": ["Wer hat das verkündet?", "Was geschieht als Nächstes?"]}
QUOTE = {"en": ["\"We stay confident,\" said a spokesperson.", "\"No further comment,\" he added."], "de": ["\"Wir bleiben zuversichtlich\", sagte eine Sprecherin.", "\"Kein weiterer Kommentar\", fügte er hinzu."]}
def clause_key(fam): return "train" if fam in ("train", "val") else fam
def rnum(rng):
    while True:
        n = rng.randrange(100, 9000, 10)
        if not 1890 <= n <= 2110: return n
def fact(rng, lang, doms, fam, role):
    d = rng.choice(doms); c = rng.choice(DOMS[d]); u = rng.choice(UNITS[c]); vi = FI[fam] if c in ("produce", "sell", "harvest", "export") else 0
    return {"X": entity(rng, role), "c": c, "d": d, "vi": vi, "N": rnum(rng), "U": u, "Y": rng.randrange(1995, 2024), "lang": lang}
def render(f, shape, neg=None, fam="train"):
    p, i, pp, di = V[f["c"]][f["vi"]]; X, N, Y = f["X"], f["N"], f["Y"]; en = f["lang"] == "en"; U = f["U"][0 if en else 1]
    if en:
        if neg == "did": return f"{X} did not {i} {N} {U} in {Y}."
        if neg == "never": return f"{X} never {p} {N} {U} in {Y}."
        if neg == "failed": return f"{X} failed to {i} {N} {U} in {Y}."
        return {"active": f"{X} {p} {N} {U} in {Y}.", "fronted": f"In {Y}, {X} {p} {N} {U}.", "aside": f"As for {Y}, {X} {p} {N} {U}.", "total": f"{X} {p} a total of {N} {U}, in {Y}.", "unk": f"{X} {p} {N} {U} altogether, and that was in {Y}."}[shape]
    if neg == "did": return f"{X} hat im Jahr {Y} nicht {N} {U} {pp}."
    if neg == "never": return f"{X} hat im Jahr {Y} nie {N} {U} {pp}."
    if neg == "failed": return f"{X} hat es versäumt, im Jahr {Y} {N} {U} zu {di}."
    return {"active": f"{X} hat im Jahr {Y} {N} {U} {pp}.", "fronted": f"Im Jahr {Y} hat {X} {N} {U} {pp}.", "aside": f"Was {Y} betrifft: {X} hat {N} {U} {pp}.", "total": f"{X} hat {N} {U} {pp}, und zwar im Jahr {Y}.", "unk": f"{X} hat, wie bekannt, {N} {U} {pp}, im Jahr {Y}."}[shape]
def causal(lang, pair, order, conn, cap=True):
    e, c = pair[0 if lang == "en" else 1], pair[2 if lang == "en" else 3]
    if order == "swap": e, c = c, e
    if lang == "en": s = {"because": f"{e} because {c}", "since": f"{e}, since {c}", "owing": f"{e} owing to {c}"}[conn]
    else: s = {"because": f"{e}, weil {c}", "since": f"{e}, denn {c}", "owing": f"{e} infolge {c}"}[conn]
    return s[0].upper() + s[1:] + "."
def distr(rng, lang, fam, doms, role):
    k = rng.choice({"train": ["fact"], "val": ["fact", "fill"], "dev": ["fill"], "hold": ["quest", "fill", "fact"], "probe": ["quote", "fill"]}[fam])
    if k == "fact": f = fact(rng, lang, doms, fam, role); return render(f, rng.choice(SHAPES[fam]))
    return rng.choice({"fill": FILLER, "quest": QUEST, "quote": QUOTE}[k][lang])
def pair(rng, fam, doms, role, lang=None, cls=None, sub=None, syn=0.0):
    lang = lang or rng.choice(["en", "de"]); cls = cls or rng.choice(CLASSES); sh = SHAPES[fam]
    if cls == "contradiction": sub = sub or rng.choice(["neg", "num", "causal"])
    elif cls == "supplement": sub = sub or rng.choice(["time", "pred"])
    else: sub = sub or cls
    if sub == "causal":
        pr = rng.choice(CL[clause_key(fam)]); a = causal(lang, pr, "orig", CONN[fam]); b = causal(lang, pr, "swap", CONN[fam]); return {"a": a, "b": b, "cls": cls, "sub": sub, "lang": lang, "fam": fam}
    f = fact(rng, lang, doms, fam, role); s1 = rng.choice(sh); a = render(f, s1)
    if cls == "identical": b = a
    elif cls == "paraphrase" and f["c"] in ("produce", "sell", "harvest", "export") and rng.random() < syn:   # SIL-02 amendment A1: lexical-synonym paraphrase (known train<->val verb pair, same shape)
        g = dict(f); f["vi"], g["vi"] = (0, 1) if rng.random() < .5 else (1, 0); a = render(f, s1); b = render(g, s1); sub = "synonym"
    elif cls == "paraphrase":
        s2 = rng.choice([s for s in sh if s != s1] or sh)
        if s2 == s1: s2 = "fronted" if s1 != "fronted" else "active"
        b = render(f, s2)
    elif sub == "neg": b = render(f, s1 if False else "active", neg=NEGF[fam])
    elif sub == "num":
        g = dict(f); g["N"] = rnum(rng)
        while g["N"] == f["N"]: g["N"] = rnum(rng)
        b = render(g, s1)
    elif sub == "time":
        g = dict(f); g["Y"] = f["Y"] + rng.choice([-5, -3, -2, -1, 1, 2, 3, 5]); b = render(g, s1)
    elif sub == "pred":
        g = dict(f); c2 = [c for c in DOMS[f["d"]] if c != f["c"]][0]; g["c"] = c2; g["U"] = f["U"] if f["U"] in UNITS[c2] else rng.choice(UNITS[c2]); g["vi"] = FI[fam] if c2 in ("produce", "sell", "harvest", "export") else 0; g["N"] = f["N"] if rng.random() < .7 else rnum(rng); b = render(g, s1)   # A1: same number/unit possible -> only verb identity separates it from a synonym paraphrase
    else: b = distr(rng, lang, fam, doms, role)
    return {"a": a, "b": b, "cls": cls, "sub": sub, "lang": lang, "fam": fam}
def build(seed, n, fam, doms, role, syn=0.0):
    rng = random.Random(seed); out = []
    for i in range(n): out.append(pair(rng, fam, doms, role, cls=CLASSES[i % 5], syn=syn))
    return out
if __name__ == "__main__":
    for fam in FAMS:
        for p in build(1, 10, fam, LEARN_DOMS if fam in ("train", "val", "dev") else FINAL_DOMS, "learn" if fam != "hold" else "final")[:10]: print(fam, p["cls"], p["sub"], "|", p["a"], "|", p["b"])
