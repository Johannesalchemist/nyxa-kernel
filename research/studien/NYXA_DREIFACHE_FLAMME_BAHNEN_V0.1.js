// NYXA, V0.1 (DRAFT). Verantwortung: Johannes Süß. Erzeugt mit Claude Code, 2026-12-30 CET. Übergabe: handoffs/2026/12/2026-12-30_DREIFACHE_FLAMME_OHNE_UND_MIT_FUNKEN_HANDOFF_V0.1.md
// Nerven, Drüsen und Hormone, Zentren: Linien im Raum, live gezeichnet mit derselben Kamera wie die gerechneten Bilder.
// Gesundheit g: 0 = verkümmert und unterbrochen, 1 = im Fluss. zs: Höhe, über der schon verwandelt ist (Torus sinkt von oben)
function Bahnen(){
const cv=document.createElement('canvas'),gl=cv.getContext('webgl2',{premultipliedAlpha:true,alpha:true,antialias:true,preserveDrawingBuffer:true});if(!gl)return null;
let fertig=false,nL=0,nP=0,PV,PS=[],TR=[],V=[];const KZ=[2.02,2.24,2.56,2.95,3.40,3.80,4.13];
const KOPF=`#version 300 es
precision highp float;uniform vec3 uK;uniform mat3 uR;uniform float uF,uT,uG,uZ,uPx;uniform vec2 uV;uniform vec4 uE;
float ges(float z){return mix(uG,1.,smoothstep(uZ-.12,uZ+.18,z));}
vec4 pro(vec3 p){vec3 q=uR*(p-uK);return vec4(q.x*uF*16./9.,q.y*uF,0.,-q.z);}
float wert(float l){return l<.5?uE.x:l<1.5?uE.y:l<2.5?uE.z:uE.w;}`;
const VL=KOPF+`layout(location=0)in vec2 e;layout(location=1)in vec3 A;layout(location=2)in vec3 B;layout(location=3)in vec4 ur;layout(location=4)in vec4 c;layout(location=5)in vec4 m;layout(location=6)in float z0;
out vec4 fc;out float d,u,g;flat out vec4 fm;flat out float kern;void main(){float h=ges(z0>0.?z0:mix(A.z,B.z,e.x));vec3 a=A,b=B;if(z0>0.){vec3 C=vec3(0.,-.07,z0);float k=mix(.3,1.,h);a=C+(a-C)*k;b=C+(b-C)*k;}
vec4 pa=pro(a),pb=pro(b);vec2 sa=pa.xy/pa.w*uV*.5,sb=pb.xy/pb.w*uV*.5,t=sb-sa;t=length(t)>1e-4?normalize(t):vec2(1.,0.);vec2 n=vec2(-t.y,t.x);float px=uF*uV.y*.5/pa.w,r=max(mix(ur.z,ur.w,e.x)*px*mix(.6,1.,h),.55*uPx),w=r*2.6+1.2*uPx;kern=r/w;
vec2 s=mix(sa,sb,e.x)+n*e.y*w;gl_Position=vec4(s/uV*2.,0.,1.);d=e.y;u=mix(ur.x,ur.y,e.x);g=h;fc=c;fm=m;}`;
const FL=KOPF+`in vec4 fc;in float d,u,g;flat in vec4 fm;flat in float kern;out vec4 o;float ha(float x){return fract(sin(x*91.7)*4375.5);}
void main(){float W=wert(fm.x);if(W<.01)discard;float a=abs(d),k=1.-smoothstep(kern*.7,kern*1.25,a),gl=exp(-a*a*5.)*(1.-a);
float v=mix(.35,1.,g),p=pow(.5+.5*sin(6.2832*(u*fm.y-uT*fm.w*v)+fm.z),11.);
// gestört: Lücken in der Bahn, der Impuls stockt
float l=smoothstep(.30,.55,ha(floor(u*7.+fm.z*3.)+floor(fm.z*17.)));float s=mix(l*.75+.12,1.,g);p*=mix(l*step(.45,ha(floor(uT*3.+fm.z*9.)))*.7,1.,g);
float rest=1.;if(fm.x>2.5&&fm.x<3.5){rest=fc.a>1.5?mix(1.-smoothstep(.28,.46,u),1.,g):mix(.75+.5*sin(uT*17.+u*9.),1.,g);}
vec3 kalt=vec3(.20,.27,.36),f=mix(mix(kalt,fc.rgb,.28),fc.rgb,g);float hell=(.34+.10*g)*s;
vec3 x=f*(k*hell+gl*hell*.35)+mix(f,vec3(1.),.4)*(k*p*.85+gl*p*.42)*(fm.x>2.5?1.:min(1.,fc.a));x*=rest*W*(fm.x>2.5?1.:mix(.5,1.,g));o=vec4(x,0.);}`;
const VP=KOPF+`layout(location=0)in vec2 e;layout(location=1)in vec4 P;layout(location=2)in vec4 c;layout(location=3)in vec2 m;out vec2 q;out vec4 fc;flat out float g,W;
void main(){float h=ges(P.z);W=wert(m.x);vec4 p=pro(P.xyz);float px=uF*uV.y*.5/p.w,s=P.w*px*(m.y>.5?mix(1.15,1.,h):mix(.55,1.,h));s=max(s,1.2*uPx)*2.6;q=e*2.6;gl_Position=vec4((p.xy/p.w*uV*.5+e*s)/uV*2.,0.,1.);fc=c;
if(m.y>.5)fc=mix(vec4(1.,.16,.03,1.5*(.65+.35*sin(uT*15.)*sin(uT*6.3))),c,h);else fc=mix(vec4(mix(vec3(.25,.27,.30),c.rgb,.3),c.a*.32),c,h);fc.a*=1.+.12*sin(uT*2.1+P.z*7.);g=h;}`;
const FP=KOPF+`in vec2 q;in vec4 fc;flat in float g,W;out vec4 o;void main(){float r=length(q);if(r>2.6||W<.01)discard;float k=1.-smoothstep(.75,1.05,r),a=exp(-r*r*.75)*(1.-r/2.6);o=vec4((fc.rgb*(k*.62+a*.5)+vec3(1.)*exp(-r*r*5.)*.22)*fc.a*W,0.);}`;
const prog=(v,f)=>{const p=gl.createProgram();for(const[t,s]of[[gl.VERTEX_SHADER,v],[gl.FRAGMENT_SHADER,f]]){const o=gl.createShader(t);gl.shaderSource(o,s);gl.compileShader(o);if(!gl.getShaderParameter(o,gl.COMPILE_STATUS))throw new Error(gl.getShaderInfoLog(o));gl.attachShader(p,o)}gl.linkProgram(p);const u={};for(const n of['uK','uR','uF','uT','uG','uZ','uPx','uV','uE'])u[n]=gl.getUniformLocation(p,n);return{p,u}};
let P1,P2,A1,A2,B2,tropfen;
const kurve=(P,n=18)=>{const o=[];for(let i=0;i<P.length-1;i++){const[a,b,c,d]=[-1,0,1,2].map(q=>P[Math.max(0,Math.min(P.length-1,i+q))]);for(let k=0;k<n;k++){const t=k/n;o.push([0,1,2].map(j=>.5*(2*b[j]+(-a[j]+c[j])*t+(2*a[j]-5*b[j]+4*c[j]-d[j])*t*t+(-a[j]+3*b[j]-3*c[j]+d[j])*t**3)))}}o.push(P[P.length-1]);return o};
function puffer(liste,plan){const b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,liste,gl.DYNAMIC_DRAW);const st=plan.reduce((a,x)=>a+x,0)*4;let o=0;plan.forEach((n,i)=>{gl.enableVertexAttribArray(i+1);gl.vertexAttribPointer(i+1,n,gl.FLOAT,false,st,o);gl.vertexAttribDivisor(i+1,1);o+=n*4});return b}
function eck(){const b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);return b}
async function lade(){const r=await fetch('bahnen.json');if(!r.ok)return;const D=await r.json(),L=[],LG={n:0,d:1,z:2};
 const linie=(P,R,l,c,al,wh,ph,v,z0)=>{const N=P.length;for(let i=0;i<N-1;i++)L.push(...P[i],...P[i+1],i/(N-1),(i+1)/(N-1),R[i],R[i+1],...c,al,l,wh,ph,v,z0)};
 const ph={};D.p.forEach(([g,m,P,R],i)=>{if(!D.m[m])return;const[c,,wh]=D.m[m],bl=g==='z'&&R[0]===.0042;ph[m]??=(Object.keys(ph).length*2.4)%6.28;const z0=bl?KZ.reduce((a,z)=>Math.abs(z-P[0][2])<Math.abs(a-P[0][2])?z:a):0;const hirn=g==='n'&&R[0]<.0036&&P[0][2]>3.65;linie(P,R,LG[g],hirn?c.map(x=>x*.34):c,hirn?.3:1,wh,ph[m]+(g==='n'?i*.37:0),g==='n'?1.1:g==='d'?.45:.6,z0)});
 // Rückkopplung: Hirnanhangdrüse ruft die Drüsen (gold, eine Seite), ihre Hormone melden zurück ans Gehirn (violett, andere Seite)
 const h=D.hi,hy=[h[0],h[1]-.05,h[2]-.075];[[[.07,-.075,3.40],.20],[[.155,.03,2.57],.44],[[.10,-.09,2.06],.52]].forEach(([z,b],i)=>{const s=(x,q)=>[q*x[0],x[1],x[2]],mz=(hy[2]+z[2])/2;
  const ab=kurve([hy,[.10+b*.25,-.16,hy[2]-.14],[b,-.22,mz],[z[0]+.08,-.14,z[2]+.12],z]),auf=kurve([s(z,-1),[-z[0]-.08,-.14,z[2]+.12],[-b,-.22,mz],[-.10-b*.25,-.12,hy[2]-.02],[-.03,h[1],h[2]+.05]]);
  linie(ab,ab.map(()=>.008),3,[1,.62,.14],1,2.5,i*1.3,.55,0);linie(auf,auf.map(()=>.008),3,[.62,.34,1],2,2.5,i*1.7,.55,0)});
 V=D.v;P1=prog(VL,FL);P2=prog(VP,FP);
 A1=gl.createVertexArray();gl.bindVertexArray(A1);eck();gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([0,-1,0,1,1,-1,1,1]),gl.STATIC_DRAW);gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,2,gl.FLOAT,false,0,0);puffer(new Float32Array(L),[3,3,4,4,4,1]);nL=L.length/19;
 PS=[];D.d.forEach(([g,p,s,c,k])=>PS.push(...p,Math.max(.018,(s[0]+s[2])/2*(g==='z'?1.25:1)),...c,g==='z'?1:.8,LG[g],g==='d'&&Math.abs(p[2]-2.56)<.03&&Math.abs(p[0])>.1?1:0));
 // Bauchspeicheldrüse
 for(let i=0;i<9;i++){const t=i/8;PS.push(-.13+.30*t,-.08+.05*t,2.47+.10*t,.040-.022*t,1,.36,.03,.42,1,0)}
 nP=PS.length/10;let q=1;const zf=()=>(q=q*16807%2147483647)/2147483647;for(let i=0;i<120;i++)TR.push({q:V[Math.min(V.length-1,zf()**1.3*V.length|0)],a:zf(),k:.05+.05*zf(),r:.009+.007*zf(),i:zf(),x:(zf()-.5)*.03});
 tropfen=new Float32Array(PS.length+TR.length*10);tropfen.set(PS);
 A2=gl.createVertexArray();gl.bindVertexArray(A2);eck();gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,-1,1,1,-1,1,1]),gl.STATIC_DRAW);gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,2,gl.FLOAT,false,0,0);B2=puffer(tropfen,[4,4,2]);gl.bindVertexArray(null);fertig=true}
lade().catch(e=>console.warn('Bahnen',e.message));
const norm=a=>{const l=Math.hypot(...a);return a.map(x=>x/l)},kreuz=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
return{cv,get da(){return fertig},groesse(w,h){if(cv.width!==w||cv.height!==h){cv.width=w;cv.height=h}},leer(){gl.viewport(0,0,cv.width,cv.height);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT)},
// x,y,b,h: Bildrechteck in Gerätepunkten; w: Drehung (Bildnummer); nah: Herzkamera; E: Stärke [Nerven, Drüsen, Zentren, Rückkopplung]
male(x,y,b,h,w,nah,E,g,zs,t,px){if(!fertig||Math.max(...E)<.01)return;const a=-Math.PI/2-w/180*2*Math.PI,r=nah?4.1:10.6,K=[Math.cos(a)*r,Math.sin(a)*r,nah?3.35:3.1],Z=[0,0,nah?2.95:2.52],f=norm(Z.map((v,i)=>v-K[i])),s=norm(kreuz(f,[0,0,1])),o=kreuz(s,f);
 const R=new Float32Array([s[0],o[0],-f[0],s[1],o[1],-f[1],s[2],o[2],-f[2]]);gl.viewport(x,cv.height-y-h,b,h);gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE);
 TR.forEach((q,i)=>{const n=nP*10+i*10,k=(q.a+t*q.k)%1,j=k*(q.q.length-1),m=Math.min(q.q.length-2,j|0),d=j-m,A=q.q[m],B=q.q[m+1],z=A[2]+(B[2]-A[2])*d,ge=z>zs?1:g;tropfen.set([A[0]+(B[0]-A[0])*d+q.x,A[1]+(B[1]-A[1])*d,z,q.r,1,.60,.16,(q.i<.25+.75*ge?1.2:0)*Math.min(1,k*12,(1-k)*12),1,0],n)});
 for(const[p,A]of[[P1,A1],[P2,A2]]){gl.useProgram(p.p);const u=p.u;gl.uniform3fv(u.uK,K);gl.uniformMatrix3fv(u.uR,false,R);gl.uniform1f(u.uF,(nah?46:50)/18);gl.uniform1f(u.uT,t);gl.uniform1f(u.uG,g);gl.uniform1f(u.uZ,zs);gl.uniform1f(u.uPx,px);gl.uniform2f(u.uV,b,h);gl.uniform4fv(u.uE,E);gl.bindVertexArray(A);
  if(p===P2){gl.bindBuffer(gl.ARRAY_BUFFER,B2);gl.bufferSubData(gl.ARRAY_BUFFER,0,tropfen);gl.drawArraysInstanced(gl.TRIANGLE_STRIP,0,4,tropfen.length/10)}else gl.drawArraysInstanced(gl.TRIANGLE_STRIP,0,4,nL)}gl.bindVertexArray(null)}}}
