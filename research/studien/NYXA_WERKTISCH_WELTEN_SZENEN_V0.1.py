# NYXA: Vom Werktisch zu den Welten, Szenen V0.1 (DRAFT). Verantwortung: Johannes Süß. Erzeugt mit Claude Code, 2026-12-29 CET. Übergabe: handoffs/2026/12/2026-12-29_FILM_WERKTISCH_WELTEN_HANDOFF_V0.1.md
# Szenen 1 und 3 bis 8. Aufruf: python DIESE_DATEI szene 0 1 1 1280 720 28 2 sf   (im Ordner: base.obj, ev.json mit [], Zielordner sf)
# Acht Ebenen, je ein Standbild. Aufruf: szene 0 1 1 breite hoehe spp threads ziel
import os,sys
pass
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

S.collection.objects.unlink(KO);HM=KO.data;VIO,MAG=(.30,.05,1),(.85,.12,.95)
def flm(n,c,st,rand):
    m,t,b=mat(n);L=t.links;at=nd(t,'Attribute',attribute_name='u');lw=nd(t,'LayerWeight',Blend=.5);iv=nd(t,'Math',operation='SUBTRACT');iv.inputs[0].default_value=1;L.new(lw.outputs['Facing'],iv.inputs[1]);p=nd(t,'Math',operation='POWER');L.new(iv.outputs[0],p.inputs[0]);p.inputs[1].default_value=rand
    cr=nd(t,'ValToRGB');L.new(at.outputs['Fac'],cr.inputs[0]);E=cr.color_ramp.elements;E[0].position=0;E[0].color=(.35,)*3+(1,);E[1].position=1;E[1].color=(.05,)*3+(1,);x=E.new(.22);x.color=(1,1,1,1);x=E.new(.7);x.color=(.55,)*3+(1,)
    q=nd(t,'Math',operation='MULTIPLY');L.new(p.outputs[0],q.inputs[0]);L.new(cr.outputs[0],q.inputs[1]);q2=nd(t,'Math',operation='MULTIPLY');L.new(q.outputs[0],q2.inputs[0]);q2.inputs[1].default_value=st
    e=nd(t,'Emission');e.inputs[0].default_value=(*c,1);L.new(q2.outputs[0],e.inputs[1]);tr=nd(t,'BsdfTransparent');ad=nd(t,'AddShader');L.new(e.outputs[0],ad.inputs[0]);L.new(tr.outputs[0],ad.inputs[1]);L.new(ad.outputs[0],t.nodes['Material Output'].inputs[0]);return m

def weg(*n):
    for o in list(S.collection.objects):
        if o.name.split('.')[0] in n:o.hide_render=True
def herzfest(z):  # Körpermaterial misst den Abstand zum Herzen in Weltkoordinaten: je Figur auf Objektkoordinaten umstellen
    t=km.node_tree;tc=nd(t,'TexCoord');t.links.new(tc.outputs['Object'],di.inputs[0])
herzfest(0)
def mensch(p,rz=0,s=1):
    o=bpy.data.objects.new('mensch',HM);S.collection.objects.link(o);o.location=p;o.rotation_euler=(0,0,rz);o.scale=(s,)*3;return o
def flamme(p,s=1,hell=1,farben=(ROT,BLAU,GOLD),dreh=0):
    nu,nk=30,16;U=np.linspace(0,1,nu);K=np.arange(nk)/nk*TAU
    for i,c in enumerate(farben):
        for br,ho,st,ra in((1,1,.5,.75),(.58,.74,.34,1.),(.24,.42,.8,1.1)):
            a=i*TAU/len(farben)+dreh+U*1.7;R=.055+.125*np.sin(np.pi*U**.62)+.05*U**3;cx=np.cos(a)*R+np.sin(i*1.9-U*4.6)*U**1.6*.085;cy=np.sin(a)*R*.6;cz=-.30+U*.75*ho;wi=.122*br*np.sin(np.pi*np.minimum(1,U*.97+.03)**.5)*(1-U)**.45
            X=cx[:,None]+wi[:,None]*np.cos(K);Y=cy[:,None]+wi[:,None]*np.sin(K)*.7;Z=np.repeat(cz[:,None],nk,1);v=np.stack([X,Y,Z],2).reshape(-1,3)*s+np.array(p)
            mesh('fl',v,[(q*nk+k,q*nk+(k+1)%nk,(q+1)*nk+(k+1)%nk,(q+1)*nk+k) for q in range(nu-1) for k in range(nk)],flm('f',c,st*hell,ra),np.repeat(U,nk))
def torus(p,R,r,c,n=60,rad=.004,k=1.2,rot=(0,0,0),haut=.16,st=1.1,sz=1):
    e=bpy.data.objects.new('T',None);S.collection.objects.link(e);e.location=p;e.rotation_euler=rot;e.scale=(1,1,sz);MM=[]
    for f_ in(.35,.8,1.7):m,vt,vg=strom('t',c,st*f_,2);vt.default_value=random.random();MM.append(m)
    rt=random.Random(int(abs(R*997+p[0]*31+p[2]*7)))
    for b in range(n):
        P=[]
        # Flammenzüge statt Gitter: verschieden lang, verschieden tief, zu den Enden hin fein
        w0=rt.uniform(0,TAU);u0=rt.uniform(0,TAU);le=1 if n==1 else rt.uniform(.18,.85);kk=k*rt.uniform(.75,1.3);tf=1 if n==1 else rt.uniform(.72,1.06);ph=rt.uniform(0,6)
        for i in range(61):u=u0+i/60*TAU*le;w=w0+u*kk+.07*math.sin(u*3+ph);q=R+r*tf*math.cos(u);P.append((q*math.cos(w),q*math.sin(w),r*tf*math.sin(u)))
        dk=rad*rt.uniform(.35,1.9)*(1 if rt.random()<.85 else 2);rohr(P,(lambda u,dk=dk:dk*(.12+math.sin(math.pi*min(1,max(0,u)))**.7)),MM[rt.choice((0,0,1,1,2))],k=4).parent=e
    if haut:
        vs=[];fs=[]
        for i in range(72):
            for j in range(24):A_=i/72*TAU;B_=j/24*TAU;vs.append(((R+r*.95*math.cos(B_))*math.cos(A_),(R+r*.95*math.cos(B_))*math.sin(A_),r*.95*math.sin(B_)));fs.append((i*24+j,((i+1)%72)*24+j,((i+1)%72)*24+(j+1)%24,i*24+(j+1)%24))
        mesh('th',vs,fs,flm('h',c,haut,.9),[.22]*len(vs)).parent=e
    return e
from mathutils import noise as mn
DM=pr('dunkel',Base_Color=(.004,.003,.006,1),Roughness=.7,Emission_Strength=.03);DM.node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value=(.4,.1,.5,1)
def dunkel(p,s,k=0):
    b=bmesh.new();bmesh.ops.create_icosphere(b,subdivisions=5,radius=1)
    for v in b.verts:n=v.co.normalized();v.co=n*(.75+.6*mn.noise(n*1.4+Ve((k*3.1,0,0)))+.3*mn.noise(n*4+Ve((0,k*2.3,0)))+.12*mn.noise(n*11))
    me=bpy.data.meshes.new('d');b.to_mesh(me);me.materials.append(DM)
    for q in me.polygons:q.use_smooth=True
    o=bpy.data.objects.new('d',me);S.collection.objects.link(o);o.location=p;o.scale=(s if isinstance(s,tuple) else (s,)*3);return o
def dreh(prof,m,n=64,p=(0,0,0)):
    v=[(r*math.cos(a/n*TAU)+p[0],r*math.sin(a/n*TAU)+p[1],z+p[2]) for r,z in prof for a in range(n)];return mesh('dreh',v,[(i*n+a,i*n+(a+1)%n,(i+1)*n+(a+1)%n,(i+1)*n+a) for i in range(len(prof)-1) for a in range(n)],m)
def kolben(p,s=1):
    pf=[(.001,0),(.20,.0),(.36,.05),(.50,.20),(.55,.40),(.50,.60),(.36,.76),(.20,.86),(.13,.95),(.12,1.25),(.12,1.5),(.17,1.55)]
    # feiner Verlauf und Wandstärke
    F=[]
    for i in range(len(pf)-1):
        a,b,c,d=[np.array(pf[max(0,min(len(pf)-1,i+q))]) for q in(-1,0,1,2)]
        for t in np.arange(0,1,.2):F.append(.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t**3))
    F.append(np.array(pf[-1]));F=[(max(.001,x[0]),x[1]) for x in F];I=[(max(.001,r-.022),z+(.022 if z<.6 else 0)) for r,z in F]
    g=pr('glas',Base_Color=(.97,.99,1,1),Transmission_Weight=1,Roughness=.0,IOR=1.45)
    return dreh([(r*s,z*s) for r,z in F+I[::-1]],g,72,p)
def holz(n,c):
    m,t,b=mat(n);tc=nd(t,'TexCoord');mp=nd(t,'Mapping');mp.inputs['Scale'].default_value=(.35,5,5);t.links.new(tc.outputs['Object'],mp.inputs[0]);no=nd(t,'TexNoise',Scale=2.2,Detail=9,Roughness=.65,Distortion=1.2);t.links.new(mp.outputs[0],no.inputs['Vector']);cr=nd(t,'ValToRGB');t.links.new(no.outputs[0],cr.inputs[0]);E=cr.color_ramp.elements;E[0].position=.32;E[0].color=(*[x*.25 for x in c],1);E[1].position=.7;E[1].color=(*c,1);t.links.new(cr.outputs[0],b.inputs['Base Color']);b.inputs['Roughness'].default_value=.42;bu=nd(t,'Bump',Strength=.35,Distance=.02);t.links.new(no.outputs[0],bu.inputs['Height']);t.links.new(bu.outputs[0],b.inputs['Normal']);return m
def kasten(p,s,m,rz=0):
    x,y,z=s;v=[(a*x,b*y,c*z) for a in(-1,1) for b in(-1,1) for c in(-1,1)];o=mesh('k',v,[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)],m);o.location=p;o.rotation_euler=(0,0,rz)
    for q in o.data.polygons:q.use_smooth=False
    be=o.modifiers.new('b','BEVEL');be.width=min(s)*.12;be.segments=3;return o
def flaeche(p,e,c,s,z):
    o=licht('AREA',p,e,c,s);o.rotation_euler=(Ve(z)-Ve(p)).to_track_quat('-Z','Y').to_euler();return o
def kerze(p,h=.7):
    wa=pr('wachs',Base_Color=(.75,.55,.33,1),Subsurface_Weight=.6,Roughness=.5,Emission_Strength=.12);wa.node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value=(1,.35,.08,1)
    dreh([(.001,0),(.13,0),(.13,h-.03),(.115,h),(.06,h-.03),(.001,h-.035)],wa,40,p);rohr([(p[0],p[1],p[2]+h-.04),(p[0]+.01,p[1],p[2]+h+.05)],.008,pr('docht',Base_Color=(.01,.01,.01,1)))
    pf=[(.001,0),(.03,.03),(.042,.09),(.034,.17),(.016,.25),(.001,.32)];dreh(pf,flm('kf',(1,.42,.08),16,.6),24,(p[0]+.01,p[1],p[2]+h+.0));dreh([(r*.5,z*.6) for r,z in pf],glut('kk',(1,.75,.35),14),20,(p[0]+.01,p[1],p[2]+h+.03));licht('POINT',(p[0],p[1]-.02,p[2]+h+.2),75,(1,.50,.18),.06)
def zimmer():
    weg('wasser','sterne');wd.node_tree.nodes['Background'].inputs[1].default_value=.02
EXP=.8
if SZ in(1,8):
    zimmer();H_=holz('tisch',(.20,.085,.035));kasten((0,0,-.12),(4.2,1.7,.12),H_)
    st=pr('stein',Base_Color=(.05,.045,.05,1),Roughness=.85);mesh('wand',[(-12,5,-4),(12,5,-4),(12,5,9),(-12,5,9)],[(0,1,2,3)],st)
    P=(0,-.35,0);kolben(P,1.0);dr=pr('ring',Base_Color=(.10,.06,.03,1),Metallic=1,Roughness=.35);torus((0,-.35,.02),.30,.03,(1,.4,.1),1,.0001,haut=0)
    flaeche((-3.2,1.6,3.2),55,(.45,.65,1),1.2,(0,-.3,.6));flaeche((3.4,.9,2.2),45,(1,.6,.3),.8,(0,-.3,.7))
    for i in range(9):kasten((-3.6+i*.9+.1*math.sin(i*5),4.6,2.75+.24*(i%3==0)),(.30,.16,.42+.12*math.sin(i*2.3)),pr('reg%d'%i,Base_Color=[(.10,.03,.02,1),(.03,.05,.08,1),(.09,.07,.03,1)][i%3],Roughness=.7))
    kasten((0,4.6,2.25),(4.6,.4,.05),H_);licht('POINT',(-3.2,3.6,3.4),60,(1,.5,.2),.2)
    kerze((-1.75,.15,0),.85);kerze((-2.25,.55,0),.5)
    bu=[pr('b%d'%i,Base_Color=(*c,1),Roughness=.7) for i,c in enumerate(((.12,.02,.02),(.02,.05,.09),(.09,.06,.02)))]
    for i in range(3):kasten((2.35+.05*i,.45,.11+.2*i),(.62-.05*i,.42,.095),bu[i],.2-.17*i)
    for i,(x,y,h) in enumerate(((1.45,.75,.55),(3.2,-.25,.42),(-3.1,.1,.6))):
        dreh([(.001,0),(.16,0),(.17,h*.6),(.07,h*.8),(.07,h),(.09,h+.02)],pr('fl%d'%i,Base_Color=[(.25,.5,.35,1),(.5,.25,.1,1),(.2,.3,.6,1)][i],Transmission_Weight=.9,Roughness=.06),40,(x,y,0))
if SZ==1:
    mensch((1.05,1.75,-1.85),-.12,1.0);flamme((1.05,1.66,1.08),1,.75)
    for i,(p,s) in enumerate((((0,-.35,.33),.33),((.12,-.42,.42),.2),((-.16,-.3,.44),.17))):dunkel(p,s,i)
    licht('POINT',(0,-.35,.62),7,VIO,.1);flamme((0,-.38,.60),.5,1.5,(VIO,MAG))
    flaeche((4,-4,5),60,(.3,.5,1),3,(0,0,1));blick((-.75,-5.3,1.3),(.12,.2,.98),(0,-.35,.5),44)
if SZ==8:
    flamme((0,-.35,.46),.85,.8);licht('POINT',(0,-.35,.45),22,(1,.55,.2),.12);torus((0,-.35,.42),.31,.10,(1,.55,.12),60,.0018,haut=.09,st=1.0)
    flaeche((3,-3,4),45,(.3,.5,1),3,(0,0,.6));blick((.55,-2.9,.85),(.0,-.2,.66),(0,-.35,.45),50)
if SZ==3:
    zimmer();wd.node_tree.nodes['Background'].inputs[1].default_value=.02;H_=holz('tisch',(.16,.07,.03));kasten((0,0,1.75),(1.5,.95,.06),H_)
    for x in(-1.3,1.3):
        for y in(-.75,.75):kasten((x,y,.85),(.06,.06,.86),H_)
    bo=pr('boden',Base_Color=(.02,.018,.02,1),Roughness=.25);mesh('bo',[(-20,-20,0),(20,-20,0),(20,20,0),(-20,20,0)],[(0,1,2,3)],bo)
    for x,rz in((-2.45,math.pi/2),(2.45,-math.pi/2)):mensch((x,0,0),rz);flamme((x*.985,0,2.93),1,.8)
    torus((-2.45,0,2.85),1.35,.95,(1,.32,.12),150,.0045,1.0,haut=.045,st=.8);torus((2.45,0,2.85),1.35,.95,(.10,.45,1),150,.0045,1.0,haut=.045,st=.8)
    for i,(p,s) in enumerate((((0,0,2.75),(.16,.3,.52)),((.12,.1,3.45),.2),((-.1,-.1,2.15),.22),((0,.1,3.85),.12))):dunkel(p,s,i+4)
    kerze((.75,-.35,1.81),.35);torus((0,0,2.85),.62,.12,VIO,60,.004,haut=.12)
    flaeche((0,-7,6),260,(.5,.6,1),4,(0,0,2));blick((0,-10.4,3.3),(0,0,2.62),(0,-.4,2.8),42)
if SZ==4:
    weg('wasser');bo=pr('strasse',Base_Color=(.012,.014,.018,1),Roughness=.18);mesh('bo',[(-80,-80,0),(80,-80,0),(80,80,0),(-80,80,0)],[(0,1,2,3)],bo)
    hw=pr('haus',Base_Color=(.03,.032,.04,1),Roughness=.8);WI=[];rr=random.Random(5);au=pr('aus',Base_Color=(.004,.005,.008,1),Roughness=.1)
    ga=[glut('w%d'%i,c,e) for i,(c,e) in enumerate(((ROT,2.2),(BLAU,1.8),(GOLD,2.4),(VIO,3.2)))]
    for sx in(-1,1):
        for r_ in range(3):
            for i in range(13):
                y=-6+i*3.5;x=sx*(4.2+r_*5.2);h_=rr.uniform(3.2,6.8)+r_*1.8;kasten((x+sx*1.6,y,h_/2),(1.6,1.62,h_/2),hw)
                for a in range(3):
                    for b in range(int(h_/1.35)):
                        wy=y-1.0+a*1.0;wz=.95+b*1.3;wx=x-sx*.012;q=abs(wy-15)/20;an=rr.random()<.62;m=ga[3] if an and abs(wy-14+rr.gauss(0,3))<7 else (ga[rr.randrange(3)] if an else au);mesh('f',[(wx,wy-.27,wz-.38),(wx,wy+.27,wz-.38),(wx,wy+.27,wz+.38),(wx,wy-.27,wz+.38)],[(0,1,2,3)],m)
                        if an and r_==0:WI.append((Ve((wx,wy,wz)),m==ga[3]))
    L_=[w for w in WI if w[0].x<0];R_=[w for w in WI if w[0].x>0];sm_=[strom('v%d'%i,c,s_,2)[0] for i,(c,s_) in enumerate(((VIO,2.4),((.9,.5,.2),.5)))]
    for k in range(120):
        a=rr.choice(L_);b=rr.choice(R_);v_=a[1] and b[1]
        if abs(a[0].y-b[0].y)>7 or (not v_ and rr.random()<.72):continue
        P=[];hh=rr.uniform(.8,2.6)
        for i in range(40):
            u=i/39
            if not v_ and u>rr.uniform(.35,.6):break
            p=a[0].lerp(b[0],u);p.z+=math.sin(u*math.pi)*hh;P.append(p)
        if len(P)>4:rohr(P,.016 if v_ else .008,sm_[0 if v_ else 1],k=5)
    torus((0,15,5.0),3.4,1.1,VIO,170,.011,1.2,(math.pi/2,0,0),haut=.05,st=1.1)
    for i in range(9):s_=rr.choice((-1,1));mensch((s_*rr.uniform(.6,2.4),rr.uniform(-3,20),0),rr.uniform(0,6),.42)
    for i,(p,s) in enumerate((((-2.6,1.5,3.2),.6),((2.9,4,4.6),.75),((-1.4,24,4.),1.4),((2.4,-1.,2.),.45))):dunkel(p,s,i+9)
    flaeche((0,-10,14),900,(.3,.45,1),6,(0,8,0));blick((-.5,-11.5,3.6),(.1,12,4.0),(0,6,3),32);EXP=1.0
if SZ==5:
    KU=[(ROT,3,9,.030),(BLAU,9,2,.012),(GOLD,5,16,.018),((.08,.85,.42),12,5,.009),((.95,.30,.62),2,24,.040)]
    for i,(c,n,tw,rad) in enumerate(KU):
        m,vt,vg=strom('k%d'%i,c,1.0,5+i*2);P=[];a0=i*TAU/5+.35
        for k in range(320):
            u=k/319
            if u<.42:t=u/.42;r=mix(11,3.0,ease(t)**.8);a=a0-1.1*(1-t)**1.5;z_=.12+1.3*math.sin(math.pi*t)*(.5+.18*i)+2.0*ease(t)
            else:t=(u-.42)/.58;a=a0+t*TAU*1.25;r=3.0+.75*math.cos(t*TAU*(3+i%3)+i*1.3);z_=2.1+.75*math.sin(t*TAU*(3+i%3)+i*1.3)
            P.append((r*math.cos(a),r*math.sin(a),z_))
        buendel(P,lambda u,n=n:.10+.05*math.sin(u*40)*(n%2),m,n,tw,rad,260)
    torus((0,0,2.1),3.0,.42,VIO,130,.007,1.2,haut=.07,st=.9)
    for i in range(5):
        for j in range(4):a=i*TAU/5+.35+(j-1.5)*.13;q=6.3+.55*(j%2);mensch((q*math.cos(a),q*math.sin(a),0),a-math.pi/2,.40);licht('POINT',(q*math.cos(a),q*math.sin(a),1.2),3,KU[i][0],.1)
    for i in range(6):a=i*TAU/6+.9;q=4.6+(i%3)*1.1;dunkel((q*math.cos(a),q*math.sin(a),1.1+.5*(i%2)),.32+.12*(i%3),i+13)
    licht('POINT',(0,0,2.2),240,(.6,.35,1),.6);blick((1.0,-14.6,9.2),(0,.3,1.2),(0,-2.5,2),35);EXP=1.0
def planet(p,r,A,B,CC,hz,em,sc,at):
    m,t,b=mat('pl');tc=nd(t,'TexCoord');no=nd(t,'TexNoise',Scale=sc,Detail=12,Roughness=.6);t.links.new(tc.outputs['Object'],no.inputs['Vector']);cr=nd(t,'ValToRGB');t.links.new(no.outputs[0],cr.inputs[0]);E=cr.color_ramp.elements;E[0].position=.40;E[0].color=(*[x*.4 for x in A],1);E[1].position=.72;E[1].color=(*CC,1)
    for q,c in((.50,A),(.515,B),(.60,tuple(x*.6 for x in B))):e=E.new(q);e.color=(*c,1)
    t.links.new(cr.outputs[0],b.inputs['Base Color']);b.inputs['Roughness'].default_value=.5;bu=nd(t,'Bump',Strength=.35,Distance=.05);t.links.new(no.outputs[0],bu.inputs['Height']);t.links.new(bu.outputs[0],b.inputs['Normal'])
    n2=nd(t,'TexNoise',Scale=sc*9,Detail=2);t.links.new(tc.outputs['Object'],n2.inputs['Vector']);mr=nd(t,'MapRange');mr.inputs['From Min'].default_value=.71;mr.inputs['From Max'].default_value=.77;mr.inputs['To Max'].default_value=3;t.links.new(n2.outputs[0],mr.inputs[0]);b.inputs['Emission Color'].default_value=(*em,1);t.links.new(mr.outputs[0],b.inputs['Emission Strength'])
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128,ring_count=64,radius=r,location=p);o=bpy.context.object;o.data.materials.append(m);bpy.ops.object.shade_smooth();o.rotation_euler=(.4,.2,hz)
    # Wolken und Lufthülle
    w,t,b=mat('wo');tc=nd(t,'TexCoord');no=nd(t,'TexNoise',Scale=sc*1.4,Detail=10,Roughness=.62,Distortion=.7);t.links.new(tc.outputs['Object'],no.inputs['Vector']);mr=nd(t,'MapRange');mr.inputs['From Min'].default_value=.52;mr.inputs['From Max'].default_value=.72;mr.inputs['To Max'].default_value=.85;t.links.new(no.outputs[0],mr.inputs[0]);t.links.new(mr.outputs[0],b.inputs['Alpha']);b.inputs['Base Color'].default_value=(.9,.95,1,1)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96,ring_count=48,radius=r*1.012,location=p);o=bpy.context.object;o.data.materials.append(w);bpy.ops.object.shade_smooth()
    h_,t,b=mat('luft');lw=nd(t,'LayerWeight',Blend=.5);pw=nd(t,'Math',operation='POWER');t.links.new(lw.outputs['Facing'],pw.inputs[0]);pw.inputs[1].default_value=3.;e=nd(t,'Emission');e.inputs[0].default_value=(*at,1);ml_=nd(t,'Math',operation='MULTIPLY');t.links.new(pw.outputs[0],ml_.inputs[0]);ml_.inputs[1].default_value=.9;t.links.new(ml_.outputs[0],e.inputs[1]);tr=nd(t,'BsdfTransparent');ad=nd(t,'AddShader');t.links.new(e.outputs[0],ad.inputs[0]);t.links.new(tr.outputs[0],ad.inputs[1]);t.links.new(ad.outputs[0],t.nodes['Material Output'].inputs[0])
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96,ring_count=48,radius=r*1.025,location=p);o=bpy.context.object;o.data.materials.append(h_);bpy.ops.object.shade_smooth()
if SZ==6:
    weg('wasser');planet((-3.1,0,0),1.75,(.01,.07,.20),(.06,.16,.04),(.8,.85,.9),1.0,(1,.55,.15),1.5,(.15,.5,1));planet((3.1,.6,.2),1.55,(.16,.03,.30),(.05,.45,.32),(.85,.75,1),2.4,(.5,1,.8),1.15,(.35,1,.65))
    torus((-3.1,0,0),3.15,1.05,(.12,.45,1),190,.010,1.1,(.35,.15,0),haut=.035,st=.9);torus((3.1,.6,.2),3.0,1.0,(.12,.95,.50),190,.010,-1.1,(1.25,-.2,.35),haut=.035,st=.9)
    torus((0,.2,.1),.95,.24,VIO,80,.007,1.3,(0,math.pi/2,.1),haut=.22)
    for i,(p,s) in enumerate((((-.9,-1.6,1.9),.42),((1.2,-1.4,-1.7),.5),((-5.2,-1.2,-1.9),.36),((5.4,-.8,1.8),.34))):dunkel(p,s,i+21)
    flaeche((-9,-12,7),6500,(1,.88,.72),2,(0,0,0));flaeche((9,6,-3),1200,(.4,.3,1),4,(0,0,0));blick((0,-14.5,2.2),(0,0,-.05),(0,-1,0),40);EXP=.7
if SZ==7:
    weg('wasser');rr=random.Random(12);SY=[]
    for i in range(23):
        a=i*2.39996;q=1.7*math.sqrt(i+.4)*1.42;SY.append((Ve((q*math.cos(a),q*math.sin(a),rr.gauss(0,.55))),rr.uniform(.55,1.05),[ROT,BLAU,GOLD,(.08,.85,.42),(.95,.30,.62)][i%5]))
    for i,(p,s,c) in enumerate(SY):
        if i==14:continue
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=16,radius=.13*s,location=p);bpy.context.object.data.materials.append(glut('so',tuple(mix(x,1,.35) for x in c),7))
        torus(p,.92*s,.36*s,c,60,.006,1.1,(rr.gauss(0,.35),rr.gauss(0,.35),0),haut=.05,st=.9)
        for k in range(3):a=rr.uniform(0,TAU);bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=.035*s*(1+k*.4),location=p+Ve((math.cos(a),math.sin(a),0))*s*(1.05+.17*k));bpy.context.object.data.materials.append(pr('pp',Base_Color=(.4,.5,.7,1),Roughness=.5))
    nm=strom('netz',VIO,1.3,3)[0]
    for i,(p,s,c) in enumerate(SY):
        for j in sorted(range(len(SY)),key=lambda j:(SY[j][0]-p).length)[1:4]:
            if j<i or 14 in(i,j):continue
            d=SY[j][0]-p;buendel([p+d*u+Ve((0,0,math.sin(u*math.pi)*.45)) for u in np.linspace(.0,1,40)],lambda u:.04*math.sin(math.pi*u),nm,3,2,.006,24)
    dunkel(SY[14][0],.62,33)
    for i in range(5):dunkel(SY[14][0]+Ve((rr.gauss(0,.7),rr.gauss(0,.7),rr.gauss(0,.3))),.16,40+i)
    torus((0,0,0),6.2,1.9,(.42,.22,1),150,.007,1.2,haut=.012,st=.35);licht('POINT',(0,0,3),500,(.6,.5,1),1);blick((2.5,-16,10.5),(.2,-.6,-.3),(0,-3,0),35);EXP=.9

S.render.engine='CYCLES';C=S.cycles;C.device='CPU';C.samples=SPP;C.use_adaptive_sampling=True;C.adaptive_threshold=.05;C.use_denoising=True;C.denoiser='OPENIMAGEDENOISE';C.max_bounces=7;C.transmission_bounces=6;C.diffuse_bounces=1;C.glossy_bounces=3;C.transparent_max_bounces=12;C.caustics_refractive=False;C.caustics_reflective=False;C.sample_clamp_indirect=3;S.render.use_persistent_data=True
S.render.resolution_x=W;S.render.resolution_y=H;S.render.image_settings.file_format='PNG';S.view_settings.view_transform='AgX';S.view_settings.look='AgX - Medium High Contrast';S.view_settings.exposure=.8;S.render.threads_mode='FIXED';S.render.threads=TH
C.transparent_max_bounces=40;C.transmission_bounces=10;C.max_bounces=12;S.view_settings.exposure=EXP
import time;t0=time.time();S.render.filepath=os.path.abspath(f'{OUT}/s{SZ}.png');bpy.ops.render.render(write_still=True);print('BILD',SZ,round(time.time()-t0,1),flush=True)
