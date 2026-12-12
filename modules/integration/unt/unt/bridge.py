"""Python-Seite der JSON-Bruecke (unt-bridge-v1). Kein Netz, keine Schreibzugriffe; ruft node mit Timeout. Fehler → BridgeError (fail closed)."""
import json, os, subprocess
H = os.path.dirname(os.path.abspath(__file__)); MJS = os.path.abspath(os.path.join(H, "..", "bridge", "unt_bridge.mjs")); SCHEMA = "unt-bridge-v1"
class BridgeError(Exception): pass
def call(cmd, input=None, timeout=20):
    req = json.dumps({"schema": SCHEMA, "cmd": cmd, "input": input or {}})
    try: r = subprocess.run(["node", MJS], input=req, capture_output=True, text=True, timeout=timeout)
    except Exception as e: raise BridgeError(f"bridge_exec:{type(e).__name__}")
    try: o = json.loads(r.stdout)
    except Exception: raise BridgeError(f"bridge_bad_output:{r.stderr[:200]}")
    if o.get("schema") != SCHEMA: raise BridgeError("bridge_schema_mismatch")
    if not o.get("ok"): raise BridgeError(o.get("error", "unknown"))
    return o["output"]
