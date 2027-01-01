"""UNT-01B Dataset Manager: Provenienz/Lizenz, Pruefsummen, Dedup, Leakage, Splittrennung, PII-Scan. stdlib only."""
import hashlib, re
from .contracts import sha, canon
LICENSE_OK = {"SYNTHETIC", "CLEARED", "INTERNAL_REDACTED"}; LICENSE_RESTRICTED = {"UNCLEARED_RESEARCH_ONLY"}
PII = [("email", re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")), ("iban", re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b")), ("phone", re.compile(r"\b\+?\d[\d /-]{8,}\d\b"))]
def norm(t): return re.sub(r"\W+", " ", str(t).lower()).strip()
def rec_text(r): return r["text"] if isinstance(r, dict) and "text" in r else canon(r)
def rec_strings(r):
    if isinstance(r, str): yield r
    elif isinstance(r, (int, float)) and not isinstance(r, bool): yield str(r)      # Zahlenfelder (z. B. lange Ziffernfolgen) ebenfalls scannen
    elif isinstance(r, dict):
        for v in r.values(): yield from rec_strings(v)
    elif isinstance(r, (list, tuple)):
        for v in r: yield from rec_strings(v)
ID_RE = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:[-_.][A-Za-z0-9]+)*")      # Kennung muss mit Buchstabe beginnen; reine Ziffernfolgen (= moegliche Telefonnummern) sind NIE ausgenommen
URL_RE = re.compile(r"https?://[^\s]{1,500}")
DATE_RE = re.compile(r"(?<!\d)((?:19|20)\d{2})([-_./]?)(\d{2})\2(\d{2})(?:[T_]?(\d{2})[:.]?(\d{2})(?:[:.]?(\d{2}))?)?(?!\d)")      # Datums-/Zeitstempelfolge mit Zifferngrenzen (Codex R2 + Owner-Pruefung: keine eingebetteten Ziffernfolgen)
def _date_ok(m):
    import datetime
    try: datetime.date(int(m.group(1)), int(m.group(3)), int(m.group(4)))
    except ValueError: return m.group(0)                                  # ungueltiges Datum: nicht ausnehmen
    for g, hi in ((5, 23), (6, 59), (7, 59)):
        if m.group(g) is not None and int(m.group(g)) > hi: return m.group(0)
    return " "
def strip_dates(t): return DATE_RE.sub(_date_ok, t)
def _variants(t):
    """Rohtext + prozentdekodierte Fassungen (Codex R2: %40 in URL-Parametern)."""
    from urllib.parse import unquote
    out = [t]
    for _ in range(2):
        u = unquote(out[-1])
        if u == out[-1]: break
        out.append(u)
    return out
def pii_hits(r, id_fields=(), locator_fields=()):
    """PII-Treffer eines Datensatzes (Namen der Muster). Owner-Entscheidung 13.12.2026: in DEKLARIERTEN Kennungsfeldern (id_fields, hoechstens 80 Zeichen, Format ID_RE) wird nur das Telefonmuster
    ausgenommen (Kennungen wie article-202612130001 sind keine Rufnummern); E-Mail/IBAN bleiben dort aktiv, alle anderen Felder werden voll gescannt. Gleiches gilt (Owner-Entscheidung, 2. Teil) fuer deklarierte Fundstellenfelder (locator_fields, z. B. url) nur bei Format `https?://` ohne Leerzeichen (hoechstens 500 Zeichen): nur das Telefonmuster entfaellt (Datumsfolgen im Pfad sind keine Rufnummern). Die Deklarationen stehen im gebundenen Passport."""
    hits = []
    def walk(x, key=None):
        if isinstance(x, dict):
            for k, v in x.items():
                walk(str(k), None); walk(v, k)                      # Schluessel werden mitgescannt (Codex R2)
        elif isinstance(x, (list, tuple)):
            for v in x: walk(v, key)
        elif isinstance(x, (str, int, float)) and not isinstance(x, bool):
            t = str(x); idf = isinstance(x, str) and ((key in id_fields and len(t) <= 80 and ID_RE.fullmatch(t) is not None) or (key in locator_fields and URL_RE.fullmatch(t) is not None))
            for name, rx in PII:
                for tv in _variants(t):
                    if name == "phone" and idf: tv = strip_dates(tv)     # Ausnahme nur fuer Datums-/Zeitstempelanteile; uebrige Ziffern werden weiter als Rufnummer geprueft
                    if rx.search(tv): hits.append(name); break
    walk(r); return hits
def full_hash(r): return hashlib.sha256(canon(r).encode()).hexdigest()       # bindet Labels/Referenzen/alle Felder (Codex P2-H4)
def rec_hash(r): return hashlib.sha256(norm(rec_text(r)).encode()).hexdigest()
def shingles(t, n=3): w = norm(t).split(); return {" ".join(w[i:i + n]) for i in range(max(1, len(w) - n + 1))}
def jacc(a, b): return len(a & b) / len(a | b) if a and b else 0.0
def stem(w):
    for suf in ("ungen", "ung", "ing", "ed", "es", "en", "er", "e", "s", "n"):
        if len(w) > len(suf) + 2 and w.endswith(suf): return w[:-len(suf)]
    return w
STOP = set("the a an of to in on at is are was were be it this that and or for with der die das den dem ein eine einer und oder ist sind war im in auf zu mit von".split())
def stems(t): return frozenset(stem(w) for w in norm(t).split() if w not in STOP and len(w) > 2)
def sem_sim(a, b):
    """Formulierungs-/Reihenfolge-/Flexions-robuste Aehnlichkeit (Stamm-Mengen-Jaccard). KEINE echte Paraphrasenerkennung (kein Embedding); Grenze dokumentiert."""
    return jacc(stems(a), stems(b))
class DatasetError(Exception): pass
def passport(name, version, splits, license_status, provenance, synthetic, languages=("de",), sealed=("holdout",), notes="", id_fields=(), locator_fields=()):
    """Dataset-Passport: Pruefsummen je Split, Lizenz, Provenienz. splits: {name: [records]}."""
    return {"schema": "unt-dataset-passport-v1", "name": name, "version": version, "license_status": license_status, "provenance": provenance, "synthetic": synthetic, "languages": list(languages),
            "sealed_splits": list(sealed), "id_fields": list(id_fields), "locator_fields": list(locator_fields), "splits": {k: {"n": len(v), "sha256": sha([rec_hash(r) for r in v]), "records_sha256": sha([full_hash(r) for r in v])} for k, v in splits.items()}, "notes": notes}
def check(pp, splits, near=0.8, allow_restricted=False, sem=0.75):
    """Prueft Passport gegen Daten. Rueckgabe: Report; wirft DatasetError bei hartem Verstoss (fail closed)."""
    rep = {"passport_sha256": sha(pp), "findings": [], "ok": True}
    def bad(k, d): rep["findings"].append({"check": k, **d}); rep["ok"] = False
    if pp["license_status"] not in LICENSE_OK and not (allow_restricted and pp["license_status"] in LICENSE_RESTRICTED): bad("license", {"status": pp["license_status"]})
    if not pp.get("provenance"): bad("provenance", {"missing": True})
    for k, v in splits.items():
        p = pp["splits"].get(k)
        if not p or p["n"] != len(v) or p["sha256"] != sha([rec_hash(r) for r in v]): bad("checksum", {"split": k})
        elif "records_sha256" not in p: bad("records_sha256_missing", {"split": k})           # fail closed: Passport ohne Voll-Datensatz-Bindung wird nicht akzeptiert
        elif p["records_sha256"] != sha([full_hash(r) for r in v]): bad("checksum_full_record", {"split": k})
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
        idf = tuple(pp.get("id_fields") or ()); lof = tuple(pp.get("locator_fields") or ())
        for name in [n for n, _ in PII]:
            n = sum(1 for r in v if name in pii_hits(r, idf, lof))
            if n: bad("pii", {"split": k, "kind": name, "records": n})
    st = {k: [stems(rec_text(r)) for r in v] for k, v in splits.items()}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            n = sum(1 for x in st[a] for y in st[b] if x and y and jacc(x, y) >= sem)
            if n and pp["synthetic"]: rep.setdefault("warnings", []).append({"check": "semantic_near_duplicates_synthetic", "splits": [a, b], "pairs": n, "sem>=": sem})
            elif n: bad("leakage_semantic", {"splits": [a, b], "pairs": n, "sem>=": sem})
    rep["adversarial_present"] = any("adversarial" in k or k.startswith("F") for k in splits)
    rep["sealed"] = pp["sealed_splits"]
    if not rep["ok"]: raise DatasetError(canon(rep["findings"]))
    return rep
