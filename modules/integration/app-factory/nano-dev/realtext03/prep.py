#!/usr/bin/env python3
"""Schritt 1 (Datenqualitaet/Leckage, VOR jedem Modell): Dubletten innerhalb/zwischen train/validation/test, Dokument-Split, Filter, Trainingsstichprobe. Ausgabe splits_20261211.json + prep_report_20261211.json.
Test wird hier NUR automatisiert auf Dubletten gehasht (keine Inhaltssicht, keine Modellentwicklung)."""
import json, random, re, hashlib, collections, sys
sys.path.insert(0, "."); import rt03
spl = {s: rt03.load(s) for s in ("train", "validation", "test")}
rep = {"files_sha256": rt03.SHA, "rows": {s: len(r) for s, r in spl.items()}, "exact": {}, "near": {}}
# exakte Dubletten (normalisierter Text), URL, Titel
seen = {}; rem = {s: set() for s in spl}
for s in ("train", "validation", "test"):
    for r in spl[s]:
        h = rt03.norm_hash(r["text"]); u = r["url"]
        for key in (("t", h), ("u", u)):
            if key in seen and seen[key][0] != (s, r["id"]):
                rep["exact"].setdefault(f"{seen[key][0][0]}->{s}:{key[0]}", 0); rep["exact"][f"{seen[key][0][0]}->{s}:{key[0]}"] += 1
                if s != "train" or seen[key][0][0] == "train": rem[s].add(r["id"])    # spaeteres Vorkommen entfernen (val/test zuerst gegen train, test gegen val)
            else: seen[key] = ((s, r["id"]),)
# Beinahe-Dubletten ueber gesampelte 8-Gramm-Hashes
idx = collections.defaultdict(list); sets = {}
for s in ("train", "validation", "test"):
    for r in spl[s]:
        sh = rt03.sampled(r["text"]); sets[(s, r["id"])] = sh
        for h in sh: idx[h].append((s, r["id"]))
order = {"train": 0, "validation": 1, "test": 2}
for s in ("validation", "test"):
    for r in spl[s]:
        k = (s, r["id"]); sh = sets[k]
        if len(sh) < 5: continue
        c = collections.Counter(o for h in sh for o in idx[h] if o != k and order[o[0]] <= order[s])
        for o, n in c.items():
            if n / min(len(sh), len(sets[o])) >= 0.5: rem[s].add(r["id"]); rep["near"][f"{o[0]}->{s}"] = rep["near"].get(f"{o[0]}->{s}", 0) + 1; break
# train: Dubletten zu val/test ausschliessen (Leckage-Schutz fuer Training)
for s in ("validation", "test"):
    for r in spl[s]:
        k = (s, r["id"]); sh = sets[k]
        if len(sh) < 5: continue
        c = collections.Counter(o for h in sh for o in idx[h] if o[0] == "train")
        for o, n in c.items():
            if n / min(len(sh), len(sets[o])) >= 0.5: rem["train"].add(o[1])
rep["removed"] = {s: len(v) for s, v in rem.items()}
out = {}
for s in spl:
    keep = [r["id"] for r in spl[s] if r["id"] not in rem[s] and len(rt03.n03.sents(r["text"])) >= 3 and r["summary"].strip()]
    out[s] = keep; rep.setdefault("kept", {})[s] = len(keep)
rng = random.Random(7); out["train_sample"] = sorted(rng.sample(out["train"], 4000)); rep["train_sample"] = 4000
rep["ids_disjoint"] = {"train&validation": len(set(out["train"]) & set(out["validation"])), "train&test": len(set(out["train"]) & set(out["test"])), "validation&test": len(set(out["validation"]) & set(out["test"]))}
json.dump(out, open("splits_20261211.json", "w")); rep["splits_sha256"] = hashlib.sha256(open("splits_20261211.json", "rb").read()).hexdigest()
json.dump(rep, open("prep_report_20261211.json", "w"), indent=1, sort_keys=True); print(json.dumps(rep, indent=1, sort_keys=True))
