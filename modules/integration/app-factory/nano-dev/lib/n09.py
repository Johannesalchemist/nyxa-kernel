"""nano.09 Relationsklassifikation ueber gegebene Entitaetspaare (averaged perceptron, Stdlib).
Eingabe: Satz mit Markern [E1:TYP text] und [E2:TYP text] (E1 steht im Text vor E2). Ausgabe: Label (works_for|located_in|acquired, optional _rev, oder none)."""
import re
MK = re.compile(r"\[E([12]):(\w+) ([^\]]+)\]")
def parse(text):
    m = {k: (t, s) for k, t, s in MK.findall(text)}; plain = MK.sub(lambda x: " E" + x.group(1) + " ", text); toks = plain.split()
    i1, i2 = toks.index("E1"), toks.index("E2"); return m["1"][0], m["2"][0], toks, i1, i2
def feats(text):
    t1, t2, toks, i1, i2 = parse(text); b = [x.lower() for x in toks[i1 + 1:i2]]
    f = ["b", f"ty={t1}_{t2}", f"nb={min(len(b), 6)}", "l=" + (toks[i1 - 1].lower() if i1 else "<s>"), "r=" + (toks[i2 + 1].lower() if i2 + 1 < len(toks) else "<e>")]
    f += ["w=" + x for x in b] + ["bg=" + a + "_" + c for a, c in zip(b, b[1:])] + [f"ty+w={t1}_{t2}_{x}" for x in b]; return f
def infer(text, M):
    f = feats(text); return {"label": max(M["labels"], key=lambda l: (sum(M["w"][l].get(x, 0.0) for x in f), l))}
