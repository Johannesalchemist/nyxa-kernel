#!/usr/bin/env python3
"""Nano.03 Realtext DEV-Artefakt (kein Qualifikationsnachweis). Aufruf: <outdir>. Synthetisch/handgeschriebene Testvektoren (keine Korpustexte im Artefakt)."""
import json, os, shutil, sys, hashlib
HERE = os.path.dirname(os.path.abspath(__file__)); RT = os.path.join(HERE, "..", "nano-dev", "realtext03"); LS = os.path.join(HERE, "..", "..", "..", "cognition", "lingua-semantica")
sys.path[:0] = [HERE]; import build_nano_artifacts as B
def main(out):
    name = "nano03-realtext-v1-dev"; d = os.path.join(out, name); shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    models = {a: json.load(open(os.path.join(RT, "models", a + ".json"))) for a in ("PreSem", "RealBase")}
    for m in models.values(): m.pop("features", None)
    infer_src = open(os.path.join(HERE, "nano03_realtext_infer.py"), "rb").read()
    files = {"weights.json": B.jdump(models), "infer.py": infer_src, "ls_parser.py": open(os.path.join(LS, "ls_parser.py"), "rb").read(), "ls_contract.py": open(os.path.join(LS, "ls_contract.py"), "rb").read(), "selftest.py": B.SELFTEST.encode()}
    texts = ["Officials said the new bridge will open on Monday. The mayor did not attend the ceremony. Traffic was heavy across the city. Residents in Springfield welcomed the project, which cost 40 million dollars. Critics say the work was never needed.",
             "The company reported strong profits. Shares rose 5 percent. Analysts at Goldman Sachs and Morgan Stanley expect further gains. The chief executive declined to comment.",
             "A storm hit the coast overnight. No injuries were reported. Rescue teams searched the area. Power was restored by noon."]
    sys.path.insert(0, d)
    for k, b in files.items(): open(os.path.join(d, k), "wb").write(b)
    import importlib.util; spec = importlib.util.spec_from_file_location("infer", os.path.join(d, "infer.py")); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    cases = [{"text": t, "expect": m.infer(t)["label"]} for t in texts]; files["vectors.json"] = B.jdump({"cases": cases}); open(os.path.join(d, "vectors.json"), "wb").write(files["vectors.json"])
    man = {"schema": "nyxa-nano-artifact-v0", "slot": "nano.03", "name": name, "status": "DEV_ARTEFACT", "production": "NO-GO", "install": "kein Deployment; lokal entpacken und selftest.py ausfuehren", "runtime": "python>=3.9 stdlib only",
           "files": {k: B.sha(b) for k, b in sorted(files.items())}, "metrics": {"see": "nano-dev/realtext03/test_report_20261211.json"}, "limits": ["Englisch, VOA-Newswire (LR-Sum), extraktiv k=2", "unterliegt Lead-2 auf validation (kein Gate bestanden)", "nicht qualifiziert"],
           "synthetic_only": False, "license_data": "LR-Sum CC BY 4.0 (Palen-Michel & Lignos 2023); keine Korpustexte im Artefakt", "freeze_manifest_sha256": hashlib.sha256(open(os.path.join(RT, "freeze_manifest_20261211.json"), "rb").read()).hexdigest()}
    shutil.rmtree(os.path.join(d, "__pycache__"), ignore_errors=True)
    open(os.path.join(d, "manifest.json"), "wb").write(B.jdump(man)); print(json.dumps({"dir": d, "bytes": sum(os.path.getsize(os.path.join(d, f)) for f in os.listdir(d))}))
if __name__ == "__main__": main(sys.argv[1])
