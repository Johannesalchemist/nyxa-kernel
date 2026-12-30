// NYXA, V0.3 (DRAFT). Verantwortung: Johannes Süß. Erzeugt mit Claude Code, 2026-12-30 CET. Übergabe: handoffs/2026/12/2026-12-30_DREIFACHE_FLAMME_OHNE_UND_MIT_FUNKEN_HANDOFF_V0.1.md
// Klang der Transmutation: Schichten folgen der Bildnummer f, deshalb bleibt er auch beim Vor- und Zurückziehen stimmig
function Klang(){
const kf=(x,...K)=>{for(let i=1;i<K.length;i++){const[a,u]=K[i-1],[b,v]=K[i];if(x<=b){const t=Math.max(0,Math.min(1,(x-a)/(b-a))),s=t*t*(3-2*t);return u+(v-u)*s}}return K[K.length-1][1]};
let c,aus,hall,S={},alt=0;
const ton=(hz,typ,ziel,a=1)=>{const o=c.createOscillator(),g=c.createGain();o.type=typ;o.frequency.value=hz;g.gain.value=a;o.connect(g).connect(ziel);o.start();return o};
// Stehende Klänge werden einmal berechnet und laufen als nahtlose Schleife (8 s): schont das Handy, sonst knackt es
const SR=22050,LS=8,schleife=(ziel,T)=>{const n=SR*LS,b=c.createBuffer(1,n,SR),d=b.getChannelData(0);T.forEach(([hz,a,ob=1,po=1],q)=>{const r=Math.round(hz*LS)/LS;for(let m=1;m<=ob;m+=po===2?2:1){const w=2*Math.PI*r*m/SR,k=a/Math.pow(m,po);let re=Math.sin(q*2.4+m),im=Math.cos(q*2.4+m);const cw=Math.cos(w),sw=Math.sin(w);for(let i=0;i<n;i++){d[i]+=k*re;const x=re*cw+im*sw;im=im*cw-re*sw;re=x}}});const o=c.createBufferSource();o.buffer=b;o.loop=true;o.connect(ziel);o.start()};
const schicht=(fr,h=.5)=>{const g=c.createGain(),f=c.createBiquadFilter(),s=c.createGain();g.gain.value=0;f.type='lowpass';f.frequency.value=fr;s.gain.value=h;f.connect(g);g.connect(aus);g.connect(s).connect(hall);return{g:g.gain,in:f,f:f.frequency}};
function bau(x){c=x;aus=c.createGain();aus.gain.value=0;const k=c.createDynamicsCompressor(),e=c.createGain();k.threshold.value=-16;k.ratio.value=8;k.attack.value=.006;e.gain.value=.9;aus.connect(k).connect(e).connect(c.destination);hall=c.createConvolver();const n=c.sampleRate*2.2|0,b=c.createBuffer(2,n,c.sampleRate);for(let q=0;q<2;q++){const d=b.getChannelData(q);for(let i=0;i<n;i++)d[i]=(Math.random()*2-1)*Math.pow(1-i/n,2.6)}hall.buffer=b;const hg=c.createGain();hg.gain.value=.5;hall.connect(hg).connect(aus);
 // Nigredo: tief und dumpf
 S.n=schicht(240,.25);schleife(S.n.in,[[73.4,.34,8],[73.7,.3,8],[36.7,1.0],[110,.22,5,2],[146.8,.28,5,2]]);
 // Torus: gleitender Ton, sinkt mit ihm
 S.t=schicht(1600,.6);S.to=[ton(587,'sine',S.t.in,.5),ton(587,'triangle',S.t.in,.16),ton(880,'sine',S.t.in,.2)];
 // Feuer
 S.v=schicht(900,.3);{const l=SR*6,u=SR/2,r=c.createBuffer(1,l,SR),d=r.getChannelData(0),x=new Float32Array(l+u);let y=0,z=0;for(let i=0;i<l+u;i++){y=y*.985+(Math.random()*2-1)*.09;z+=(y-z)*.25;x[i]=z*(.8+.2*Math.sin(i/SR*5.1)*Math.sin(i/SR*1.7))}for(let i=0;i<l;i++){const q=i<u?i/u:1;d[i]=x[i]*Math.sqrt(q)+(i<u?x[l+i]*Math.sqrt(1-q):0)}const o=c.createBufferSource();o.buffer=r;o.loop=true;o.connect(S.v.in);o.start()}
 // Albedo: klar und hell. Citrinitas und Rubedo: warmer Akkord
 S.a=schicht(5200,.9);schleife(S.a.in,[[587.3,.5],[587.9,.3],[880,.42],[880.6,.25],[1174.7,.26],[1175.3,.16],[1760,.08]]);
 S.c=schicht(1500,.6);schleife(S.c.in,[[146.8,.55,5,2],[147.1,.2,4],[220,.45,5,2],[293.7,.42,5,2],[294,.12,3],[370,.36,3,2],[440,.22,3,2]]);
 S.r=schicht(900,.6);schleife(S.r.in,[[73.4,.8,7,2],[73.6,.14,6],[110,.52,5,2],[146.8,.42,5,2],[147,.1,4],[185,.35,3,2],[220,.26,3,2]])}
const glocke=(t,h,a)=>{[[1,1],[2.01,.4],[2.76,.22],[5.4,.07]].forEach(([r,q])=>{const o=c.createOscillator(),g=c.createGain();o.frequency.value=h*r;g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(a*q,t+.03);g.gain.exponentialRampToValueAtTime(.0001,t+4.2/r);o.connect(g);g.connect(aus);g.connect(hall);o.start(t);o.stop(t+4.4)})};
const puls=(t,a)=>{for(const[d,q]of[[0,1],[.24,.62]]){const o=c.createOscillator(),g=c.createGain();o.frequency.setValueAtTime(170,t+d);o.frequency.exponentialRampToValueAtTime(42,t+d+.13);g.gain.setValueAtTime(0,t+d);g.gain.linearRampToValueAtTime(a*q,t+d+.03);g.gain.exponentialRampToValueAtTime(.0001,t+d+.34);o.connect(g).connect(aus);o.start(t+d);o.stop(t+d+.4)}};
let zuletzt=0;return{vor(x){if(!c)bau(x)},start(x,f0=0){if(!c)bau(x);aus.gain.cancelScheduledValues(x.currentTime);aus.gain.setTargetAtTime(.62,x.currentTime,.15);alt=f0;zuletzt=0},stop(){if(c)aus.gain.setTargetAtTime(0,c.currentTime,.35)},
bei(f,t=c.currentTime+.04){if(Math.abs(t-zuletzt)<.06)return;zuletzt=t;const z=(p,v,k=.12)=>p.setTargetAtTime(v,t,k);
 z(S.n.g,.34*kf(f,[0,0],[36,1],[110,.9],[180,.0]));z(S.n.f,kf(f,[0,700],[60,440],[180,200]));
 z(S.t.g,.17*kf(f,[56,0],[96,1],[180,.9],[204,0]));const h=kf(f,[60,.5],[98,1],[186,.25]);S.to.forEach((o,i)=>z(o.frequency,[587.3,587.3,880][i]*h,.08));
 z(S.v.g,1.0*kf(f,[96,0],[140,.8],[186,1],[250,.7],[286,0]));z(S.v.f,kf(f,[100,500],[186,1500],[286,400]));
 z(S.a.g,.13*kf(f,[120,0],[190,1],[214,1],[250,0]));z(S.c.g,.17*kf(f,[206,0],[244,1],[272,.8],[320,.35]));z(S.r.g,.26*kf(f,[246,0],[282,1],[320,.4]));
 const ueber=q=>alt<q&&f>=q;[[8,.5],[30,.55],[52,.6],[262,.6],[276,.75]].forEach(([q,a])=>ueber(q)&&puls(t,a));
 [[104,587.3,.10],[128,880,.10],[152,659.3,.10],[176,1174.7,.09],[214,739.9,.10],[284,293.7,.30],[285,440,.18],[287,587.3,.15]].forEach(([q,h,a])=>ueber(q)&&glocke(t,h,a));alt=f}}}
