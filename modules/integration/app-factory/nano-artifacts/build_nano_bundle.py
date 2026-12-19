#!/usr/bin/env python3
"""Pack a nyxa-nano-artifact-v0 directory into ONE bundle file for the Android slot (`nano.NN.<role>.bin`).
Bundle = UTF-8 JSON {"schema":"nyxa-nano-bundle-v0","manifest":<manifest.json>,"weights":"<weights.json text>"}.
The weights text is carried as a string so the SHA-256 in manifest.files['weights.json'] binds the exact bytes.
Also writes reference.json: Python-reference output (lang, margin) for every vectors.json case (parity oracle).
Usage: build_nano_bundle.py <artifact_dir> <out_dir>"""
import hashlib, json, os, sys
src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
man = json.load(open(os.path.join(src, "manifest.json"), encoding="utf-8"))
wtxt = open(os.path.join(src, "weights.json"), encoding="utf-8").read()
h = hashlib.sha256(wtxt.encode("utf-8")).hexdigest()
assert h == man["files"]["weights.json"], "weights hash differs from manifest"
b = json.dumps({"schema": "nyxa-nano-bundle-v0", "manifest": man, "weights": wtxt}, ensure_ascii=False, sort_keys=True)
open(os.path.join(out, "bundle.bin"), "w", encoding="utf-8").write(b)
sys.path.insert(0, src); import infer
cases = json.load(open(os.path.join(src, "vectors.json"), encoding="utf-8"))["cases"]
extra = ["", "   ", "hello world", "Ünïcödé straße", "日本語のテキスト", "x"]
ref = [dict(text=c["text"], expect=c["expect"], **infer.infer(c["text"])) for c in cases]
ref += [dict(text=t, expect=None, **infer.infer(t)) for t in extra]
json.dump({"weights_sha256": h, "cases": ref}, open(os.path.join(out, "reference.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({"bundle_sha256": hashlib.sha256(b.encode()).hexdigest(), "weights_sha256": h, "bytes": len(b.encode()), "cases": len(ref)}))
