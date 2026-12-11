"""nano.07 Routing (deterministische Tabelle, Stdlib). Eindeutiger Treffer genau einer Route -> Route, sonst 'clarify'. Total, deterministisch, kein Modell."""
import re
ROUTES = ["calendar", "alarm", "music", "weather", "email", "lists", "iot", "general"]
TABLE = {"calendar": ["meeting", "termin", "calendar", "kalender", "appointment", "schedule"], "alarm": ["alarm", "wecker", "wake"],
         "music": ["play", "spiel", "song", "musik", "music"], "weather": ["weather", "wetter", "rain", "regen", "forecast"],
         "email": ["email", "e-mail", "mail", "inbox", "posteingang"], "lists": ["list", "liste", "todo", "shopping", "einkaufsliste"],
         "iot": ["lights", "licht", "thermostat", "heizung", "lamp", "lampe"], "general": ["joke", "witz", "fact", "define", "fakt"]}
def route(text, table=TABLE):
    toks = set(re.findall(r"[\w-]+", str(text).lower())); hit = sorted({r for r, ws in table.items() if any(w in toks for w in ws)})
    return hit[0] if len(hit) == 1 else "clarify"
def infer(text, M): return {"label": route(text, M["table"])}
