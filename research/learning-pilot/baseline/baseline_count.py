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
res={}
for b,v in ub.items():
    f=[r for r in win if r["b"]==b]
    res[b]= "NO_RECEIPT" if not f else f[0]["st"]
c=collections.Counter(res.values()); print("G per unique bundle (first staging)",dict(c))
k=c.get("APPLIED",0); n=len(ub)
def wilson(k,n,z=1.96):
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d; return round(c-h,3),round(c+h,3)
print("H R_A (all unique bundles, NO_RECEIPT=failure)",f"{k}/{n}={k/n:.3f}",wilson(k,n))
m=n-c.get("NO_RECEIPT",0); print("I R_B (only bundles with receipt)",f"{k}/{m}={k/m:.3f}",wilson(k,m))
print("J R_C (stage rejections counted as attempts)",f"{k}/{n+SE}={k/(n+SE):.3f}",wilson(k,n+SE))
print("K orphan receipts in window (no stage)",len([r for r in win if r["b"] not in ub]))
