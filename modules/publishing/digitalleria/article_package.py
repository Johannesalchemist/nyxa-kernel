#!/usr/bin/env python3
"""Digitalleria article package (DE/EN pair + cover image + sources), 2026-11-28 Europe/Berlin. Owner: Johannes Suess.
Generated with Claude Code. Standard library only (runs on Server A as deploy, like the existing publish scripts).

A package is a directory:
  manifest.json   {schema, slug, category, date, author, kicker, image:{file, alt:{de,en}}, sources:[{title,url}],
                   lang:{de:{title, subtitle, description, og_title?, og_description?, body_file}, en:{...}}}
  de.md / en.md   article body (Markdown, teaser before the Grav separator ===, no frontmatter)
  <image file>    cover image (JPEG or PNG; used as hero above the title AND as og:image)
The package digest = sha256(canonical manifest + sha256 of every referenced file). A Human Gate grant binds to it.
"""
import hashlib, json, re
from pathlib import Path

SCHEMA = "nyxa-digitalleria-article-package-v1"
CATEGORIES = {"digitalleria-dialogues", "future-signals", "news", "forschungswelten"}
SLUG = re.compile(r"^[a-z0-9](?:[a-z0-9-]{1,98}[a-z0-9])$")
DATE = re.compile(r"^20\d\d-[01]\d-[0-3]\d [0-2]\d:[0-5]\d$")
CHAT_MARKERS = re.compile(r"(cite|turn\d+(search|view|news)|writing-block|【|】||||<\|)", re.I)
MAX_IMAGE = 3_000_000
LANGS = ("de", "en")

class PackageError(Exception):
    pass

def canonical(v):
    if isinstance(v, list): return "[" + ",".join(canonical(x) for x in v) + "]"
    if isinstance(v, dict): return "{" + ",".join(json.dumps(k, ensure_ascii=False) + ":" + canonical(v[k]) for k in sorted(v)) + "}"
    return json.dumps(v, ensure_ascii=False, separators=(",", ":"), allow_nan=False)

sha = lambda b: hashlib.sha256(b).hexdigest()

def _file(pkg: Path, name: str) -> Path:
    if not isinstance(name, str) or "/" in name or name.startswith(".") or not re.fullmatch(r"[A-Za-z0-9._-]{1,80}", name): raise PackageError("file_name_invalid")
    p = pkg / name
    if p.is_symlink() or not p.is_file(): raise PackageError(f"file_missing:{name}")
    return p

def image_kind(data: bytes):
    if data[:3] == b"\xff\xd8\xff": return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n": return "image/png"
    return None

def load(pkg_dir):
    pkg = Path(pkg_dir)
    m = json.loads(_file(pkg, "manifest.json").read_text(encoding="utf-8"))
    files = {"manifest.json": sha(_file(pkg, "manifest.json").read_bytes())}
    for lang in LANGS: files[m["lang"][lang]["body_file"]] = sha(_file(pkg, m["lang"][lang]["body_file"]).read_bytes())
    files[m["image"]["file"]] = sha(_file(pkg, m["image"]["file"]).read_bytes())
    return m, files

def digest(pkg_dir) -> str:
    m, files = load(pkg_dir)
    return sha(canonical({"manifest": m, "files": files}).encode())

def validate(pkg_dir):
    """Returns (manifest, findings). Any finding blocks publication (fail-closed)."""
    pkg = Path(pkg_dir); f = []
    try: m, files = load(pkg)
    except (PackageError, KeyError, ValueError, TypeError) as e: return None, [f"package_unreadable:{e}"]
    req = {"schema", "slug", "category", "date", "author", "kicker", "image", "sources", "lang"}
    if set(m) - req - {"sources_note"} or req - set(m): f.append("manifest_keys")
    if m.get("schema") != SCHEMA: f.append("schema")
    if not SLUG.fullmatch(str(m.get("slug", ""))): f.append("slug_invalid")
    if m.get("category") not in CATEGORIES: f.append("category_not_allowed")
    if not DATE.fullmatch(str(m.get("date", ""))): f.append("date_invalid")
    srcs = m.get("sources") or []
    if not srcs or any(not re.fullmatch(r"https://[^\s\"'<>]{4,300}", s.get("url", "")) or not s.get("title") for s in srcs): f.append("sources_invalid")
    img = _file(pkg, m["image"]["file"]).read_bytes(); kind = image_kind(img)
    if not kind: f.append("image_type_not_jpeg_or_png")
    if len(img) > MAX_IMAGE or len(img) < 10_000: f.append("image_size")
    if set(m["image"].get("alt", {})) != set(LANGS) or any(not 10 <= len(a) <= 200 for a in m["image"]["alt"].values()): f.append("image_alt")
    titles = set()
    for lang in LANGS:
        L = m["lang"].get(lang) or {}
        for k in ("title", "subtitle", "description"):
            v = L.get(k)
            if not isinstance(v, str) or not v.strip() or len(v) > (200 if k == "title" else 400): f.append(f"{lang}_{k}")
            elif '"' in v and k != "description": f.append(f"{lang}_{k}_quote")
        titles.add(L.get("title"))
        body = _file(pkg, L["body_file"]).read_text(encoding="utf-8")
        if body.startswith("---"): f.append(f"{lang}_body_has_frontmatter")
        if "\n===\n" not in body: f.append(f"{lang}_teaser_separator_missing")
        if CHAT_MARKERS.search(body) or CHAT_MARKERS.search(canonical(L)): f.append(f"{lang}_chat_markers")
        if len(re.sub(r"\s+", " ", body)) < 1500: f.append(f"{lang}_body_too_short")
        if not all(s["url"] in body for s in srcs): f.append(f"{lang}_sources_not_linked_in_body")
        if re.search(r"\]\((?!https://|/)", body): f.append(f"{lang}_relative_link")
    if len(titles) != 2: f.append("de_en_titles_must_differ")
    return m, f

def _q(s): return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'

def render(m, pkg_dir, lang):
    """Frontmatter + body exactly in the shape of the existing, verified Digitalleria articles, plus
    hero_above_title (cover above the heading) and lang_pair (language switch targets the sibling)."""
    L = m["lang"][lang]; body = (Path(pkg_dir) / L["body_file"]).read_text(encoding="utf-8")
    img_url = f"/{m['category']}/{m['slug']}/{m['image']['file']}"
    head = "\n".join([
        "---", f"title: {_q(L['title'])}", f"date: {m['date']}", "template: digitalleria-article",
        "published: true", "visible: true", "routable: true", "approval_status: approved",
        "content_type: editorial", "commercial_status: noncommercial", f"author: {_q(m['author'])}",
        f"kicker: {_q(m['kicker'])}", f"subtitle: {_q(L['subtitle'])}",
        f"hero_image: {_q(img_url)}", f"hero_alt: {_q(m['image']['alt'][lang])}", "hero_above_title: true", "lang_pair: true",
        f"share_image: {_q(img_url)}", "metadata:", f"  description: {_q(L['description'])}", '  robots: "index,follow"',
        f"  \"og:title\": {_q(L.get('og_title') or L['title'] + ' | Digitalleria News')}",
        f"  \"og:description\": {_q(L.get('og_description') or L['description'])}",
        f"  \"twitter:card\": \"summary_large_image\"",
        f"  \"twitter:image\": {_q('https://news.digitalleria.com' + img_url)}",
        "---", "", ""])
    return (head + body).encode("utf-8")

def routes(m):
    base = f"/{m['category']}/{m['slug']}"
    return {"de": base, "en": "/en" + base, "image": base + "/" + m["image"]["file"]}
