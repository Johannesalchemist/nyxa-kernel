#!/usr/bin/env python3
"""Independent verifier (Python re-implementation, does not import the runtime JS) for nyxa-newsroom-raw-v1 records read back via
nyxa.evidence.newsroom. usage: verify_evidence.py <readback.json> -> verification-matrix.json + summary on stdout"""
import hashlib, json, sys
CONTENT_KEYS = ["newsroom_task_id", "participant", "provider", "requested_model", "actual_model", "request_id", "provider_output_sha256", "started_at", "completed_at", "status", "error_code", "output"]
def canon(v):
    if isinstance(v, list): return "[" + ",".join(canon(x) for x in v) + "]"
    if isinstance(v, dict): return "{" + ",".join(json.dumps(k, ensure_ascii=False) + ":" + canon(v[k]) for k in sorted(v)) + "}"
    return json.dumps(v, ensure_ascii=False)
sha = lambda s: hashlib.sha256(s.encode("utf-8")).hexdigest()
FAMILY = {"openai": "openai/", "kimi": "moonshotai/", "qwen": "qwen/"}
d = json.load(open(sys.argv[1])); res = d.get("data", {}).get("result", d)
runs = [f"{t}-{a}-{r}" for t in ("T1", "T2") for a in "ABC" for r in (1, 2)]
expected = {(run, p) for run in runs if run != "T1-A-1" for p in ("openai", "kimi", "qwen")}
rows, seen = [], {}
for e in res["records"]:
    r = e.get("record") or {}; body = {k: v for k, v in r.items() if k != "record_sha256"}
    key = (r.get("run_id"), r.get("participant"))
    checks = {
        "server_integrity": e.get("integrity"),
        "output_present": isinstance(r.get("output"), str) and len(r["output"]) > 0,
        "output_sha256": isinstance(r.get("output"), str) and sha(r["output"]) == r.get("output_sha256"),
        "provider_hash_eq": r.get("provider_output_sha256") == r.get("output_sha256"),
        "content_sha256": sha(canon({k: r.get(k) for k in CONTENT_KEYS})) == r.get("content_sha256"),
        "record_sha256": sha(canon(body)) == r.get("record_sha256"),
        "model_family": str(r.get("actual_model", "")).startswith(FAMILY.get(r.get("participant"), "?")),
        "model_identity": r.get("requested_model") == r.get("actual_model"),
        "request_id": bool(r.get("request_id")),
        "provenance": r.get("experiment_id") == "exp-ab-02" and r.get("run_id") in runs and bool(r.get("newsroom_task_id")),
        "governance_allow": (r.get("governance") or {}).get("gamma_outcome") == "ALLOW",
        "status_ok": r.get("status") == "ok", "no_flags": r.get("flags") == [],
        "ref_matches": e.get("ref") == f"{r.get('newsroom_task_id')}/{r.get('participant')}"}
    ok = all(v is True or v == "ok" for v in checks.values())
    if key in seen: checks["duplicate_key"] = True; ok = False
    seen[key] = r.get("newsroom_task_id")
    rows.append({"run": key[0], "participant": key[1], "newsroom_task_id": r.get("newsroom_task_id"), "actual_model": r.get("actual_model"), "request_id": r.get("request_id"),
                 "output_sha256": r.get("output_sha256"), "verified": ok, "checks": checks})
tasks_per_run = {}
for row in rows: tasks_per_run.setdefault(row["run"], set()).add(row["newsroom_task_id"])
missing = sorted(f"{a}/{b}" for a, b in expected - set(seen)); unexpected = sorted(f"{a}/{b}" for a, b in set(seen) - expected)
summary = {"records_read": len(rows), "expected": len(expected), "verified": sum(r["verified"] for r in rows), "missing": missing, "unexpected": unexpected,
           "runs_with_multiple_task_ids": sorted(k for k, v in tasks_per_run.items() if len(v) != 1), "truncated_readback": res.get("truncated"),
           "failed": [{"run": r["run"], "participant": r["participant"], "failed_checks": [k for k, v in r["checks"].items() if not (v is True or v == "ok")]} for r in rows if not r["verified"]]}
json.dump({"summary": summary, "matrix": sorted(rows, key=lambda x: (x["run"] or "", x["participant"] or ""))}, open("verification-matrix.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(summary, indent=1))
