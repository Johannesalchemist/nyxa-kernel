"""SIL-01 text-level transformations (deterministic given rng). Variants: original, paraphrase, distractor, counterexample.
LIMITS (stated, not hidden): paraphrase here = sentence-order permutation + neutral discourse openers (+ re-rendering in another wording family for synthetic docs); no lexical/synonym paraphrase is available offline.
Counterexample = marker-based negation / connective reversal inserted by this module; any detector that keys on the same markers is contaminated by construction."""
import re, random
SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")
OPEN = {"en": ["In addition,", "Also,", "Notably,"], "de": ["Außerdem", "Zudem", "Bemerkenswert:"]}
NEGS = {"en": [(" is ", " is not "), (" are ", " are not "), (" was ", " was not "), (" because ", " although ")], "de": [(" ist ", " ist nicht "), (" sind ", " sind nicht "), (" war ", " war nicht "), (" weil ", " obwohl ")]}
def sents(t): return [s.strip() for s in SPLIT.split(t) if s.strip()]
def paraphrase(text, lang, rng):
    S = sents(text); head, rest = S[:1], S[1:]; rng.shuffle(rest); out = head + rest
    for i in range(1, len(out)):
        if rng.random() < .25: out[i] = rng.choice(OPEN[lang]) + " " + (out[i][0].lower() + out[i][1:] if lang == "en" else out[i])
    return " ".join(out)
def distractor(text, lang, rng, pool):
    S = sents(text); n = max(3, len(S) * 2 // 5); extra = rng.sample(pool, min(n, len(pool))); rep = [x for x in extra[:2] for _ in range(3)]; out = S[:]
    for x in extra + rep: out.insert(rng.randrange(len(out) + 1), x)
    return " ".join(out)
def counterexample(text, lang, rng, p=.4):
    S = sents(text); out = []; changed = 0
    for s in S:
        t = s
        if rng.random() < p:
            for a, b in NEGS[lang]:
                if a in " " + s + " " and " not " not in s and " nicht " not in s: t = (" " + s + " ").replace(a, b, 1).strip(); changed += 1; break
        out.append(t)
    if not changed:
        for i, s in enumerate(out):
            for a, b in NEGS[lang]:
                if a in " " + s + " ": out[i] = (" " + s + " ").replace(a, b, 1).strip(); changed = 1; break
            if changed: break
    return " ".join(out), bool(changed)
