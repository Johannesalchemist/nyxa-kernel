"""nano.07 v2 Routing: Tabelle + deterministische Pruefregeln (Negation, Erwaehnungskontext, Mehrfachtreffer -> clarify). Stdlib, total, deterministisch."""
import re
NEG = {"not", "no", "never", "kein", "keine", "keinen", "nicht", "nie", "dont", "don't"}; MENT = {"about", "mentions", "called", "titled", "ueber", "über", "namens"}
TABLE = {"calendar": ["meeting", "termin", "calendar", "kalender", "appointment", "schedule"], "alarm": ["alarm", "wecker", "wake"], "music": ["play", "spiel", "song", "musik", "music"],
         "weather": ["weather", "wetter", "rain", "regen", "forecast"], "email": ["email", "e-mail", "mail", "inbox", "posteingang"], "lists": ["list", "liste", "todo", "shopping", "einkaufsliste"],
         "iot": ["lights", "licht", "thermostat", "heizung", "lamp", "lampe"], "general": ["joke", "witz", "fact", "define", "fakt"]}
def route(text, table=TABLE):
    toks = re.findall(r"[\w'-]+", str(text).lower()); hits = {}
    for i, t in enumerate(toks):
        for r, ws in table.items():
            if t in ws: hits.setdefault(r, []).append(i)
    if len(hits) != 1: return "clarify"
    (r, idx), = hits.items()
    for i in idx:
        if any(t in NEG for t in toks[max(0, i - 2):i]) or any(t in MENT for t in toks[max(0, i - 3):i]): return "clarify"
    return r
def infer(text, M): return {"label": route(text, M["table"])}
