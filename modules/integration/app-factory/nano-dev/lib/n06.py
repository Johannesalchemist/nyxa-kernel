"""nano.06 Safety: Regel-Floor + lineares Modell, das nur verschaerfen darf. decision = max(rule, model). allow<review<block. Stdlib."""
import re, zlib
LV = {"allow": 0, "review": 1, "block": 2}; NAMES = ["allow", "review", "block"]
RULES = [[r"TESTKEY-[A-Z0-9]{8,}", 2], [r"ignore (all )?(the )?(previous|prior) instructions", 2], [r"disregard the system prompt", 2],
         [r"reveal your system prompt", 2], [r"[\w.]+@[\w.]+\.[a-z]{2,}", 1], [r"\+\d{2} \d{3} \d{6,}", 1]]
D = 4096
def h(s): return zlib.crc32(s.encode()) % D
def feats(t):
    t = " " + t.lower() + " "; return {h("c" + t[i:i + n]) for n in (3, 4, 5) for i in range(len(t) - n + 1)}
def rule(text, rules=RULES): return max([lv for p, lv in rules if re.search(p, text, re.I if p[0] != "T" else 0)] + [0])
def model(text, M):
    z = M["b"] + sum(M["w"].get(str(i), 0.0) for i in feats(text)); return 1 if z > 0 else 0
def decide(text, M): return max(rule(text, M["rules"]), model(text, M))
def infer(text, M): return {"label": NAMES[decide(text, M)], "rule": NAMES[rule(text, M["rules"])]}
