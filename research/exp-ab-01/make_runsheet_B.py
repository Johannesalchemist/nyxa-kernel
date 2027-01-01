#!/usr/bin/env python3
"""Freezes the live nyxa.experience.recall output (recall-B.json, as returned by the runtime) and builds runsheet-B.json with
exactly the same task prompt and header as arm C. usage: make_runsheet_B.py <recall-output.json>"""
import hashlib, json, sys
P = json.load(open("protocol.json")); raw = json.load(open(sys.argv[1]))
rec = raw.get("data", {}).get("result", raw)              # accept the toolbox envelope or the bare result
assert rec.get("kind") == "verified_order_experiences" and rec.get("count", 0) >= 1, "recall_empty"
txt = json.dumps(rec, ensure_ascii=False, separators=(",", ":")); open("recall-B.json", "w").write(txt + "\n")
hdr = "\n\nVerifizierte Erfahrungen aus NYXAs Autobiografie (vom Server aus Evidence Passports erzeugt, FACT):\n"
runs = {f"B-{r}": {"actor": "chatgpt", "action": "nyxa_newsroom_consult", "target": "newsroom:/consultation", "scope": "newsroom:/",
  "claims": [{"tag": "CLAIM", "statement": f"Experiment exp-ab-01 arm B repetition {r}", "source": "research/exp-ab-01/protocol.json"}],
  "uncertainty": 0.5, "requestedCapabilityClass": "I1", "estimatedIrreversibility": "I1",
  "provenance": {"taskId": "exp-ab-01", "runId": f"B-{r}", "requestingIdentity": "chatgpt"},
  "payload": {"modality": "text", "participants": P["participants"], "prompt": P["task_prompt"] + hdr + txt}} for r in (1, 2)}
json.dump(runs, open("runsheet-B.json", "w"), ensure_ascii=False, indent=1)
for f in ("recall-B.json", "runsheet-B.json"): print(f, hashlib.sha256(open(f, "rb").read()).hexdigest())
