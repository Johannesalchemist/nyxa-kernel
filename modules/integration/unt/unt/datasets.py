"""UNT-01B Dataset Manager: Provenienz/Lizenz, Pruefsummen, Dedup, Leakage, Splittrennung, PII-Scan. stdlib only."""
import hashlib, re
from .contracts import sha, canon
LICENSE_OK = {"SYNTHETIC", "CLEARED"}; LICENSE_RESTRICTED = {"UNCLEARED_RESEARCH_ONLY"}
PII = [("email", re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")), ("iban", re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b")), ("phone", re.compile(r"\b\+?\d[\d /-]{8,}\d\b"))]
def norm(t): return re.sub(r"\W+", " ", str(t).lower()).strip()
def rec_text(r): return r["text"] if isinstance(r, dict) and "text" in r else canon(r)
def rec_hash(r): return hashlib.sha256(norm(rec_text(r)).encode()).hexdigest()
def shingles(t, n=3): w = norm(t).split(); return {" ".join(w[i:i + n]) for i in range(max(1, len(w) - n + 1))}
def jacc(a, b): return len(a & b) / len(a | b) if a and b else 0.0
class DatasetError(Exception): pass
def passport(name, version, splits, license_status, provenance, synthetic, languages=("de",), sealed=("holdout",), notes=""):
    """Dataset-Passport: Pruefsummen je Split, Lizenz, Provenienz. splits: {name: [records]}."""
    return {"schema": "unt-dataset-passport-v1", "name": name, "version": version, "license_status": license_status, "provenance": provenance, "synthetic": synthetic, "languages": list(languages),
            "sealed_splits": list(sealed), "splits": {k: {"n": len(v), "sha256": sha([rec_hash(r) for r in v])} for k, v in splits.items()}, "notes": notes}
def check(pp, splits, near=0.8, allow_restricted=False):
    """Prueft Passport gegen Daten. Rueckgabe: Report; wirft DatasetError bei hartem Verstoss (fail closed)."""
    rep = {"passport_sha256": sha(pp), "findings": [], "ok": True}
    def bad(k, d): rep["findings"].append({"check": k, **d}); rep["ok"] = False
    if pp["license_status"] not in LICENSE_OK and not (allow_restricted and pp["license_status"] in LICENSE_RESTRICTED): bad("license", {"status": pp["license_status"]})
    if not pp.get("provenance"): bad("provenance", {"missing": True})
    for k, v in splits.items():
        p = pp["splits"].get(k)
        if not p or p["n"] != len(v) or p["sha256"] != sha([rec_hash(r) for r in v]): bad("checksum", {"split": k})
    if "train" not in splits or "val" not in splits: bad("splits_required", {"need": ["train", "val"]})
    seen = {}; hs = {k: [rec_hash(r) for r in v] for k, v in splits.items()}
    for k, v in hs.items():
        d = len(v) - len(set(v))
        if d: bad("dedup_within", {"split": k, "duplicates": d})
    names = list(splits)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            ex = set(hs[a]) & set(hs[b])
            if ex: bad("leakage_exact", {"splits": [a, b], "n": len(ex)})
    sh = {k: [shingles(rec_text(r)) for r in v] for k, v in splits.items()}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            n = sum(1 for x in sh[a] for y in sh[b] if jacc(x, y) >= near)
            if n and pp["synthetic"]: rep.setdefault("warnings", []).append({"check": "near_duplicates_synthetic_templates", "splits": [a, b], "pairs": n, "note": "Template-Generator: Beinahe-Gleichheit erwartbar; Schutz ueber exakte Dedup + Familien-Holdouts + Shortcut-Audit"})
            elif n: bad("leakage_near", {"splits": [a, b], "pairs": n, "jaccard>=": near})
    for k, v in splits.items():
        for name, rx in PII:
            n = sum(1 for r in v if rx.search(rec_text(r)))
            if n: bad("pii", {"split": k, "kind": name, "records": n})
    rep["adversarial_present"] = any("adversarial" in k or k.startswith("F") for k in splits)
    rep["sealed"] = pp["sealed_splits"]
    if not rep["ok"]: raise DatasetError(canon(rep["findings"]))
    return rep
