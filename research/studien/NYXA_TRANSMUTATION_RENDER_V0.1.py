# NYXA: Transmutation der dreifachen Flamme V0.1 (DRAFT). Verantwortung: Johannes Süß. Erzeugt mit Claude Code, 2026-12-29 CET. Übergabe: handoffs/2026/12/2026-12-29_TRANSMUTATION_AUFTRAG_ARI_HANDOFF_V0.1.md
# Braucht bpy 5.3.1 (Blender als Python-Modul), numpy und im Arbeitsordner base.obj (MakeHuman-Grundmodell, CC0), ev.json mit [] und den Zielordner.
# Aufruf der ganzen Folge: python NYXA_TRANSMUTATION_RENDER_V0.1.py 0 0 320 1 720 1280 12 2 t   (Bild von, bis, Schritt, Breite, Höhe, Strahlen, Kerne, Zielordner). Vorhandene Bilder werden übersprungen.
# Der Mensch mit der dreifachen Flamme. Aufruf: 0 bild0 bild1 schritt breite hoehe spp threads ziel [nah]
import os,sys
# Wasser des Lebens, vier Stufen: gerechneter Film. Aufruf: szene bild0 bild1 schritt breite hoehe spp threads ziel
import bpy,math,random,sys,json
import numpy as np
from mathutils import Vector as Ve,Matrix,Quaternion
SZ,F0,F1,ST,W,H,SPP,TH=[int(a) for a in sys.argv[1:9]];OUT=sys.argv[9];FPS=24;TAU=math.tau
bpy.ops.wm.read_factory_settings(use_empty=True);S=bpy.context.scene;random.seed(7);rng=np.random.default_rng(7)
ease=lambda x:(lambda t:t*t*(3-2*t))(max(0,min(1,x)));mix=lambda a,b,t:a+(b-a)*t
def mat(n):
    m=bpy.data.materials.new(n);m.use_nodes=True;return m,m.node_tree,m.node_tree.nodes['Principled BSDF']
def nd(t,k,**p):
    n=t.nodes.new('ShaderNode'+k)
    for a,v in p.items():
        if a in n.inputs:n.inputs[a].default_value=v
        else:setattr(n,a,v)
    return n
def pr(n,**k):
    m,t,b=mat(n)
    for a,v in k.items():b.inputs[a.replace('_',' ')].default_value=v
    return m
def mesh(n,v,f,m,uv=None):
    me=bpy.data.meshes.new(n);me.from_pydata([tuple(x) for x in v],[],f)
    if uv is not None:
        a=me.attributes.new('u','FLOAT','POINT');a.data.foreach_set('value',np.asarray(uv,dtype=np.float32))
    for p in me.polygons:p.use_smooth=True
    o=bpy.data.objects.new(n,me);S.collection.objects.link(o)
    if m:me.materials.append(m)
    return o
def rohr(P,R,m,n='r',k=6,U=None):
    P=[Ve(p) for p in P];N=len(P);v=[];f=[];u=[];ref=Ve((0,0,1))
    for i,p in enumerate(P):
        t=(P[min(N-1,i+1)]-P[max(0,i-1)]).normalized();a=t.cross(ref if abs(t.z)<.95 else Ve((1,0,0))).normalized();b=t.cross(a);r=R(i/(N-1)) if callable(R) else R
        for j in range(k):w=j/k*TAU;v.append(p+a*math.cos(w)*r+b*math.sin(w)*r);u.append(i/(N-1) if U is None else U[i])
    for i in range(N-1):
        for j in range(k):f.append((i*k+j,i*k+(j+1)%k,(i+1)*k+(j+1)%k,(i+1)*k+j))
    return mesh(n,v,f,m,u)
def buendel(P,R,m,n=6,tw=5,rad=.006,tropf=0):
    P=[Ve(p) for p in P];N=len(P);o=bpy.data.objects.new('b',None);S.collection.objects.link(o)
    for j in range(n):
        Q=[]
        for i,p in enumerate(P):
            t=(P[min(N-1,i+1)]-P[max(0,i-1)]).normalized();a=t.cross(Ve((0,0,1)) if abs(t.z)<.95 else Ve((1,0,0))).normalized();b=t.cross(a);u=i/(N-1);w=j/n*TAU+u*TAU*tw*(1+.13*j);q=(R(u) if callable(R) else R)*(.55+.45*math.sin(j*2.1+u*19));Q.append(p+(a*math.cos(w)+b*math.sin(w))*q)
        x=rohr(Q,rad*(1+.8*((j*.618)%1)),m,k=5);x.parent=o
    v=[];f=[];U=[]
    for k in range(tropf):
        u=random.random()**1.2;p=P[int(u*(N-1))];s=random.uniform(.004,.013);g=(R(u) if callable(R) else R)*2.2;c=p+Ve((random.gauss(0,g),random.gauss(0,g),abs(random.gauss(0,g))));q=len(v);v+=[c+Ve(d)*s for d in((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1))];U+=[u]*6;f+=[(q+x,q+y,q+z) for x in(0,1) for y in(2,3) for z in(4,5)]
    if tropf:x=mesh('tr',v,f,m,U);x.parent=o
    return o
def strom(n,c,st=6,wh=3,sp=1.):
    """leuchtender Strom: Pulse laufen entlang u, sichtbar bis 'g'"""
    m,t,b=mat(n);L=t.links;at=nd(t,'Attribute',attribute_name='u');vt=nd(t,'Value');vt.label='t';vg=nd(t,'Value');vg.label='g'
    a=nd(t,'Math',operation='MULTIPLY_ADD');a.inputs[1].default_value=wh;L.new(at.outputs['Fac'],a.inputs[0]);L.new(vt.outputs[0],a.inputs[2]);a2=nd(t,'Math',operation='MULTIPLY');a2.inputs[1].default_value=TAU;L.new(a.outputs[0],a2.inputs[0]);si=nd(t,'Math',operation='SINE');L.new(a2.outputs[0],si.inputs[0]);fr=nd(t,'Math',operation='MULTIPLY_ADD');fr.inputs[1].default_value=.5;fr.inputs[2].default_value=.5;L.new(si.outputs[0],fr.inputs[0]);po=nd(t,'Math',operation='POWER');po.inputs[1].default_value=5;L.new(fr.outputs[0],po.inputs[0]);ad=nd(t,'Math',operation='MULTIPLY_ADD');ad.inputs[1].default_value=st*1.5;ad.inputs[2].default_value=st*.4;L.new(po.outputs[0],ad.inputs[0])
    e=nd(t,'Emission');e.inputs[0].default_value=(*c,1);L.new(ad.outputs[0],e.inputs[1]);lt=nd(t,'Math',operation='LESS_THAN');L.new(at.outputs['Fac'],lt.inputs[0]);L.new(vg.outputs[0],lt.inputs[1]);tr=nd(t,'BsdfTransparent');ms=nd(t,'MixShader');L.new(lt.outputs[0],ms.inputs[0]);L.new(tr.outputs[0],ms.inputs[1]);L.new(e.outputs[0],ms.inputs[2]);L.new(ms.outputs[0],t.nodes['Material Output'].inputs['Surface']);vg.outputs[0].default_value=2
    return m,vt.outputs[0],vg.outputs[0]
def licht(k,loc,e,c,s=.2):
    l=bpy.data.lights.new('l',k);l.energy=e;l.color=c
    if k=='POINT':l.shadow_soft_size=s
    if k=='AREA':l.size=s
    o=bpy.data.objects.new('l',l);S.collection.objects.link(o);o.location=loc;o.visible_glossy=False;o.visible_transmission=False;return o
ROT,BLAU,GOLD=(1,.13,.05),(.08,.5,1),(1,.56,.1)
# Wasser
wm=pr('wasser',Base_Color=(.0015,.006,.011,1),Roughness=.045,IOR=1.33);t=wm.node_tree;b=t.nodes['Principled BSDF'];tc=nd(t,'TexCoord');h=[]
for sc,wt in((1.1,.6),(5.5,.25)):
    no=nd(t,'TexNoise',noise_dimensions='4D',Scale=sc,Detail=4);t.links.new(tc.outputs['Object'],no.inputs['Vector']);h.append((no,wt))
ma=nd(t,'Math',operation='MULTIPLY_ADD');ma.inputs[1].default_value=.18;t.links.new(h[1][0].outputs[0],ma.inputs[0]);t.links.new(h[0][0].outputs[0],ma.inputs[2])
wv=nd(t,'TexWave',wave_type='RINGS',rings_direction='SPHERICAL',Scale=1.3,Distortion=.4);t.links.new(tc.outputs['Object'],wv.inputs['Vector']);mb=nd(t,'Math',operation='MULTIPLY_ADD');mb.inputs[1].default_value=.09;t.links.new(wv.outputs[0],mb.inputs[0]);t.links.new(ma.outputs[0],mb.inputs[2])
bu=nd(t,'Bump',Strength=.22,Distance=.1);t.links.new(mb.outputs[0],bu.inputs['Height']);t.links.new(bu.outputs[0],b.inputs['Normal'])
mesh('wasser',[(-60,-60,0),(60,-60,0),(60,60,0),(-60,60,0)],[(0,1,2,3)],wm)
# Himmel mit Nebel und Sternen
wd=bpy.data.worlds.new('w');S.world=wd;wd.use_nodes=True;t=wd.node_tree;bg=t.nodes['Background'];tc=nd(t,'TexCoord');no=nd(t,'TexNoise',Scale=2.1,Detail=8,Roughness=.6,Distortion=.8);t.links.new(tc.outputs['Generated'],no.inputs['Vector']);cr=nd(t,'ValToRGB');t.links.new(no.outputs[0],cr.inputs[0]);E=cr.color_ramp.elements;E[0].position=.36;E[0].color=(.0012,.0035,.008,1);E[1].position=.78;E[1].color=(.012,.055,.075,1) if SZ<3 else (.03,.03,.085,1);sx=nd(t,'SeparateXYZ');t.links.new(tc.outputs['Generated'],sx.inputs[0]);hz=nd(t,'MapRange',interpolation_type='SMOOTHSTEP');hz.inputs['From Min'].default_value=0;hz.inputs['From Max'].default_value=.3;hz.inputs['To Min'].default_value=.05;t.links.new(sx.outputs[2],hz.inputs[0]);hm=nd(t,'MixRGB',blend_type='MULTIPLY');hm.inputs[0].default_value=1;t.links.new(cr.outputs[0],hm.inputs[1]);t.links.new(hz.outputs[0],hm.inputs[2]);t.links.new(hm.outputs[0],bg.inputs[0]);bg.inputs[1].default_value=1.
v=[];f=[]
for i in range(520):
    a=random.uniform(0,TAU);z=random.random()**1.3*.85+.03;q=math.sqrt(1-z*z);c=Ve((math.cos(a)*q,math.sin(a)*q,z))*55;s=.03+.09*random.random()**4
    o=len(v);v+=[c+Ve((s,0,0)),c+Ve((-s,0,0)),c+Ve((0,0,s)),c+Ve((0,0,-s)),c+Ve((0,s,0)),c+Ve((0,-s,0))];f+=[(o+x,o+y,o+z_) for x in(0,1) for y in(2,3) for z_ in(4,5)]
sm=pr('stern',Base_Color=(0,0,0,1),Emission_Strength=3);sm.node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value=(.75,.9,1,1);mesh('sterne',v,f,sm)
cd=bpy.data.cameras.new('c');cam=bpy.data.objects.new('c',cd);S.collection.objects.link(cam);S.camera=cam;cd.dof.use_dof=True;cd.dof.aperture_fstop=2.2;cd.clip_end=300
def blick(p,z,foc=None,lens=35,roll=0):
    cam.location=p;d=Ve(z)-Ve(p);cam.rotation_mode='QUATERNION';cam.rotation_quaternion=d.to_track_quat('-Z','Y');cd.lens=lens;cd.dof.focus_distance=(Ve(foc or z)-Ve(p)).length
glut=lambda n,c,s:(lambda m:(m.node_tree.nodes['Principled BSDF'].inputs['Emission Color'].__setattr__('default_value',(*c,1)),m)[1])(pr(n,Base_Color=(0,0,0,1),Emission_Strength=s))
def torlinien(R,r,m,n=16,rad=.004,k=1):
    o=bpy.data.objects.new('tor',None);S.collection.objects.link(o)
    for b_ in range(n):
        P=[]
        for i in range(73):
            u=i/72*TAU;w=b_/n*TAU+u*k;q=R+r*math.cos(u);P.append((q*math.cos(w),q*math.sin(w),r*math.sin(u)))
        x=rohr(P,rad,m,k=4);x.parent=o
    return o
def quelle(s=1):
    """Kristall mit Torus im Herzen"""
    q=bpy.data.objects.new('q',None);S.collection.objects.link(q)
    gm=pr('kristall',Base_Color=(.8,.95,1,1),Transmission_Weight=1,Roughness=0,IOR=1.55)
    me=bpy.data.meshes.new('k');import bmesh;bm=bmesh.new();bmesh.ops.create_icosphere(bm,subdivisions=1,radius=.34*s);bm.to_mesh(me);me.materials.append(gm);o=bpy.data.objects.new('k',me);S.collection.objects.link(o);o.parent=q
    t_=torlinien(.12*s,.09*s,glut('kern',(1,.5,.18),1.3),14,.0017*s);t_.parent=q
    l=licht('POINT',(0,0,0),45*s*s,(.5,.85,1),.1);l.parent=q;return q,t_
EV=json.load(open('ev.json'))
def baum(pos,gaia,sk=1):
    x=0
    random.seed(11 if gaia else 23);Z=[];B=[]
    def ast(p,d,l,r,t,t0):
        n=6;P=[p];q=p;dd=d.copy()
        for i in range(n):
            dd=(dd+Ve((random.gauss(0,.1),random.gauss(0,.1),random.gauss(.02,.05)))).normalized();q=q+dd*l/n;P.append(q)
        PP=[]
        for i in range(n):
            a_,b_,c_,d_=P[max(0,i-1)],P[i],P[i+1],P[min(n,i+2)]
            for k_ in range(3 if t<4 else 1):
                w=k_/3;PP.append(.5*((2*b_)+(c_-a_)*w+(2*a_-5*b_+4*c_-d_)*w*w+(3*b_-a_-3*c_+d_)*w**3))
        P2=PP+[P[-1]]
        t1=t0+(.17 if t else .24);Z.append((P2,r,r*.66,t0,t1))
        if t>=4:
            for p_ in P[1::2]:B.append((p_,t1))
        if t==6:B.append((q,t1));return
        for i in range(3 if t in(0,1) else 2):
            a=Ve((random.gauss(0,1),random.gauss(0,1),random.gauss(.15,.5)));a=(a-dd*a.dot(dd)).normalized();ast(q,(dd*(.8 if t else 1)+a*random.uniform(.55,.85)).normalized(),l*random.uniform(.68,.82),r*.64,t+1,t1-.04)
    ast(Ve((x,0,.02)),Ve((0,0,1)),1.35,.17,0,0);T1=max(z[4] for z in Z);v=[];f=[];g=[];K=10
    for P,r0,r1,a,b_ in Z:
        o=len(v);N=len(P)
        for i,p in enumerate(P):
            tt=(P[min(N-1,i+1)]-P[max(0,i-1)]).normalized();a1=tt.cross(Ve((.3,1,.1))).normalized();b1=tt.cross(a1);r=mix(r0,r1,i/(N-1))*(1+(.9*math.exp(-i*.55) if a==0 else 0))
            for j in range(K):w=j/K*TAU;v.append(p+(a1*math.cos(w)+b1*math.sin(w))*r*(1+(.13*math.sin(w*3+i*.35)+.07*math.sin(w*5-i*.5))*(r0>.03)));g.append((*p,mix(a,b_,i/(N-1))/T1))
        for i in range(N-1):
            for j in range(K):f.append((o+i*K+j,o+i*K+(j+1)%K,o+(i+1)*K+(j+1)%K,o+(i+1)*K+j))
    for i in range(9):
        a=i/9*TAU+random.uniform(-.2,.2);L=random.uniform(.7,1.15);o=len(v);P=[Ve((x+math.cos(a+.25*s)*(.12+L*s),math.sin(a+.25*s)*(.12+L*s),.22*(1-s)**2+.01)) for s in [k/6 for k in range(7)]]
        for k,p in enumerate(P):
            d=Ve((-math.sin(a),math.cos(a),0));r=.075*(1-k/6.5)
            for j in range(K):w=j/K*TAU;v.append(p+d*math.cos(w)*r+Ve((0,0,1))*math.sin(w)*r);g.append((*p,.1*k/6))
        for k in range(6):
            for j in range(K):f.append((o+k*K+j,o+k*K+(j+1)%K,o+(k+1)*K+(j+1)%K,o+(k+1)*K+j))
    rm=pr('rinde',Base_Color=(.05,.04,.03,1),Roughness=.85);t=rm.node_tree;b=t.nodes['Principled BSDF'];L=t.links;tc=nd(t,'TexCoord');mp=nd(t,'Mapping');mp.inputs['Scale'].default_value=(11,11,2.4);L.new(tc.outputs['Object'],mp.inputs[0]);n1=nd(t,'TexNoise',Scale=1.3,Detail=9,Roughness=.68,Distortion=1.2);L.new(mp.outputs[0],n1.inputs['Vector']);vo=nd(t,'TexVoronoi',feature='DISTANCE_TO_EDGE',Scale=1.5);mv=nd(t,'MixRGB');mv.inputs[0].default_value=.22;L.new(mp.outputs[0],mv.inputs[1]);L.new(n1.outputs[1],mv.inputs[2]);L.new(mv.outputs[0],vo.inputs['Vector']);ri=nd(t,'MapRange');ri.inputs['From Max'].default_value=.22;L.new(vo.outputs[0],ri.inputs[0])
    hm=nd(t,'Math',operation='MULTIPLY_ADD');hm.inputs[1].default_value=.75;L.new(ri.outputs[0],hm.inputs[0]);L.new(n1.outputs[0],hm.inputs[2]);bu=nd(t,'Bump',Strength=1,Distance=.05);L.new(hm.outputs[0],bu.inputs['Height']);L.new(bu.outputs[0],b.inputs['Normal']);cr=nd(t,'ValToRGB');mm=nd(t,'Math',operation='MULTIPLY');L.new(ri.outputs[0],mm.inputs[0]);L.new(n1.outputs[0],mm.inputs[1]);L.new(mm.outputs[0],cr.inputs[0]);E=cr.color_ramp.elements;E[0].color=(.012,.009,.008,1);E[1].position=.62;E[1].color=(.19,.145,.105,1) if gaia else (.27,.2,.23,1)
    ge=nd(t,'NewGeometry');sp=nd(t,'SeparateXYZ');L.new(ge.outputs['Normal'],sp.inputs[0]);n2=nd(t,'TexNoise',Scale=3.5,Detail=6);L.new(tc.outputs['Object'],n2.inputs['Vector']);mo=nd(t,'MapRange');mo.inputs['From Min'].default_value=.5;mo.inputs['From Max'].default_value=.68;L.new(n2.outputs[0],mo.inputs[0]);mk=nd(t,'MixRGB');mk.inputs[2].default_value=(.035,.075,.018,1) if gaia else (.14,.07,.17,1);L.new(mo.outputs[0],mk.inputs[0]);L.new(cr.outputs[0],mk.inputs[1]);L.new(mk.outputs[0],b.inputs['Base Color'])
    st=mesh('stamm',v,f,rm);v=np.array([tuple(p) for p in v],dtype=np.float32);g=np.array(g,dtype=np.float32)
    # Blaetter / Blueten
    C=[];V_=[];FF=[];tt=[];farb=[]
    for p,a in B:
        for _ in range(9 if gaia else 11):
            c=np.array(p)+rng.normal(0,.13,3);n=rng.normal(0,1,3);n/=np.linalg.norm(n);u=np.cross(n,[.3,.5,.8]);u/=np.linalg.norm(u);w0=np.cross(n,u);s=rng.uniform(.038,.075)*(1 if gaia else .72);o=len(V_)
            # Blatt: zwei gefaltete Haelften mit Spitze; Bluete: fuenf Blaetter
            if gaia:
                Q=[(-1,0,0),(-.45,-.42,.2),(.25,-.36,.16),(1,0,-.18),(.25,.36,.16),(-.45,.42,.2),(-.1,0,-.05)];QF=[(0,1,2,6),(6,2,3),(6,3,4),(0,6,4,5)]
            else:
                Q=[(0,0,0)];QF=[]
                for k_ in range(5):
                    w=k_/5*TAU;m_=len(Q)
                    for ra,dw,hz in((.62,-.5,.22),(1,0,.38),(.62,.5,.22)):Q.append((math.cos(w+dw)*ra,math.sin(w+dw)*ra,hz))
                    QF.append((0,m_,m_+1,m_+2))
            tz=min(.99,a/T1+rng.uniform(-.03,.06));fz=rng.random()
            for k_ in Q:V_.append((u*k_[0]+w0*k_[1]+n*k_[2])*s);C.append(c);tt.append(tz)
            FF+=[tuple(o+k_ for k_ in q_) for q_ in QF];farb+=[min(1,fz*.8+.2*(k_[2]>.3 if not gaia else k_[0]>.5)) for k_ in Q]
    lm,t,b=mat('laub');at=nd(t,'Attribute',attribute_name='u');cr=nd(t,'ValToRGB');t.links.new(at.outputs['Fac'],cr.inputs[0]);E=cr.color_ramp.elements;E[0].color=(.012,.05,.012,1) if gaia else (.42,.13,.6,1);E[1].color=(.13,.27,.05,1) if gaia else (.98,.62,.86,1)
    df=nd(t,'BsdfDiffuse');tl=nd(t,'BsdfTranslucent');ms=nd(t,'MixShader');ms.inputs[0].default_value=.5;em=nd(t,'Emission',Strength=.02 if gaia else .1);as_=nd(t,'AddShader')
    for x_ in(df,tl,em):t.links.new(cr.outputs[0],x_.inputs[0])
    t.links.new(df.outputs[0],ms.inputs[1]);t.links.new(tl.outputs[0],ms.inputs[2]);gs=nd(t,'BsdfGlossy',Roughness=.38);gs.inputs[0].default_value=(1,1,1,1);m9=nd(t,'MixShader');m9.inputs[0].default_value=.07 if gaia else .02;t.links.new(ms.outputs[0],m9.inputs[1]);t.links.new(gs.outputs[0],m9.inputs[2]);t.links.new(m9.outputs[0],as_.inputs[0]);t.links.new(em.outputs[0],as_.inputs[1]);t.links.new(as_.outputs[0],t.nodes['Material Output'].inputs['Surface'])
    lb=mesh('laub',np.array(V_)+np.array(C),FF,lm,farb);V_=np.array(V_,dtype=np.float32);C=np.array(C,dtype=np.float32);tt=np.array(tt,dtype=np.float32)
    st.location=lb.location=pos;st.scale=lb.scale=(sk,)*3
    def wachs(q,T):
        k=np.clip((q*1.12-g[:,3])/.1,0,1)[:,None];st.data.vertices.foreach_set('co',(g[:,:3]+(v-g[:,:3])*k*np.array([mix(.45,1,min(1,q*1.1))],dtype=np.float32)).ravel());st.data.update()
        k=np.clip((q*1.12-tt)/.09,0,1)[:,None];wi=np.stack([np.sin(T*1.3+C[:,0]*3+C[:,2]*2),np.cos(T*1.1+C[:,1]*3),np.sin(T*1.7+C[:,0]*4)],1)*.012;lb.data.vertices.foreach_set('co',(C+wi+V_*k).astype(np.float32).ravel());lb.data.update()
    return wachs

N=180;NAH='nah' in sys.argv[10:];MOD=float(os.environ.get('T','1'));MORPH='morph' in sys.argv[10:]
# Körper: MakeHuman-Grundmodell (CC0), nur Haut und Augen
V=[];F_=[];gr='';AUG=[]
for l in open('base.obj'):
    if l[:2]=='v ':x,y,z=map(float,l.split()[1:4]);V.append((x,-z,y))
    elif l[:2]=='g ':gr=l[2:].strip()
    elif l[:2]=='f ':
        if gr=='body':F_.append([int(a.split('/')[0])-1 for a in l.split()[1:]])
        elif gr in('helper-l-eye','helper-r-eye'):AUG.append([int(a.split('/')[0])-1 for a in l.split()[1:]])
A=np.array(V);b_=np.array(sorted({i for f in F_ for i in f}));lo=A[b_].min(0);hi=A[b_].max(0);SK=4.1/(hi[2]-lo[2]);A=(A-[0,(lo[1]+hi[1])/2,lo[2]])*SK
print('KOERPER',(hi-lo)*SK,len(F_))
def teil(fs,m,sub):
    ix=sorted({i for f in fs for i in f});mp={i:k for k,i in enumerate(ix)};o=mesh('k',A[ix],[[mp[i] for i in f] for f in fs],m)
    if sub:s=o.modifiers.new('s','SUBSURF');s.levels=s.render_levels=sub
    return o
def fluss(t,at,k):
    pass
km,t,b=mat('licht_koerper');L=t.links
b.inputs['Base Color'].default_value=(.03,.10,.22,1);b.inputs['Roughness'].default_value=.16;b.inputs['Coat Weight'].default_value=.6;b.inputs['Coat Roughness'].default_value=.05
lw=nd(t,'LayerWeight',Blend=.42);cr=nd(t,'ValToRGB');L.new(lw.outputs['Facing'],cr.inputs[0]);E=cr.color_ramp.elements;E[0].position=.18;E[0].color=(.24,.24,.24,1);E[1].position=.90;E[1].color=(1,1,1,1)
# Rand leuchtet kühl, zum Herzen hin warm
ge=nd(t,'NewGeometry');HZ=Ve((0,.0,2.93));di=nd(t,'VectorMath',operation='DISTANCE');L.new(ge.outputs['Position'],di.inputs[0]);di.inputs[1].default_value=HZ
wr=nd(t,'ValToRGB');mr=nd(t,'MapRange');mr.inputs['From Max'].default_value=2.6;L.new(di.outputs['Value'],mr.inputs[0]);L.new(mr.outputs[0],wr.inputs[0]);E=wr.color_ramp.elements;E[0].position=.10;E[0].color=(1,.62,.30,1);E[1].position=.62;E[1].color=(.10,.42,1,1);e=E.new(.34);e.color=(.55,.55,.85,1)
pw=nd(t,'Math',operation='POWER');L.new(lw.outputs['Facing'],pw.inputs[0]);pw.inputs[1].default_value=2.2;ml=nd(t,'Math',operation='MULTIPLY');L.new(pw.outputs[0],ml.inputs[0]);ml.inputs[1].default_value=1.9
L.new(wr.outputs[0],b.inputs['Emission Color']);L.new(ml.outputs[0],b.inputs['Emission Strength'])
tr=nd(t,'BsdfTransparent');tr.inputs[0].default_value=(.80,.90,1,1);ms=nd(t,'MixShader');vf=nd(t,'Math',operation='MULTIPLY');sb=nd(t,'Math',operation='SUBTRACT');sb.inputs[0].default_value=1;L.new(ge.outputs['Backfacing'],sb.inputs[1]);L.new(cr.outputs[0],vf.inputs[0]);L.new(sb.outputs[0],vf.inputs[1]);L.new(vf.outputs[0],ms.inputs[0]);L.new(tr.outputs[0],ms.inputs[1]);L.new(b.outputs[0],ms.inputs[2]);L.new(ms.outputs[0],t.nodes['Material Output'].inputs[0])
# Geschlossene Haut: Augen einschmelzen, innere Hohlräume (Mund) entfernen
KO=teil(F_+AUG,km,0);md=KO.modifiers.new('r','REMESH');md.mode='VOXEL';md.voxel_size=.0135;md.use_smooth_shade=True;sm_=KO.modifiers.new('g','SMOOTH');sm_.factor=.5;sm_.iterations=5
me=bpy.data.meshes.new_from_object(KO.evaluated_get(bpy.context.evaluated_depsgraph_get()));import bmesh
bm=bmesh.new();bm.from_mesh(me);bm.verts.ensure_lookup_table();seen=set();T_=[]
for v0 in bm.verts:
    if v0.index in seen:continue
    st=[v0];seen.add(v0.index);il=[]
    while st:
        x=st.pop();il.append(x)
        for e in x.link_edges:
            y=e.other_vert(x)
            if y.index not in seen:seen.add(y.index);st.append(y)
    T_.append(il)
T_.sort(key=len);print('TEILE',[len(x) for x in T_][-5:])
bmesh.ops.delete(bm,geom=[x for il in T_[:-1] for x in il],context='VERTS');bm.to_mesh(me);me.materials.clear();me.materials.append(km);KO.modifiers.clear();KO.data=me
for p in me.polygons:p.use_smooth=True
WERT={k:[] for k in('zt','D','DS','AF','AK')};FARB={'koerper':[],'strom':[]}
def wert(t,k,v=0.):n=nd(t,'Value');n.outputs[0].default_value=v;WERT[k].append(n.outputs[0]);return n.outputs[0]
def ma2(t,op,a,b):
    n=nd(t,'Math',operation=op)
    for i,x in enumerate((a,b)):
        if hasattr(x,'node'):t.links.new(x,n.inputs[i])
        else:n.inputs[i].default_value=x
    return n.outputs[0]
def ueber(t,a,b):
    g=nd(t,'NewGeometry');x=nd(t,'SeparateXYZ');t.links.new(g.outputs['Position'],x.inputs[0]);d=ma2(t,'SUBTRACT',x.outputs[2],wert(t,'zt',9.));m=nd(t,'MapRange',interpolation_type='SMOOTHSTEP');m.inputs['From Min'].default_value=a;m.inputs['From Max'].default_value=b;t.links.new(d,m.inputs[0]);return m.outputs[0]
def blind(t,sc,lo,dk='D'):
    g=nd(t,'NewGeometry');n=nd(t,'TexNoise',Scale=sc,Detail=3);t.links.new(g.outputs['Position'],n.inputs['Vector']);m=nd(t,'MapRange',interpolation_type='SMOOTHSTEP');m.inputs['From Min'].default_value=lo;m.inputs['From Max'].default_value=lo+.07;m.inputs['To Min'].default_value=.03;t.links.new(n.outputs[0],m.inputs[0])
    return ma2(t,'MINIMUM',1,ma2(t,'MAXIMUM',ma2(t,'MAXIMUM',m.outputs[0],ueber(t,-.2,.2)),ma2(t,'SUBTRACT',1,wert(t,dk))))
def verfaerbe(t,alt,k,ziel):
    m=nd(t,'MixRGB');t.links.new(wert(t,'AF') if k=='strom' else ma2(t,'MULTIPLY',ueber(t,-.1,.5),wert(t,'AK')),m.inputs[0])
    if hasattr(alt,'node'):t.links.new(alt,m.inputs[1])
    else:m.inputs[1].default_value=(*alt,1)
    FARB[k].append(m.inputs[2]);t.links.new(m.outputs[0],ziel)
t=km.node_tree;t.links.new(ma2(t,'MULTIPLY',ml.outputs[0],blind(t,1.9,.50)),b.inputs['Emission Strength']);verfaerbe(t,wr.outputs[0],'koerper',b.inputs['Emission Color'])
# Drei Ströme um den Körper: gleiche Farben, gleiche Machart wie im Film
SM=[];SG=[]
for i,c in enumerate((ROT,BLAU,GOLD)):
    m,vt,vg=strom('s%d'%i,c,1.0,4);P=[];t=m.node_tree;e=next(n for n in t.nodes if n.type=='EMISSION');alt=e.inputs[1].links[0].from_socket;t.links.new(ma2(t,'MULTIPLY',alt,blind(t,1.5,.47,'DS')),e.inputs[1]);verfaerbe(t,c,'strom',e.inputs[0])
    for k in range(240):
        u=k/239;r=mix(1.75,1.32,ease(u/.6))*(1-.992*ease((u-.70)/.30));a=i*TAU/3+u*TAU*1.3;P.append((r*math.cos(a),r*math.sin(a),.03+5.25*u**1.04))
    vg.default_value=1.05;SM.append((buendel(P,lambda u:.045*(1-.6*u)*(1-ease((u-.8)/.2))+.009,m,7,8,.0058,190),vt,vg));SG.append(P)
bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=16,radius=.05,location=(0,0,5.29));bpy.context.object.data.materials.append(glut('eins',(1,.86,.6),7))
# Dreifache Flamme: je drei Hüllen, innen heller
FM=[];nu,nk=34,20
def flm(n,c,st,rand):
    m,t,b=mat(n);L=t.links;at=nd(t,'Attribute',attribute_name='u');lw=nd(t,'LayerWeight',Blend=.5);iv=nd(t,'Math',operation='SUBTRACT');iv.inputs[0].default_value=1;L.new(lw.outputs['Facing'],iv.inputs[1]);p=nd(t,'Math',operation='POWER');L.new(iv.outputs[0],p.inputs[0]);p.inputs[1].default_value=rand
    cr=nd(t,'ValToRGB');L.new(at.outputs['Fac'],cr.inputs[0]);E=cr.color_ramp.elements;E[0].position=0;E[0].color=(.35,)*3+(1,);E[1].position=1;E[1].color=(.05,)*3+(1,);x=E.new(.22);x.color=(1,1,1,1);x=E.new(.7);x.color=(.55,)*3+(1,)
    q=nd(t,'Math',operation='MULTIPLY');L.new(p.outputs[0],q.inputs[0]);L.new(cr.outputs[0],q.inputs[1]);q2=nd(t,'Math',operation='MULTIPLY');L.new(q.outputs[0],q2.inputs[0]);q2.inputs[1].default_value=st
    e=nd(t,'Emission');e.inputs[0].default_value=(*c,1);L.new(q2.outputs[0],e.inputs[1]);tr=nd(t,'BsdfTransparent');ad=nd(t,'AddShader');L.new(e.outputs[0],ad.inputs[0]);L.new(tr.outputs[0],ad.inputs[1]);L.new(ad.outputs[0],t.nodes['Material Output'].inputs[0]);return m
for i,c in enumerate((ROT,BLAU,GOLD)):
    for j,(br,ho,st,ra) in enumerate(((1,1,.50,.75),(.58,.74,.34,1.0),(.24,.42,.8,1.1))):
        w=(.0,.03,.25)[j];cc=tuple(mix(x,1,w) for x in c);fs=[(a*nk+k,a*nk+(k+1)%nk,(a+1)*nk+(k+1)%nk,(a+1)*nk+k) for a in range(nu-1) for k in range(nk)]
        FM.append((mesh('fl',[(0,0,0)]*(nu*nk),fs,flm('fl%d%d'%(i,j),cc,st,ra),np.repeat(np.linspace(0,1,nu),nk)),i,br,ho))
FU=[(random.random(),random.uniform(0,TAU),random.randint(1,3),k%3,random.uniform(.004,.009)) for k in range(66)];FO=[]
for f in FU:
    s=f[4];o=mesh('fu',[(s,0,0),(-s,0,0),(0,s,0),(0,-s,0),(0,0,1.6*s),(0,0,-1.6*s)],[(x,y,z) for x in(0,1) for y in(2,3) for z in(4,5)],bpy.data.materials['s%d'%f[3]] if False else glut('fu',(ROT,BLAU,GOLD)[f[3]],9));FO.append(o)
# Violette Flamme: Rot und Blau werden Violett, Gold bleibt Kern. Sie wächst aus dem Herzen um den Körper.
VIO,MAG=(.30,.05,1),(.85,.12,.95)
AF=[];na,ka=44,14
for j in range(26):
    rj=random.Random(j*7+3);inn=j%2;fs=[(a*ka+k,a*ka+(k+1)%ka,(a+1)*ka+(k+1)%ka,(a+1)*ka+k) for a in range(na-1) for k in range(ka)]
    c=tuple(mix(x,y,rj.random()*.75) for x,y in zip(VIO,MAG));m=flm('au%d'%j,c,1,1.25)
    AF.append((mesh('au',[(0,0,0)]*(na*ka),fs,m,np.repeat(np.linspace(0,1,na),ka)),m,j/26*TAU*3+rj.random()*.5,rj.uniform(.50,1.0),rj.uniform(.7,1.05),rj.uniform(.10,.20),rj.randint(5,9),rj.uniform(0,TAU),rj.uniform(.10,.2)))
for a_ in AF:
    t=a_[1].node_tree;e=next(n for n in t.nodes if n.type=='EMISSION');alt=e.inputs[1].links[0].from_socket;t.links.new(ma2(t,'MULTIPLY',alt,ueber(t,-.1,.75)),e.inputs[1])
def em(m):return next(n for n in m.node_tree.nodes if n.type=='EMISSION')
def staerke(m):return [n for n in m.node_tree.nodes if n.type=='MATH' and n.operation=='MULTIPLY' and not n.inputs[1].is_linked][-1]
ASt=[staerke(a_[1]) for a_ in AF]
# Torus: Flusslinien und Haut
tm,tvt,tvg=strom('tor',(.50,.16,1),1.1,2);TO=bpy.data.objects.new('T',None);S.collection.objects.link(TO)
for b_ in range(27):
    P=[]
    for i in range(61):u=i/60*TAU;w_=b_/27*TAU+u*1.1+.12*math.sin(b_*2.4);q=1+.30*math.cos(u);P.append((q*math.cos(w_),q*math.sin(w_),.30*math.sin(u)))
    x=rohr(P,.004+.007*((b_*.618)%1),tm,k=4);x.parent=TO
fs=[];vs=[]
for i in range(72):
    for j in range(24):A_=i/72*TAU;B_=j/24*TAU;vs.append(((1+.285*math.cos(B_))*math.cos(A_),(1+.285*math.cos(B_))*math.sin(A_),.285*math.sin(B_)));fs.append((i*24+j,((i+1)%72)*24+j,((i+1)%72)*24+(j+1)%24,i*24+(j+1)%24))
hm_=flm('torhaut',(.42,.06,1),1,.9);x=mesh('th',vs,fs,hm_,[.22]*len(vs));x.parent=TO;THS=[n for n in hm_.node_tree.nodes if n.type=='MATH' and n.operation=='MULTIPLY' and not n.inputs[1].is_linked][-1]
TL=[licht('POINT',(0,0,9),0,(.45,.1,1),.3) for _ in range(3)]
# Dunkle Stellen: schlucken Licht, zackiger Rand mit fahler Glut
dm,t,b_=mat('dunkel');b_.inputs['Base Color'].default_value=(.004,.003,.005,1);b_.inputs['Roughness'].default_value=.6;lw=nd(t,'LayerWeight',Blend=.5);b_.inputs['Emission Color'].default_value=(.16,.05,.20,1);t.links.new(ma2(t,'MULTIPLY',ma2(t,'POWER',lw.outputs['Facing'],2.),.24),b_.inputs['Emission Strength'])
tr=nd(t,'BsdfTransparent');ms=nd(t,'MixShader');no_=nd(t,'TexNoise',Scale=7.,Detail=4);t.links.new(nd(t,'NewGeometry').outputs['Position'],no_.inputs['Vector']);k_=ma2(t,'MULTIPLY',ma2(t,'POWER',ma2(t,'SUBTRACT',1,lw.outputs['Facing']),.8),ma2(t,'MULTIPLY',no_.outputs[0],2.3));t.links.new(ma2(t,'MINIMUM',.97,k_),ms.inputs[0]);t.links.new(tr.outputs[0],ms.inputs[1]);t.links.new(b_.outputs[0],ms.inputs[2]);t.links.new(ms.outputs[0],t.nodes['Material Output'].inputs[0])
rb_=random.Random(47);BL=[];hv=[v.co.copy() for v in KO.data.vertices]
from mathutils import noise as mn
for k in range(30):
    if k<15:
        c=rb_.choice(hv);c=Ve((c.x*.95,c.y*.95,.5+k/14*3.6)) if abs(c.z-(.5+k/14*3.6))>.25 else c
        nah_=min((v for v in rb_.sample(hv,900)),key=lambda v:abs(v.z-(.5+k/14*3.6))+.15*rb_.random());c=nah_.copy()
    else:
        u=(k-15)/14*.72+.03;i=k%3;a=i*TAU/3+u*TAU*1.3+rb_.uniform(-.4,.4);q=mix(1.75,1.32,ease(u/.6))*rb_.uniform(.72,1.02);c=Ve((q*math.cos(a),q*math.sin(a),.1+5.25*u))
    bmm=bmesh.new();bmesh.ops.create_icosphere(bmm,subdivisions=4,radius=1)
    for v in bmm.verts:n_=v.co.normalized();q=.72+.55*mn.noise(n_*1.3+Ve((k*3.1,0,0)))+.22*mn.noise(n_*3.4+Ve((0,k*2.3,0)));v.co=n_*q
    mm=bpy.data.meshes.new('bl');bmm.to_mesh(mm);mm.materials.append(dm)
    for p_ in mm.polygons:p_.use_smooth=True
    o=bpy.data.objects.new('bl',mm);S.collection.objects.link(o);BL.append((o,c,rb_.uniform(.13,.27),rb_.uniform(0,14),rb_.uniform(0,TAU),rb_.randint(5,11)))
# Funken: jede dunkle Stelle steigt als Licht auf
FK=[]
for b in BL:
    for q in range(9):
        s_=rb_.uniform(.008,.019);m=glut('fk',VIO,8);o=mesh('fk',[(s_,0,0),(-s_,0,0),(0,s_,0),(0,-s_,0),(0,0,1.8*s_),(0,0,-1.8*s_)],[(x,y,z) for x in(0,1) for y in(2,3) for z in(4,5)],m);FK.append((o,m.node_tree.nodes['Principled BSDF'],b,Ve([rb_.gauss(0,.6) for _ in range(3)])*b[2],rb_.uniform(0,.5),rb_.uniform(.8,1.5)))
WE=[tuple(e.color) for e in wr.color_ramp.elements];WV=[(1,.70,.45,1),(.80,.30,1,1),(.34,.10,1,1)]
FL=[licht('POINT',HZ,26,c,.12) for c in((1,.25,.12),(.2,.55,1),(1,.62,.2))]
for l,(p_,e,c) in zip(range(3),(((-4.5,-5,6.5),260,(.35,.6,1)),((5,3,5.5),300,(1,.55,.75)),((-2,6,6),260,(.4,.5,1)))):
    o=licht('AREA',p_,e,c,3);o.rotation_euler=(Ve((0,0,2.4))-Ve(p_)).to_track_quat('-Z','Y').to_euler();FL.append(o)
VL=[licht('POINT',(0,0,.5),1,(.45,.12,1),.3) for _ in range(4)]
WEISS,GO,RUB=(.86,.90,1),(1,.62,.16),(1,.10,.10)
def kf(x,*K):
    for (a,u),(b,v) in zip(K,K[1:]):
        if x<=b:t=ease((x-a)/(b-a));return tuple(mix(p,q,t) for p,q in zip(u,v)) if isinstance(u,tuple) else mix(u,v,t)
    return K[-1][1]
UU=np.linspace(0,1,240)
def rahmen(P,Q):
    t=np.gradient(P,axis=0);t/=np.linalg.norm(t,axis=1)[:,None]+1e-9;a=np.cross(t,Q);a/=np.linalg.norm(a,axis=1)[:,None]+1e-6;return t,a,np.cross(t,a)
def leit(i,T,zz,g):
    # T=0 Kegelspirale, T=1 auf den Torus gewickelt
    e=np.clip((UU-.70)/.30,0,1);e=e*e*(3-2*e);k=np.clip(UU/.6,0,1);k=k*k*(3-2*k);r0=(1.75+(1.32-1.75)*k)*(1-.992*e);z0=.03+5.25*UU**1.04;p0=i*TAU/3+UU*TAU*1.3
    th=UU*TAU*7+i*1.1;r1=g*(1+.30*np.cos(th));z1=zz+g*.30*np.sin(th);p1=i*TAU/3+UU*TAU*1.0
    r_=r0+(r1-r0)*T;z=z0+(z1-z0)*T;p=p0+(p1-p0)*T;P=np.stack([r_*np.cos(p),r_*np.sin(p),z],1)
    q0=np.stack([np.cos(p),np.sin(p),0*p+.35],1);q1=np.stack([np.cos(th)*np.cos(p),np.cos(th)*np.sin(p),np.sin(th)],1);return P,q0+(q1-q0)*T
GEO=[]
for i,(o,_,_) in enumerate(SM):
    P=np.array([list(x) for x in SG[i]]);f0=rahmen(P,leit(i,0,0,1)[1])
    for x in o.children:
        n=len(x.data.vertices);c=np.empty(n*3,np.float32);x.data.vertices.foreach_get('co',c);c=c.reshape(-1,3);u=np.empty(n,np.float32);x.data.attributes['u'].data.foreach_get('value',u);k=np.clip(np.rint(u*239).astype(int),0,239);d=c-P[k];GEO.append((i,x,k,c.copy(),[np.einsum('ij,ij->i',d,f[k]) for f in f0]))
letzt=[None]
def stroeme(T,zz,g):
    if T==0 and letzt[0]==0:return
    letzt[0]=T;L_=[leit(i,T,zz,g) for i in range(3)];R=[rahmen(*x) for x in L_]
    for i,x,k,c,d in GEO:
        v=c if T==0 else L_[i][0][k]+sum(d[m][:,None]*R[i][m][k] for m in range(3));x.data.vertices.foreach_set('co',v.astype(np.float32).ravel());x.data.update()
# Phasen in Bildern (20 je Sekunde): Nigredo 0-60, Kegel wird Torus 60-104, Albedo 98-190, Citrinitas 212-252 (Feuer wird Torusfeld), Rubedo 252-320
Z0,Z1=98,186
def hoehe(f):return 5.0-(5.0+.25)*max(0,min(1,(f-Z0)/(Z1-Z0)))
def bild(fr):
    p=fr/N;w=TAU*p;zt=kf(fr,(80,6.2),(98,5.0)) if fr<Z0 else hoehe(fr);zt=9. if fr<60 else zt
    D=kf(fr,(0,0.),(42,1.),(186,1.),(192,0.));V=kf(fr,(98,0.),(130,1.),(270,1.),(290,0.));T1=kf(fr,(120,0.),(150,1.),(290,1.),(318,0.));ein=ease((fr-250)/34);feld=ease((fr-208)/40)
    for k,v in(('zt',zt),('D',D),('DS',kf(fr,(0,0.),(42,1.),(54,1.),(72,0.))),('AF',kf(fr,(52,0.),(74,1.),(262,1.),(312,0.))),('AK',kf(fr,(96,0.),(104,.9),(270,.9),(316,0.)))):
        for x in WERT[k]:x.default_value=v
    for x in FARB['koerper']:x.default_value=(*kf(fr,(98,(.62,.34,1)),(150,(.70,.55,1)),(190,WEISS),(214,WEISS),(244,GO),(272,(1,.22,.12)),(318,(1,.4,.2))),1)
    for i,x in enumerate(FARB['strom']):x.default_value=(*kf(fr,(60,[MAG,VIO,(.55,.08,1)][i]),(190,[MAG,VIO,(.55,.08,1)][i]),(240,GO),(290,[ROT,BLAU,GOLD][i])),1)
    # Die Ströme drehen schneller, bis aus dem Kegel ein Torus wird; unten lösen sie sich wieder zur Spirale
    zz=kf(fr,(66,2.6),(98,5.0)) if fr<Z0 else hoehe(fr);zz=max(.16,zz);TS=kf(fr,(66,0.),(102,1.),(190,1.),(236,0.));g_=mix(1.28,.80,ease((zz-2.6)/2.2))*(1+.35*ease((fr-Z1)/20))
    stroeme(TS,zz,g_);sp=TAU*kf(fr,(50,0.),(200,6.),(250,7.))
    for i,(o,vt,vg) in enumerate(SM):o.rotation_euler=(0,0,w+sp);vt.default_value=-6*p-2*sp/TAU
    fc_=kf(fr,(60,0.),(208,0.),(242,1.),(270,2.))
    for j,(o,m,a0,ho,rb,wd_,n_,ph,st) in enumerate(AF):
        o.hide_render=V<.01
        if o.hide_render:continue
        U=np.linspace(0,1,na);top=(.35+5.0*ho)*(1+.05*math.sin(w*n_+ph));z=.02+U*top;q=z/5.35
        R_=rb*(.50+.62*np.sin(np.pi*np.clip(q,0,1)**.62))*(1-np.clip(q,0,1)**3)
        a=a0+w*2+q*2.0+np.sin(w*n_-U*5+ph)*.16*U;R_=R_+np.sin(w*(n_+2)-U*6.5+ph)*.09*U
        wi=wd_*(1.25+ho)*np.sin(np.pi*np.minimum(1,U*.96+.04)**.55)*(1-U)**.35;K=np.arange(ka)/ka*TAU
        # Citrinitas: der Flammenkegel stülpt sich um und wird zum Torusfeld um den Menschen
        if feld>0:
            f_=np.clip(feld*1.6-.6*U,0,1);f_=f_*f_*(3-2*f_);th=math.pi*1.30-U*TAU*(.62+.3*ho);rr=.62+.12*(rb-.75);Rf=.92+rr*np.cos(th)*1.0;zf=2.75+(1.75+.5*(rb-.75))*np.sin(th)
            R_=R_+(np.maximum(.34,Rf)-R_)*f_;z=z+(zf-z)*f_;a=a+feld*TAU+U*1.2*f_;wi=wi*(1-.25*f_)
        # Rubedo: das Feuer zieht sich ins Herz zusammen
        R_=R_*(1-.93*ein);wi=wi*(1-.75*ein);z=mix(1,.17,ein)*(z-HZ.z)+HZ.z
        ta=np.stack([-np.sin(a),np.cos(a)],1);ra=np.stack([np.cos(a),np.sin(a)],1)
        X=(ra[:,0]*R_)[:,None]+(wi*ta[:,0])[:,None]*np.cos(K)+(wi*.45*ra[:,0])[:,None]*np.sin(K);Y=(ra[:,1]*R_)[:,None]+(wi*ta[:,1])[:,None]*np.cos(K)+(wi*.45*ra[:,1])[:,None]*np.sin(K)
        o.data.vertices.foreach_set('co',np.stack([X,Y,np.repeat(z[:,None],ka,1)],2).astype(np.float32).ravel());o.data.update();ASt[j].inputs[1].default_value=st*V*mix(kf(fr,(130,.8),(186,1.1),(214,1.0),(242,.52),(262,.6)),.22,ein)
        c0=tuple(mix(x,y,(j*.618%1)*.75) for x,y in zip(VIO,MAG));em(m).inputs[0].default_value=(*(tuple(mix(x,y,fc_) for x,y in zip(c0,(1,.50,.10))) if fc_<1 else tuple(mix(x,y,fc_-1) for x,y in zip((1,.50,.10),(1,.10,.06)))),1)
    zeig=ease((fr-80)/22)*(1-ease((fr-188)/16));TO.location=(0,0,zz);TO.scale=(g_,g_,g_);TO.rotation_euler=(.03*math.sin(w*3),.03*math.cos(w*3),w+sp)
    for x in TO.children:x.hide_render=zeig<.01
    tvt.default_value=-w/TAU*12;em(tm).inputs[0].default_value=(*(mix(x,y,.10) for x,y in zip((.36,.05,1),(1,.6,1))),1);tvg.default_value=2*zeig;THS.inputs[1].default_value=.24*zeig
    for i,l in enumerate(TL):a=i*TAU/3+w*3;l.location=(math.cos(a)*g_,math.sin(a)*g_,max(.35,zz-.1));l.data.energy=60*max(zeig,TS)
    for o,c,sz,sp_,ph,n_ in BL:
        q=ease((fr-6-sp_*1.6)/16)*(1-ease((c.z+.15-zt)/.55));o.hide_render=q<.01;z_=1+.10*math.sin(w*n_+ph)+.06*math.sin(w*(n_*2+1)+ph)
        o.location=c+Ve((math.sin(w*n_+ph),math.cos(w*(n_+1)+ph),math.sin(w*(n_+3))))*.012;o.scale=(sz*q*z_,sz*q*z_,sz*q*(2-z_)*1.15);o.rotation_euler=(ph,w+ph,ph*2)
    for o,bn,b_,v_,dt,vm in FK:
        c=b_[1];tp=Z0+max(0,5.0-c.z)/5.25*(Z1-Z0);x=(fr-tp)/20-dt+.15;o.hide_render=x<0 or x>2.6
        if o.hide_render:continue
        q=ease(x/2.6);a=math.atan2(c.y+v_.y,c.x+v_.x)+q*2.2;r_=math.hypot(c.x+v_.x,c.y+v_.y)*(1-.75*q);o.location=(math.cos(a)*r_,math.sin(a)*r_,mix(c.z+v_.z,min(5.3,c.z+vm*2.4),q));o.scale=(math.sin(math.pi*min(1,x/2.6))**.5,)*3
        bn.inputs['Emission Color'].default_value=(*(tuple(mix(x_,y,min(1,q*2.4)) for x_,y in zip((.55,.08,1),(1,.72,.30)))),1);bn.inputs['Emission Strength'].default_value=mix(5,12,q)
    lc=kf(fr,(60,(.45,.12,1)),(208,(.45,.12,1)),(240,(1,.6,.2)),(268,(1,.2,.12)))
    for i,l in enumerate(VL):a=i*TAU/4+w*2;l.location=(math.cos(a)*.95*(1-.8*ein),math.sin(a)*.95*(1-.8*ein),mix(.6+i*.9,HZ.z,ein));l.data.color=lc;l.data.energy=34*V*ease((.6+i*.9-zt+.5)/.8)*(1+.2*math.sin(w*7+i*2))
    for o,vt,vg in SM:vt.default_value=-round(6)*p;o.rotation_euler=(0,0,w)
    U=np.linspace(0,1,nu);K=np.arange(nk)/nk*TAU
    for o,i,br,ho in FM:
        fc=(ROT,BLAU,GOLD)[i];zc=GOLD if i==2 else (MAG if i==0 else VIO);dk=1-.72*D*(1-ease((fr-124)/16))*(1 if i!=2 else .8);zc=kf(fr,(60,zc),(200,zc),(240,GO),(268,(1,.09,.05)),(286,(1,.40,.08)));em(o.data.materials[0]).inputs[0].default_value=(*(mix(mix(x,y,T1),1,(.0,.03,.25)[[1,.58,.24].index(br)])*dk*(1+1.3*kf(fr,(262,0.),(284,1.),(318,0.))) for x,y in zip(fc,zc)),1)
        b0=i*TAU/3+w*2;H=(1+(.45 if i<2 else .1)*T1)*(.72+.07*math.sin(w*9+i*2.1)+.045*math.sin(w*17+i*4))*ho;R_=.055+.125*np.sin(np.pi*U**.62)+.05*U**3;R_=R_*(1-(.62 if i<2 else .97)*T1);a=b0+U*1.7;fl=U**1.6*.085
        cx=HZ.x+np.cos(a)*R_+np.sin(w*14+i*1.9-U*4.6)*fl;cy=HZ.y+np.sin(a)*R_*.42+np.cos(w*12+i*2.3-U*4.1)*fl*.35;cz=HZ.z-.30+U*H+.02*(1-br)*3
        wi=(1+(.55 if i<2 else -.1)*T1)*.098*br*(np.sin(np.pi*np.minimum(1,U*.97+.03)**.50)**1.0)*(1-U)**.45*1.25
        X=cx[:,None]+wi[:,None]*np.cos(K)[None];Y=cy[:,None]+wi[:,None]*np.sin(K)[None]*.7;Z=np.repeat(cz[:,None],nk,1);o.data.vertices.foreach_set('co',np.stack([X,Y,Z],2).astype(np.float32).ravel());o.data.update()
    for o,f in zip(FO,FU):
        u=(f[0]+f[2]*3*p)%1;a=f[1]+w*2+u*2.4;r=.06+.20*u;o.location=HZ+Ve((math.cos(a)*r,math.sin(a)*r*.45,-.1+u*1.15));o.scale=(math.sin(math.pi*u),)*3
    for i in range(3):FL[i].data.color=tuple(mix(x,y,T1) for x,y in zip(((1,.25,.12),(.2,.55,1),(1,.62,.2))[i],((.8,.2,1),(.45,.2,1),(1,.62,.2))[i]));FL[i].data.energy=(1-.6*D*(1-ease((fr-124)/16)))*(1+5*kf(fr,(264,0.),(284,1.),(318,0.)))*26*(1+.18*math.sin(w*9+i*2.1));a=i*TAU/3+w*2+.6;FL[i].location=HZ+Ve((math.cos(a)*.12,math.sin(a)*.1,.05))
    h[0][0].inputs['W'].default_value=.55*math.sin(w);h[1][0].inputs['W'].default_value=.9*math.cos(w);wv.inputs['Phase Offset'].default_value=-TAU*6*p
    a=-math.pi/2-w
    if NAH:blick((math.cos(a)*4.1,math.sin(a)*4.1,3.35),(0,0,2.95),HZ,46)
    else:blick((math.cos(a)*10.6,math.sin(a)*10.6,3.1),(0,0,2.52),HZ+Ve((math.cos(a)*.3,math.sin(a)*.3,0)),50)
S.render.engine='CYCLES';C=S.cycles;C.device='CPU';C.samples=SPP;C.use_adaptive_sampling=True;C.adaptive_threshold=.05;C.use_denoising=True;C.denoiser='OPENIMAGEDENOISE';C.max_bounces=7;C.transmission_bounces=6;C.diffuse_bounces=1;C.glossy_bounces=3;C.transparent_max_bounces=12;C.caustics_refractive=False;C.caustics_reflective=False;C.sample_clamp_indirect=3;S.render.use_persistent_data=True
S.render.resolution_x=W;S.render.resolution_y=H;S.render.image_settings.file_format='PNG';S.view_settings.view_transform='AgX';S.view_settings.look='AgX - Medium High Contrast';S.view_settings.exposure=.8;S.render.threads_mode='FIXED';S.render.threads=TH
S.cycles.transparent_max_bounces=26
import time
MF0=float(os.environ.get('MF0','0'));MD=float(os.environ.get('MD','96'))
for fr in range(F0,F1,ST):
    fn=f'{os.path.abspath(OUT)}/m_{fr:04d}.png'
    if os.path.exists(fn):continue
    t0=time.time();bild(fr);S.render.filepath=fn;bpy.ops.render.render(write_still=True);print('BILD',fr,round(time.time()-t0,1),flush=True)
