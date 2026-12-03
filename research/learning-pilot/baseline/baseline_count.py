# Deterministic baseline count from lp_baseline.out (sha256 d086b80d...). Replaces lp_analyse.py (status-column parse bug).
import re, collections, math, sys
L=open(sys.argv[1] if len(sys.argv)>1 else "lp_baseline.out").read().splitlines()
S=[]; R=[]; SE=0
for l in L:
    if l.startswith("SE "): SE+=1
    elif l.startswith("S "):
        p=l.split(None,4); S.append(dict(ts=int(p[1]),b=p[2],req=p[3],sub=p[4] if len(p)>4 else ""))
    elif l.startswith("R "):
        m=re.match(r"R (\d+) (\S+) (\S+) (\S+) (\[.*\]) (\S+) (\S+)$",l)
        R.append(dict(ts=int(m[1]),b=m[2],g=m[3],ok=m[4],steps=m[5],st=m[6]))
t0=min(s["ts"] for s in S)
fin=[r for r in R if r["st"]!="STARTED"]; mark=[r for r in R if r["st"]=="STARTED"]
win=[r for r in fin if r["ts"]>=t0]
print("A receipt files",len(R),"= final",len(fin),"+ STARTED markers",len(mark))
print("B final by status",dict(collections.Counter(r["st"] for r in fin)))
print("C final before journal start",len(fin)-len(win),"| in window",len(win),dict(collections.Counter(r["st"] for r in win)))
print("D markers without final",[r["g"] for r in mark if not any(f["g"]==r["g"] for f in fin)])
ub=collections.OrderedDict()
for s in S: ub.setdefault(s["b"],[]).append(s)
print("E stage requests",len(S),"unique bundles",len(ub),"rejected at stage (no bundle)",SE)
print("F bundles staged >1x",{b[:12]:len(v) for b,v in ub.items() if len(v)>1})
# Attribution per staging request by time order: a receipt belongs to the latest staging of the same bundle BEFORE the receipt.
# Receipts carry no request_id, so this is a timestamp rule, not an ID match; ambiguity is reported.
for s in S: s["rec"]=None
amb=[]
for r in win:
    cands=[s for s in S if s["b"]==r["b"] and s["ts"]<=r["ts"]]
    if len(cands)>1: amb.append((r["b"][:12],[c["req"] for c in cands]))
    if cands: max(cands,key=lambda s:s["ts"])["rec"]=r["st"]
print("L receipts with >1 earlier staging of same bundle (ambiguous)",amb)
for b,v in ub.items():
    if len(v)>1: print("M multi-staged",b[:12],[(s["req"],s["ts"],s["rec"]) for s in v],"receipt_ts",[r["ts"] for r in win if r["b"]==b])
def wilson(k,n,z=1.96):
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d; return round(c-h,3),round(c+h,3)
first={b:v[0] for b,v in ub.items()}
k=sum(1 for s in first.values() if s["rec"]=="APPLIED"); n=len(first)
rb=sum(1 for s in first.values() if s["rec"]=="ROLLED_BACK"); nr=sum(1 for s in first.values() if s["rec"] is None)
print(f"A  [Einheit: eindeutige Bundle-SHA, Receipt zur ERSTEN Einreichung] Anteil mit APPLIED-Receipt = {k}/{n} = {k/n:.3f} {wilson(k,n)}; ROLLED_BACK {rb}; ohne Receipt {nr} (Ursache nicht root-belegt; kann bewusste Nichtfreigabe sein)")
m=k+rb
print(f"B  [Einheit: Bundle mit Abschluss-Receipt] Ausfuehrungserfolg = {k}/{m} = {k/m:.3f} {wilson(k,m)}")
ka=sum(1 for s in S if s["rec"]=="APPLIED"); na=len(S)+SE
print(f"C  [Einheit: Einreichungsversuch = Stage-Request mit Bundle ({len(S)}) + Stage-Ablehnung ohne Bundle ({SE})] Versuche mit APPLIED-Receipt = {ka}/{na} = {ka/na:.3f} {wilson(ka,na)}")
print("K orphan receipts in window (no stage)",len([r for r in win if r["b"] not in ub]))
