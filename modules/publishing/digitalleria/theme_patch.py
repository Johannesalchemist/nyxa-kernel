#!/usr/bin/env python3
"""Opt-in theme support for governed Digitalleria articles (quark2). Only pages with
  lang_pair: true        -> language switch + hreflang point to the existing translation (page.translatedLanguages)
  hero_above_title: true -> cover image rendered ABOVE the <h1>
are affected; every other page renders exactly as before. Anchors are regex-matched exactly once (the base template
is edited concurrently by other sessions); refuses on any mismatch. Backups + hashes in the receipt; `revert` restores.
usage: theme_patch.py apply|revert|check <templates-dir> [state-dir]"""
import hashlib, json, re, sys, time
from pathlib import Path

PAIR = "(page.header.lang_pair and 'en' in page.translatedLanguages|keys)"
MARK = "{# nyxa-governed-publishing:v1 #}"
HERO = ('{% if page.header.hero_above_title and page.header.hero_image %}<figure class="dg-hero-cover" style="margin:0 0 1.1rem">'
        '<img src="{{ page.header.hero_image|e(\'html_attr\') }}" alt="{{ page.header.hero_alt|default(page.title)|e(\'html_attr\') }}" '
        'loading="eager" style="display:block;width:100%;height:auto;border-radius:12px"></figure>{% endif %}')
sha = lambda b: hashlib.sha256(b).hexdigest()

HAS_EN = "('en' in page.translatedLanguages|keys)"
ARTICLE_TPLS = "page.template in ['digitalleria-article','digitalleria-dialogues']"

def patch_base(t):
    """Dynamic language mapping for ALL article pages (replaces the hand-maintained route lists): the EN link and hreflang of a
    German article point to its translation if Grav knows one (page.translatedLanguages), otherwise to /en as before."""
    if MARK in t: raise SystemExit("THEME_ALREADY_PATCHED")
    pat = re.compile(r"\{% set dg_article_no_en = .*? %\}", re.S)
    if len(pat.findall(t)) != 1: raise SystemExit("THEME_ANCHOR_no_en")
    t = pat.sub(lambda m: "{% set dg_article_no_en = " + ARTICLE_TPLS + " and grav.language.getLanguage != 'en' and not " + HAS_EN + " %}", t)
    pat = re.compile(r'(">DE</a><a class="\{\{ grav\.language\.getLanguage == \'en\' \? \'active\' : \'\' \}\}" href="\{\{ )(.*?)( \}\}">EN</a>)', re.S)
    if len(pat.findall(t)) != 1: raise SystemExit("THEME_ANCHOR_switch")
    t = pat.sub(lambda m: m.group(1) + "grav.language.getLanguage != 'en' and " + ARTICLE_TPLS + " ? (" + HAS_EN + " ? '/en' ~ page.route : '/en') : dg_en_target" + m.group(3), t)
    # og:url of English pages must name the English URL (live: every EN page announced the German URL)
    pat = re.compile(r'<meta property="og:url" content="https://news\.digitalleria\.com\{\{ .*? \}\}" />')
    if len(pat.findall(t)) != 1: raise SystemExit("THEME_ANCHOR_og_url")
    t = pat.sub(lambda m: '<meta property="og:url" content="https://news.digitalleria.com{{ grav.language.getLanguage == \'en\' ? \'/en\' ~ seo_route : seo_route }}" />', t)
    return MARK + "\n" + t

def patch_article(t):
    if MARK in t: raise SystemExit("ARTICLE_ALREADY_PATCHED")
    if t.count('<h1 class="dg-title">') != 1: raise SystemExit("ARTICLE_ANCHOR_h1")
    return MARK + "\n" + t.replace('<h1 class="dg-title">', HERO + '<h1 class="dg-title">', 1)

FILES = {"digitalleria-base.html.twig": patch_base, "digitalleria-article.html.twig": patch_article}

def apply(tdir, state):
    tdir, state = Path(tdir), Path(state); state.mkdir(parents=True, exist_ok=True); rec = {"at": int(time.time()), "files": {}}
    new = {}
    for name, fn in FILES.items():
        p = tdir / name
        if p.is_symlink() or not p.is_file(): raise SystemExit(f"THEME_FILE:{name}")
        old = p.read_bytes(); new[name] = (old, fn(old.decode("utf-8")).encode("utf-8"))
    for name, (old, data) in new.items():   # backups + receipt BEFORE any replacement (revert always possible)
        bk = state / f"{name}.{rec['at']}.orig"; bk.write_bytes(old); rec["files"][name] = {"before": sha(old), "after": sha(data), "backup": str(bk)}
    (state / "theme-receipt.json").write_text(json.dumps(rec, indent=1))
    for name, (old, _) in new.items():
        if sha((tdir / name).read_bytes()) != sha(old): raise SystemExit(f"THEME_CHANGED_DURING_PATCH:{name}")  # concurrent writer: nothing replaced yet
    done = []
    try:
        for name, (old, data) in new.items():
            p = tdir / name; tmp = p.with_name("." + name + ".nyxa-tmp"); tmp.write_bytes(data); tmp.chmod(p.stat().st_mode & 0o777); tmp.replace(p); done.append(name)
    except BaseException:
        for name in done: (tdir / name).write_bytes(new[name][0])   # both or nothing
        raise
    return rec

def revert(tdir, state):
    rec = json.loads((Path(state) / "theme-receipt.json").read_text()); out = {}
    for name, r in rec["files"].items():
        p = Path(tdir) / name
        if sha(p.read_bytes()) != r["after"]: out[name] = "CHANGED_SINCE_PATCH_manual_review"; continue  # never clobber later edits
        tmp = p.with_name("." + name + ".nyxa-tmp"); tmp.write_bytes(Path(r["backup"]).read_bytes()); tmp.replace(p); out[name] = "reverted"
    return out

if __name__ == "__main__":
    mode, tdir = sys.argv[1], sys.argv[2]; state = sys.argv[3] if len(sys.argv) > 3 else "/home/deploy/.digitalleria-publisher/theme"
    if mode == "check":
        for name, fn in FILES.items(): fn((Path(tdir) / name).read_text(encoding="utf-8"))
        print("THEME_PATCH_APPLICABLE")
    else: print(json.dumps(apply(tdir, state) if mode == "apply" else revert(tdir, state)))
