"""Synthetic DE/EN keyphrase generator v2. Gold = the document's topic phrases; DISTRACTOR phrases come from the SAME pool, so phrase/word membership carries no signal.
Signals that remain legitimate: repetition, definitional/focus cues, title. Splits: train families/domains vs held-out families (new cue wording + new word order) and held-out domains.
Interim gold is BY CONSTRUCTION; an independently annotated holdout is a separate step (holdout_unannotated export)."""
import random
DOM = {  # domain -> (EN phrases, DE phrases, EN neutral words, DE neutral words)
 "energy": ("solar panel,wind turbine,heat pump,fuel cell,power grid,battery storage", "Sonnenkollektor,Windkraftanlage,Wärmepumpe,Brennstoffzelle,Stromnetz,Batteriespeicher", "output,cost,season,demand,capacity", "Leistung,Kosten,Jahreszeit,Nachfrage,Kapazität"),
 "medicine": ("blood pressure,immune system,clinical trial,heart valve,gene therapy,pain relief", "Blutdruck,Immunsystem,klinische Studie,Herzklappe,Gentherapie,Schmerzlinderung", "patient,dose,effect,symptom,risk", "Patient,Dosis,Wirkung,Symptom,Risiko"),
 "finance": ("interest rate,stock market,credit risk,tax reform,bond yield,exchange rate", "Zinssatz,Aktienmarkt,Kreditrisiko,Steuerreform,Anleiherendite,Wechselkurs", "price,quarter,investor,margin,trend", "Preis,Quartal,Anleger,Marge,Trend"),
 "transport": ("railway line,electric bus,traffic jam,cargo ship,bicycle lane,airport hub", "Bahnstrecke,Elektrobus,Verkehrsstau,Frachtschiff,Radweg,Flughafendrehkreuz", "route,schedule,speed,fleet,passenger", "Strecke,Fahrplan,Tempo,Flotte,Fahrgast"),
 "food": ("olive oil,sourdough bread,cheese rind,spice blend,fish stock,fruit jam", "Olivenöl,Sauerteigbrot,Käserinde,Gewürzmischung,Fischfond,Fruchtaufstrich", "taste,recipe,harvest,texture,storage", "Geschmack,Rezept,Ernte,Textur,Lagerung"),
 "software": ("source code,database index,memory leak,load balancer,unit test,version control", "Quelltext,Datenbankindex,Speicherleck,Lastverteiler,Komponententest,Versionsverwaltung", "release,bug,server,latency,team", "Release,Fehler,Server,Latenz,Team"),
 "ocean": ("coral reef,tidal wave,deep trench,sea turtle,salt marsh,fishing quota", "Korallenriff,Gezeitenwelle,Tiefseegraben,Meeresschildkröte,Salzwiese,Fangquote", "current,depth,species,coast,survey", "Strömung,Tiefe,Art,Küste,Erhebung"),
 "education": ("reading skill,school budget,exam stress,teacher training,online course,learning gap", "Lesekompetenz,Schulbudget,Prüfungsstress,Lehrerausbildung,Onlinekurs,Bildungslücke", "pupil,grade,class,term,policy", "Schüler,Note,Klasse,Halbjahr,Regelung"),
 "law": ("data protection,rent contract,patent claim,court ruling,labour union,trade secret", "Datenschutz,Mietvertrag,Patentanspruch,Gerichtsurteil,Gewerkschaft,Geschäftsgeheimnis", "clause,party,case,period,dispute", "Klausel,Partei,Fall,Frist,Streit")}
TRAIN_DOM = ["energy", "medicine", "finance", "transport", "food", "software"]; HOLD_DOM = ["ocean", "education", "law"]
S = {"en": "the a of and to in is was with that for it on as at by this from are were has have its their these".split(), "de": "der die das und zu in ist war mit dass für es auf als an von dies sind waren hat haben sein ihre diese den dem des einen eine".split()}
FILL = {"en": ["Many people follow this closely every year.", "The discussion continued for several weeks.", "Experts disagree about the details.", "Reports from the region were mixed."], "de": ["Viele Menschen verfolgen das jedes Jahr genau.", "Die Diskussion dauerte mehrere Wochen.", "Fachleute streiten über die Einzelheiten.", "Die Berichte aus der Region waren uneinheitlich."]}
# cue sentence families: train vs held-out wording / order
CUE = {"en": {"train": ["{K} is defined as a method that people use.", "In this text, {K} is the main subject.", "Here we describe {K} in detail."], "hold": ["The focus of this piece is {K}, nothing else.", "Everything below centres on {K}.", "What follows is a closer look at {K}."], "probe": ["Our subject today: {K}.", "Consider {K} first and foremost.", "This note exists because of {K}."]},
       "de": {"train": ["{K} bezeichnet ein Verfahren, das Menschen nutzen.", "In diesem Text ist {K} das Hauptthema.", "Hier beschreiben wir {K} im Detail."], "hold": ["Im Mittelpunkt dieses Beitrags steht {K}, sonst nichts.", "Alles Folgende dreht sich um {K}.", "Es folgt ein genauerer Blick auf {K}."], "probe": ["Unser Thema heute: {K}.", "Zuerst und vor allem geht es um {K}.", "Diese Notiz gibt es wegen {K}."]}}
MENT = {"en": {"train": ["The {n} of {K} changed {a}.", "People talk about {K} often."], "hold": ["{K} was in the news again, and the {n} surprised some.", "Because of {K}, the {n} moved {a}."], "probe": ["{K} keeps showing up, and the {n} reflects it {a}.", "Once more {K}: the {n} shifted {a}."]},
        "de": {"train": ["Die {n} von {K} änderte sich {a}.", "Man spricht oft über {K}."], "hold": ["{K} stand wieder in den Nachrichten, und die {n} überraschte manche.", "Wegen {K} bewegte sich die {n} {a}."], "probe": ["{K} taucht ständig auf, und die {n} zeigt es {a}.", "Wieder {K}: die {n} verschob sich {a}."]}}
DIST = {"en": {"train": ["Unlike {D}, this topic is stable.", "Some also mention {D} in passing."], "hold": ["{D} is covered elsewhere, not here.", "A side note: {D} came up once in the debate."], "probe": ["Somebody raised {D} once, but that is another story.", "{D} was brought up by a guest and quickly dropped."]},
        "de": {"train": ["Anders als {D} ist dieses Thema stabil.", "Manche erwähnen auch {D} am Rande."], "hold": ["{D} wird anderswo behandelt, nicht hier.", "Nebenbei: {D} kam einmal in der Debatte vor."], "probe": ["Jemand brachte {D} einmal auf, aber das ist eine andere Geschichte.", "{D} wurde von einem Gast erwähnt und schnell fallengelassen."]}}
ADV = {"en": ["slowly", "quickly", "again"], "de": ["langsam", "schnell", "erneut"]}
def phrases(lang, doms): return [(p, d) for d in doms for p in DOM[d][0 if lang == "en" else 1].split(",")]
def doc(rng, lang, fam, doms, hard=False):
    allp = phrases(lang, list(DOM)); cand = phrases(lang, doms); nk = rng.choice([2, 3])
    ks = [p for p, _ in rng.sample(cand, nk)]; pool = [p for p, _ in allp if p not in ks]; ds = rng.sample(pool, 2)           # distractors from the WHOLE pool (all domains)
    dom = [d for p, d in cand if p == ks[0]][0]; nw = DOM[dom][2 if lang == "en" else 3].split(","); sents = []
    title = ks[0].capitalize() if lang == "en" else ks[0]; kk = {k: (2 if hard else rng.choice([3, 4, 5])) for k in ks}; dd = {d: (3 if hard else rng.choice([1, 2])) for d in ds}
    cues = CUE[lang][fam]; ments = MENT[lang][fam]; dts = DIST[lang][fam]
    for k in ks: sents.append(rng.choice(cues).format(K=k) if not hard else rng.choice(FILL[lang]))                       # hard: no definitional cue for keys
    for k in ks:
        for _ in range(max(0, kk[k] - 1)): sents.append(rng.choice(ments).format(K=k, n=rng.choice(nw), a=rng.choice(ADV[lang])))
    for d in ds:
        for _ in range(dd[d]): sents.append(rng.choice(dts).format(D=d))
    for _ in range(rng.choice([3, 5])): sents.append(rng.choice(FILL[lang]))
    rng.shuffle(sents); text = ((title + ".\n") if not hard else "") + " ".join(sents)
    return {"text": text, "gold": sorted(k.lower() for k in ks), "lang": lang, "fam": fam, "domains": sorted({d for p, d in cand if p in ks}), "hard": hard}
def build(seed, n, fam, doms, hard=False):
    rng = random.Random(seed); return [doc(rng, ["en", "de"][i % 2], fam, doms, hard) for i in range(n)]
