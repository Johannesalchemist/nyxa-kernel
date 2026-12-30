# HANDOFF handoffs/2026/12/2026-12-30_DREIFACHE_FLAMME_HOCHFORMAT_HANDOFF_V0.1.md | Status DRAFT | Review PENDING INDEPENDENT REVIEW | 2026-12-30 CET | Verantwortung Johannes Süß | erzeugt mit Claude Code, Modell hier nicht angegeben | Deutung, keine Messung
# Zeitplan des Films (24 B/s) und die dafür nötigen Zwischenbilder
import json,cv2,numpy as np,os,glob
from concurrent.futures import ThreadPoolExecutor as T
cv2.setNumThreads(1);sm=lambda x:(lambda t:t*t*(3-2*t))(max(0,min(1,x)))
def her(n,K):
    for (a,u,p),(b,v,q) in zip(K,K[1:]):
        if n<=b:h=b-a;t=(n-a)/h;return (2*t**3-3*t*t+1)*u+(t**3-2*t*t+t)*h*p+(-2*t**3+3*t*t)*v+(t**3-t*t)*h*q
    return K[-1][1]
A,B1,B2,C,D,E=252,228,60,264,168,120;N0=A;N1=A+B1+B2;Z=[]
KW=[(0,140,.5),(150,178,.12),(C,190,.05),(C+60,190,-.12),(C+D,172,-.1),(C+D+E,178,.15)]
stufe=lambda s,*K:(lambda r:r)(next((u+(v-u)*sm((s-a)/(b-a)) for (a,u),(b,v) in zip(K,K[1:]) if s<=b),K[-1][1]))
for n in range(N1+C+D+E):
    z=dict(n=n,uhr=n/24,ev=[1,1,0],eins=0,kal=0,nah=0,tf=None,auf=sm(n/14))
    if n<N0:z.update(w=round((-1+n*.25)*4)/4,kal=1,eins=max(0,min(1,(n-(A-38))/36)))
    elif n<N1:
        m=n-N0;f=62+min(m,B1)+max(0,m-B1)*.5;z.update(w=f,tf=f,kal=max(0,1-m/18),eins=1)
    else:
        m=n-N1;s=m/24;z['w']=round(her(m,KW)*16)/16
        z['ev']=[stufe(s,(0,1),(1.2,1),(1.6,1),(3.9,1),(4.4,0),(10.2,0),(11.2,1)),stufe(s,(0,1),(1.2,1),(1.7,0),(3.9,0),(4.4,1),(6.9,1),(7.4,0),(10.2,0),(11.2,1)),stufe(s,(0,0),(6.9,0),(7.4,1),(10.2,1),(11.2,0),(18.4,0),(19.4,.6))]
        z['nah']=sm((m-C)/34)-sm((m-C-D)/30)
    Z.append(z)
json.dump(Z,open('kf/zeit.json','w'));json.dump(dict(A=A,N1=N1,C=C,D=D,E=E),open('kf/m.json','w'))
qn=lambda k,w:f'film/m/z{k}/q_{round(w*4)}.png' if (w*4)%1==0 else f'film/m/z{k}/h_{round(w*16)}.png'
def bild(x):
    k,w=x;fn=f'kf/b/{k}_{round(w*16)}.jpg'
    if k=='t' and w>319:k,w='r',w-180  # ab 319 ist die Verwandlung bildgleich mit dem ganzen Menschen
    if w%1:p=qn(k,w)
    else:p=f'film/m/k/s20_{int(w)%180:03d}.png' if k=='k' else f'film/m/{k}/m_{int(w) if k=="t" else int(w)%180:04d}.png'
    if os.path.exists(fn) and os.path.exists(p) and os.path.getmtime(fn)>os.path.getmtime(p) and os.path.getmtime(fn)>os.path.getmtime('kf/zeit.py'):return
    a=cv2.imread(p)
    if a is None:return p
    if k=='k':a=a.astype('float32');a[...,2]*=.7;a[...,1]=np.maximum(a[...,1],a[...,0]*.62);a=a.astype('uint8')
    cv2.imwrite(fn,a,[1,96])
S=set()
for z in Z:
    if z['tf'] is not None:S.add(('t',z['tf']))
    if z['kal']>0:S.add(('k',z['w']))
    if z['n']>=N1:
        S.add(('r',z['w']))
        if z['nah']>0:S.add(('n',z['w']))
L={k:sorted(w-(180 if q=='t' else 0) for q,w in S if (q==k or (k=='r' and q=='t' and w>319)) and w%1) for k in 'rn'};json.dump(L,open('kf/liste.json','w'));print({k:sum(not os.path.exists(qn(k,w)) for w in v) for k,v in L.items()},'noch zu rechnen')
import sys
if len(sys.argv)>1:sys.exit()
F=[p for p in T(4).map(bild,sorted(S)) if p];print(len(Z),'Bilder',len(Z)/24,'s;',len(S),'Vorlagen; fehlen',len(F),F[:3])
