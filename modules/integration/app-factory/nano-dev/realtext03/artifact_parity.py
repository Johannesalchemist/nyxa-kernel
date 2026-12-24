#!/usr/bin/env python3
"""Paritaet Artefakt (Stdlib infer.py) vs. Referenzpfad (numpy, rt03/run.py) auf den ersten 300 validation-Dokumenten + Geschwindigkeit/Speicher. Aufruf: <artifact_dir>."""
import json, os, sys, time, resource, importlib.util
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import rt03, run
d = sys.argv[1]; sys.path.insert(0, d); spec = importlib.util.spec_from_file_location("infer", os.path.join(d, "infer.py")); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
sp = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "splits_20261211.json"))); rows = {r["id"]: r for r in rt03.load("validation")}
mod = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "PreSem.json"))); mu, sd, w = map(np.array, (mod["mu"], mod["sd"], mod["w"]))
same = tot = 0; t = 0.0
for i in sp["validation"][:300]:
    r = rows[i]; ss = rt03.n03.sents(r["text"]); F = run.featurize(ss)["sem"]; ref = rt03.select_top(((F - mu) / sd) @ w)
    t0 = time.perf_counter(); got = m.infer(r["text"])["label"]; t += time.perf_counter() - t0; tot += 1; same += got == ",".join(map(str, ref))
print(json.dumps({"docs": tot, "identical_selection": same, "ms_per_doc": round(1000 * t / tot, 2), "peak_rss_mib_incl_reference_path": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)}))
