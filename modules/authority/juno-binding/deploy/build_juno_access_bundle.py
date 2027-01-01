#!/usr/bin/env python3 -I
"""Builds the JUNO-BIND-01 Human-Gate bundle from Juno's PUBLIC key (output of `juno_client.mjs keygen`) - deterministic for identical inputs.
usage: build_juno_access_bundle.py <keygen.json> <out_dir> [--not-before EPOCH --not-after EPOCH] [--audience A]
Writes <out_dir>/nyxa-juno-access.sh and nyxa-juno-access.json ({"display": <=300 chars}). Never reads or accepts a private key."""
import base64, hashlib, json, re, sys, pathlib
HERE = pathlib.Path(__file__).resolve().parent; MOD = HERE.parent.parent
def die(m): sys.exit("build error: " + m)
a = sys.argv[1:]
if len(a) < 2: die(__doc__)
opt = {a[i][2:]: a[i + 1] for i in range(2, len(a) - 1, 2) if a[i].startswith("--")}
k = json.loads(pathlib.Path(a[0]).read_text())
if set(k) != {"key_id", "actor", "public_key_pem"} or k["actor"] != "juno" or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,79}", k["key_id"]): die("keygen json shape/actor/key_id")
pem = k["public_key_pem"]
if "PRIVATE" in pem or not pem.startswith("-----BEGIN PUBLIC KEY-----"): die("not a public key")
der = base64.b64decode("".join(pem.strip().splitlines()[1:-1]))
if not der.startswith(bytes.fromhex("302a300506032b6570032100")) or len(der) != 44: die("not an Ed25519 SPKI public key")
nb = int(opt.get("not-before", 0)); na = int(opt.get("not-after", 0))
if not (nb > 1_700_000_000 and na > nb and na - nb <= 200 * 86400): die("--not-before/--not-after required (epoch seconds, validity <= 200 days)")
aud = opt.get("audience", "nyxa-juno-mcp:server-b")
if not re.fullmatch(r"[a-z0-9][a-z0-9:._-]{2,79}", aud): die("--audience: only [a-z0-9:._-], 3-80 chars (value is embedded in shell source)")
files = {"bridge-actor-bound.cjs": MOD / "actor-binding/bridge-actor-bound.cjs", "tailscaleIdentity.cjs": MOD / "actor-binding/tailscaleIdentity.cjs",
         "attest/actorAttestation.mjs": MOD / "actor-attestation/actorAttestation.mjs", "attest/passkeyAuthorityV1.js": MOD / "actor-attestation/passkeyAuthorityV1.excerpt.js"}
blobs = {n: p.read_bytes() for n, p in files.items()}; blobs["attest/package.json"] = b'{"type":"module","private":true}\n'
payloads = "\n".join(f'"{n}") echo \'{base64.b64encode(b).decode()}\';;' for n, b in blobs.items())
hashes = " ".join(f"[{n}]={hashlib.sha256(b).hexdigest()}" for n, b in blobs.items())
reg = json.dumps({"version": 1, "audience": aud, "revoked_key_ids": [], "passports": [{"key_id": k["key_id"], "actor": "juno", "public_key_pem": pem,
      "actions": ["nyxa_transport_read"], "scope_prefixes": ["juno-read:/"], "not_before": nb, "not_after": na}]}, indent=1, sort_keys=True)
t = (HERE / "juno_access_bundle.sh.tmpl").read_text()
for tok, val in {"@@KEY_ID@@": k["key_id"], "@@AUDIENCE@@": aud, "@@PAYLOADS@@": payloads, "@@HASHES@@": hashes, "@@REGISTRY@@": reg,
                 "@@UNIT@@": (HERE / "juno.unit.tmpl").read_text().rstrip("\n"), "@@APACHE@@": (HERE / "juno-mcp.apache.tmpl").read_text().rstrip("\n")}.items():
    if tok not in t: die("token missing " + tok)
    t = t.replace(tok, val)
out = pathlib.Path(a[1]); out.mkdir(parents=True, exist_ok=True); sh = out / "nyxa-juno-access.sh"; sh.write_text(t); sh.chmod(0o755)
sha = hashlib.sha256(sh.read_bytes()).hexdigest()
disp = f"JUNO-BIND-01: eigene read-only Bridge 127.0.0.1:39283, Apache /juno/mcp, Kanal data-juno->juno, Passport {k['key_id']} (nur Public Key). Alte /mcp-Allowlist unveraendert."
assert len(disp) <= 300
(out / "nyxa-juno-access.json").write_text(json.dumps({"display": disp}, ensure_ascii=True) + "\n")
print(json.dumps({"bundle": str(sh), "sha256": sha, "bytes": sh.stat().st_size, "display_len": len(disp)}))
