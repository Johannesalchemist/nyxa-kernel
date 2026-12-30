# HANDOFF handoffs/2026/12/2026-12-30_DREIFACHE_FLAMME_HOCHFORMAT_HANDOFF_V0.1.md | Status DRAFT | Review PENDING INDEPENDENT REVIEW | 2026-12-30 CET | Verantwortung Johannes Süß | erzeugt mit Claude Code, Modell hier nicht angegeben | Deutung, keine Messung
# Der Mensch mit der dreifachen Flamme. Aufruf: 0 bild0 bild1 schritt breite hoehe spp threads ziel [nah]
import os,sys
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)),'../v4'))
q_=open('v9.py').read();exec(q_[:q_.index('AN={1:0.')])
N=180;NAH=len(sys.argv)>10
# Körper: MakeHuman-Grundmodell (CC0), nur Haut und Augen
V=[];F_=[];gr='';AUG=[]
for l in open('../m/base.obj'):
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
# Drei Ströme um den Körper: gleiche Farben, gleiche Machart wie im Film
SM=[]
for i,c in enumerate((ROT,BLAU,GOLD)):
    m,vt,vg=strom('s%d'%i,c,1.0,4);P=[]
    for k in range(240):
        u=k/239;r=mix(1.75,1.32,ease(u/.6))*(1-.992*ease((u-.70)/.30));a=i*TAU/3+u*TAU*1.3;P.append((r*math.cos(a),r*math.sin(a),.03+5.25*u**1.04))
    vg.default_value=1.05;SM.append((buendel(P,lambda u:.045*(1-.6*u)*(1-ease((u-.8)/.2))+.009,m,7,8,.0058,190),vt,vg))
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
FL=[licht('POINT',HZ,26,c,.12) for c in((1,.25,.12),(.2,.55,1),(1,.62,.2))]
for l,(p_,e,c) in zip(range(3),(((-4.5,-5,6.5),260,(.35,.6,1)),((5,3,5.5),300,(1,.55,.75)),((-2,6,6),260,(.4,.5,1)))):
    o=licht('AREA',p_,e,c,3);o.rotation_euler=(Ve((0,0,2.4))-Ve(p_)).to_track_quat('-Z','Y').to_euler();FL.append(o)
def bild(fr):
    p=fr/N;w=TAU*p
    for o,vt,vg in SM:vt.default_value=-round(6)*p;o.rotation_euler=(0,0,w)
    U=np.linspace(0,1,nu);K=np.arange(nk)/nk*TAU
    for o,i,br,ho in FM:
        b0=i*TAU/3+w*2;H=(.72+.07*math.sin(w*9+i*2.1)+.045*math.sin(w*17+i*4))*ho;R_=.055+.125*np.sin(np.pi*U**.62)+.05*U**3;a=b0+U*1.7;fl=U**1.6*.085
        cx=HZ.x+np.cos(a)*R_+np.sin(w*14+i*1.9-U*4.6)*fl;cy=HZ.y+np.sin(a)*R_*.42+np.cos(w*12+i*2.3-U*4.1)*fl*.35;cz=HZ.z-.30+U*H+.02*(1-br)*3
        wi=.098*br*(np.sin(np.pi*np.minimum(1,U*.97+.03)**.50)**1.0)*(1-U)**.45*1.25
        X=cx[:,None]+wi[:,None]*np.cos(K)[None];Y=cy[:,None]+wi[:,None]*np.sin(K)[None]*.7;Z=np.repeat(cz[:,None],nk,1);o.data.vertices.foreach_set('co',np.stack([X,Y,Z],2).astype(np.float32).ravel());o.data.update()
    for o,f in zip(FO,FU):
        u=(f[0]+f[2]*3*p)%1;a=f[1]+w*2+u*2.4;r=.06+.20*u;o.location=HZ+Ve((math.cos(a)*r,math.sin(a)*r*.45,-.1+u*1.15));o.scale=(math.sin(math.pi*u),)*3
    for i in range(3):FL[i].data.energy=26*(1+.18*math.sin(w*9+i*2.1));a=i*TAU/3+w*2+.6;FL[i].location=HZ+Ve((math.cos(a)*.12,math.sin(a)*.1,.05))
    h[0][0].inputs['W'].default_value=.55*math.sin(w);h[1][0].inputs['W'].default_value=.9*math.cos(w);wv.inputs['Phase Offset'].default_value=-TAU*6*p
    a=-math.pi/2-w
    if NAH:blick((math.cos(a)*4.1,math.sin(a)*4.1,3.35),(0,0,2.95),HZ,46)
    else:blick((math.cos(a)*10.6,math.sin(a)*10.6,3.1),(0,0,2.52),HZ+Ve((math.cos(a)*.3,math.sin(a)*.3,0)),50)
z=q_[q_.index("S.render.engine='CYCLES'"):q_.index('import os,time')];exec(z);S.cycles.transparent_max_bounces=26
import time
import json as js_
for fr in js_.load(open('../../kf/liste.json'))[OUT[1]][F0::ST]:
    fn=os.path.abspath(f'../m/{OUT}/'+(f'q_{round(fr*4)}.png' if (fr*4)%1==0 else f'h_{round(fr*16)}.png'))
    if os.path.exists(fn):continue
    t0=time.time();bild(fr);S.render.filepath=fn;bpy.ops.render.render(write_still=True);print('BILD',fr,round(time.time()-t0,1),flush=True)
