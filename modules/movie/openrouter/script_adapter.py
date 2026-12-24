#!/usr/bin/env python3
"""OpenRouter-Textadapter fuer die Movie Factory (Entwicklungsstand, kein Produktivbetrieb).

Erzeugt aus einem Briefing NUR Texte (concept, cards, subs je Sprache) und setzt sie in eine
bestehende Basis-Spec (specs/<figur>.json) ein. Quellen, Pfade, Lizenzen, Timeline, Stimme und
Musik bleiben unveraendert aus der Basis-Spec; nichts davon wird vom Modell erfunden.

Grenzen (bewusst):
- Standard ist --dry-run: kein Netzwerk, kein Schluessel, es wird nur die Anfrage samt Worst-Case-Kosten gezeigt.
- Live nur mit --live UND --owner-approved UND --model UND --max-eur UND --price-eur-per-mtok.
  Der Schluessel kommt ausschliesslich aus der Umgebungsvariable OPENROUTER_API_KEY (nie aus Argumenten,
  nie aus Dateien, nie in Ausgaben/Logs). Kein Schluessel -> Abbruch.
- Ergebnis ist immer status=candidate, expected_cost_eur wird auf die Obergrenze gesetzt; Veroeffentlichung
  und bezahlte Videoerzeugung bleiben getrennte Freigaben (siehe video_plan.py).
"""
import argparse, copy, json, os, re, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "social"))
from short_factory import plan  # Laengenberechnung der Factory wiederverwenden

URL = "https://openrouter.ai/api/v1/chat/completions"
CARD_KEYS = ("title", "subtitle", "end", "credit")
MAX_SUB_CHARS = 84


class AdapterError(Exception):
    pass


def total_seconds(spec):
    return plan(spec)[1]


def build_messages(brief, spec, langs):
    total = total_seconds(spec)
    system = ("You write on-screen texts for a short vertical video. Answer with ONE JSON object only: "
              '{"concept": str, "cards": {<lang>: {"title","subtitle","end","credit"}}, '
              '"subs": {<lang>: [[start_s, end_s, text], ...]}}. '
              f"Languages: {', '.join(langs)}. Video length {total} s. Subtitles must be sorted, non-overlapping, "
              f"inside 0..{total} s, each text at most {MAX_SUB_CHARS} characters. State no facts you were not given.")
    return [{"role": "system", "content": system},
            {"role": "user", "content": json.dumps({"character": spec.get("character"), "brief": brief}, ensure_ascii=False)}]


def worst_case_eur(messages, max_tokens, price_eur_per_mtok):
    prompt_tokens = sum(len(m["content"]) for m in messages) // 3 + 50  # grobe, eher hohe Schaetzung
    return round((prompt_tokens + max_tokens) * price_eur_per_mtok / 1_000_000, 6)


def validate_texts(texts, spec, langs):
    total = total_seconds(spec)
    if not isinstance(texts, dict) or not isinstance(texts.get("concept"), str) or not texts["concept"].strip():
        raise AdapterError("concept fehlt")
    for lang in langs:
        card = texts.get("cards", {}).get(lang)
        if not isinstance(card, dict) or any(not isinstance(card.get(k), str) or not card[k].strip() for k in CARD_KEYS):
            raise AdapterError(f"cards.{lang} unvollstaendig")
        subs = texts.get("subs", {}).get(lang)
        if not isinstance(subs, list) or not subs:
            raise AdapterError(f"subs.{lang} fehlt")
        prev_end = 0.0
        for e in subs:
            if not (isinstance(e, list) and len(e) == 3 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in e[:2])
                    and isinstance(e[2], str) and e[2].strip()):
                raise AdapterError(f"subs.{lang}: ungueltiger Eintrag")
            a, b, tx = e
            if not (0 <= a < b <= total) or a < prev_end - 1e-9:
                raise AdapterError(f"subs.{lang}: Zeit ausserhalb/ueberlappend ({a}-{b}, Laenge {total})")
            if len(tx) > MAX_SUB_CHARS:
                raise AdapterError(f"subs.{lang}: Text laenger als {MAX_SUB_CHARS}")
            prev_end = b
    return True


def merge(spec, texts, langs, run_id, max_eur):
    out = copy.deepcopy(spec)
    out["id"] = f"{spec['id']}-{run_id}"
    out["concept"] = texts["concept"].strip()
    out["cards"] = {l: {k: texts["cards"][l][k].strip() for k in CARD_KEYS} for l in langs}
    out["subs"] = {l: [[float(a), float(b), t.strip()] for a, b, t in texts["subs"][l]] for l in langs}
    out["subs_timing_note"] = "texts from OpenRouter adapter; timing NOT verified against speech (UNVERIFIED)"
    out["status"] = "candidate"
    out["expected_cost_eur"] = max_eur
    out["adapter"] = {"name": "openrouter-script-adapter", "version": 1, "texts_only": True}
    return out


def call_openrouter(messages, model, max_tokens, key, transport=None):
    body = json.dumps({"model": model, "messages": messages, "max_tokens": max_tokens,
                       "response_format": {"type": "json_object"}}).encode()
    send = transport or _http
    raw = send(URL, body, {"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        content = json.loads(raw)["choices"][0]["message"]["content"]
        return json.loads(content)
    except (KeyError, IndexError, ValueError, TypeError):
        raise AdapterError("Antwort nicht als JSON auswertbar")


def _http(url, body, headers):
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:  # noqa: S310 (feste https-URL)
        return r.read()


def run(args, env=None, transport=None):
    env = os.environ if env is None else env
    with open(args.base_spec, encoding="utf-8") as fh:
        spec = json.load(fh)
    langs = args.langs.split(",")
    messages = build_messages(args.brief, spec, langs)
    worst = worst_case_eur(messages, args.max_tokens, args.price_eur_per_mtok or 0.0)
    if not args.live:
        return {"mode": "dry-run", "network": False, "worst_case_eur": worst, "messages": messages}
    missing = [n for n, v in (("--owner-approved", args.owner_approved), ("--model", args.model),
                              ("--max-eur", args.max_eur), ("--price-eur-per-mtok", args.price_eur_per_mtok)) if not v]
    if missing:
        raise AdapterError("live verweigert, es fehlt: " + ", ".join(missing))
    if worst > args.max_eur:
        raise AdapterError(f"Worst-Case {worst} EUR ueber Obergrenze {args.max_eur} EUR")
    key = env.get("OPENROUTER_API_KEY", "")
    if not key:
        raise AdapterError("OPENROUTER_API_KEY nicht in der Umgebung")
    texts = call_openrouter(messages, args.model, args.max_tokens, key, transport)
    validate_texts(texts, spec, langs)
    run_id = re.sub(r"[^a-z0-9]+", "", args.run_id.lower())[:16] or "run"
    return {"mode": "live", "network": True, "worst_case_eur": worst, "spec": merge(spec, texts, langs, run_id, args.max_eur)}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("base_spec"); p.add_argument("brief")
    p.add_argument("--langs", default="en,de"); p.add_argument("--out")
    p.add_argument("--live", action="store_true"); p.add_argument("--owner-approved", action="store_true")
    p.add_argument("--model"); p.add_argument("--max-tokens", type=int, default=1500)
    p.add_argument("--max-eur", type=float); p.add_argument("--price-eur-per-mtok", type=float)
    p.add_argument("--run-id", default="run")
    a = p.parse_args(argv)
    try:
        res = run(a)
    except AdapterError as e:
        print(f"ABGEBROCHEN: {e}", file=sys.stderr); return 2
    if a.out and "spec" in res:
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(res["spec"], fh, ensure_ascii=False, indent=2)
        res = {k: v for k, v in res.items() if k != "spec"} | {"written": a.out}
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
