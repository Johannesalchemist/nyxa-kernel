// NYXA, V0.1 (DRAFT). Verantwortung: Johannes Süß. Erzeugt mit Claude Code, 2026-12-29 CET. Übergabe: handoffs/2026/12/2026-12-29_FILM_WERKTISCH_WELTEN_HANDOFF_V0.1.md
// Klang der Transmutation: Schichten folgen der Bildnummer f, deshalb bleibt er auch beim Vor- und Zurückziehen stimmig
function Klang(){
const kf=(x,...K)=>{for(let i=1;i<K.length;i++){const[a,u]=K[i-1],[b,v]=K[i];if(x<=b){const t=Math.max(0,Math.min(1,(x-a)/(b-a))),s=t*t*(3-2*t);return u+(v-u)*s}}return K[K.length-1][1]};
let c,aus,hall,S={},alt=0;
const ton=(hz,typ,ziel,a=1,det=0)=>{const o=c.createOscillator(),g=c.createGain();o.type=typ;o.frequency.value=hz;o.detune.value=det;g.gain.value=a;o.connect(g).connect(ziel);o.start();return o};
const schicht=(fr,h=.5)=>{const g=c.createGain(),f=c.createBiquadFilter(),s=c.createGain();g.gain.value=0;f.type='lowpass';f.frequency.value=fr;s.gain.value=h;f.connect(g);g.connect(aus);g.connect(s).connect(hall);return{g:g.gain,in:f,f:f.frequency}};
function bau(x){c=x;aus=c.createGain();aus.gain.value=0;const k=c.createDynamicsCompressor();aus.connect(k).connect(c.destination);hall=c.createConvolver();const n=c.sampleRate*3.4|0,b=c.createBuffer(2,n,c.sampleRate);for(let q=0;q<2;q++){const d=b.getChannelData(q);for(let i=0;i<n;i++)d[i]=(Math.random()*2-1)*Math.pow(1-i/n,2.6)}hall.buffer=b;const hg=c.createGain();hg.gain.value=.5;hall.connect(hg).connect(aus);
 // Nigredo: tief, dumpf, leicht reibend
 S.n=schicht(240,.25);ton(73.4,'sawtooth',S.n.in,.5);ton(73.4,'sawtooth',S.n.in,.5,17);ton(77.8,'triangle',S.n.in,.35);ton(36.7,'sine',S.n.in,1.1);ton(146.8,'triangle',S.n.in,.25);
 // Torus: gleitender Ton, sinkt mit ihm
 S.t=schicht(1600,.6);S.to=[ton(587,'sine',S.t.in,.5),ton(587,'triangle',S.t.in,.22,9),ton(880,'sine',S.t.in,.2)];
 // Feuer
 S.v=schicht(900,.3);const l=c.sampleRate*4,r=c.createBuffer(1,l,c.sampleRate),d=r.getChannelData(0);let y=0;for(let i=0;i<l;i++){y=y*.985+(Math.random()*2-1)*.09;d[i]=y+(Math.random()<.00016?(Math.random()-.5)*1.4:0)}for(let i=0;i<4000;i++)d[l-4000+i]=d[l-4000+i]*(1-i/4000)+d[i]*(i/4000);const o=c.createBufferSource();o.buffer=r;o.loop=true;o.connect(S.v.in);o.start(0,.1);
 // Albedo: klar und hell. Citrinitas und Rubedo: warmer Akkord
 S.a=schicht(5200,.9);[587.3,880,1174.7,1760].forEach((h,i)=>{ton(h,'sine',S.a.in,[.5,.42,.3,.12][i]);ton(h,'sine',S.a.in,[.3,.25,.2,.1][i],6)});
 S.c=schicht(1500,.6);[146.8,220,293.7,370,440].forEach((h,i)=>{ton(h,'triangle',S.c.in,[.5,.42,.4,.36,.22][i]);ton(h,'sawtooth',S.c.in,.05,7)});
 S.r=schicht(900,.6);[73.4,110,146.8,185,220].forEach((h,i)=>{ton(h,'triangle',S.r.in,[.8,.5,.4,.34,.25][i],-4);ton(h,'sawtooth',S.r.in,.07,5)})}
const glocke=(t,h,a)=>{[[1,1],[2.01,.4],[2.76,.22],[5.4,.07]].forEach(([r,q])=>{const o=c.createOscillator(),g=c.createGain();o.frequency.value=h*r;g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(a*q,t+.012);g.gain.exponentialRampToValueAtTime(.0001,t+4.2/r);o.connect(g);g.connect(aus);g.connect(hall);o.start(t);o.stop(t+4.4)})};
const puls=(t,a)=>{for(const[d,q]of[[0,1],[.24,.62]]){const o=c.createOscillator(),g=c.createGain();o.frequency.setValueAtTime(170,t+d);o.frequency.exponentialRampToValueAtTime(42,t+d+.13);g.gain.setValueAtTime(0,t+d);g.gain.linearRampToValueAtTime(a*q,t+d+.014);g.gain.exponentialRampToValueAtTime(.0001,t+d+.34);o.connect(g).connect(aus);o.start(t+d);o.stop(t+d+.4)}};
return{start(x){if(!c)bau(x);aus.gain.setTargetAtTime(.62,x.currentTime,.15);alt=0},stop(){if(c)aus.gain.setTargetAtTime(0,c.currentTime,.35)},
bei(f,t=c.currentTime){const z=(p,v,k=.12)=>p.setTargetAtTime(v,t,k);
 z(S.n.g,.34*kf(f,[0,0],[36,1],[110,.9],[180,.0]));z(S.n.f,kf(f,[0,700],[60,440],[180,200]));
 z(S.t.g,.17*kf(f,[56,0],[96,1],[180,.9],[204,0]));const h=kf(f,[60,.5],[98,1],[186,.25]);S.to.forEach((o,i)=>z(o.frequency,[587.3,587.3,880][i]*h,.08));
 z(S.v.g,1.0*kf(f,[96,0],[140,.8],[186,1],[250,.7],[286,0]));z(S.v.f,kf(f,[100,500],[186,1500],[286,400]));
 z(S.a.g,.13*kf(f,[120,0],[190,1],[214,1],[250,0]));z(S.c.g,.17*kf(f,[206,0],[244,1],[272,.8],[320,.35]));z(S.r.g,.26*kf(f,[246,0],[282,1],[320,.4]));
 const ueber=q=>alt<q&&f>=q;[[8,.5],[30,.55],[52,.6],[262,.6],[276,.75]].forEach(([q,a])=>ueber(q)&&puls(t,a));
 [[104,587.3,.10],[128,880,.10],[152,659.3,.10],[176,1174.7,.09],[214,739.9,.10],[284,293.7,.30],[285,440,.18],[287,587.3,.15]].forEach(([q,h,a])=>ueber(q)&&glocke(t,h,a));alt=f}}}
