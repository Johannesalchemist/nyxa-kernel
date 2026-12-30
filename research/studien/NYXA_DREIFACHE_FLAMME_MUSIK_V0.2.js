// NYXA, V0.2 (DRAFT). Verantwortung: Johannes Süß. Erzeugt mit Claude Code, 2026-12-30 CET. Übergabe: handoffs/2026/12/2026-12-30_DREIFACHE_FLAMME_KLANG_HANDOFF_V0.1.md
// Drei Stimmen, im Browser erzeugt. Jede gehört zu einem Strom: Tonhöhe gibt die Farbe, Sattheit des Klangs die Menge der Tropfen und die Kraft der Farbe.
window.Musik=function(){
const NAME=['C','Cis','D','Es','E','F','Fis','G','As','A','B','H'],EN=['C','C♯','D','E♭','E','F','F♯','G','A♭','A','B♭','B'];
const AKK=[[50,57,65],[46,58,62],[53,60,69],[48,55,64],[43,58,67],[50,57,69],[45,60,64],[45,57,61]],SCHLAG=.52;
const TAKT=[[0,0],[1,1],[2,2],[1,3],[2,4.5],[0,4],[1,5],[2,6],[1,7]];
const HUE=pc=>{const h=pc/12*6,x=[Math.abs(h-3)-1,2-Math.abs(h-2),2-Math.abs(h-4)].map(v=>Math.max(0,Math.min(1,v)));return x.map(v=>.30+.70*v)};
const FEST=[[1,.36,.25],[.42,.74,1],[1,.80,.25]];
let dichte=1,c,aus,hall,zeit,takt=0,timer=null,ev=[],an=false;const satt=[.7,.7,.7],ton=[null,null,null],pe=[0,0,0],farbe=FEST.map(f=>[...f]),ziel=[.7,.7,.7];
function bau(ctx){c=ctx;aus=c.createGain();aus.gain.value=0;const k=c.createDynamicsCompressor(),e=c.createGain();k.threshold.value=-16;k.ratio.value=8;k.attack.value=.006;e.gain.value=1.1;aus.connect(k).connect(e).connect(c.destination);
 const n=c.sampleRate*1.8|0,b=c.createBuffer(2,n,c.sampleRate);for(let q=0;q<2;q++){const d=b.getChannelData(q);for(let i=0;i<n;i++)d[i]=(Math.random()*2-1)*Math.pow(1-i/n,2.8)}
 hall=c.createConvolver();hall.buffer=b;const h=c.createGain();h.gain.value=.55;hall.connect(h).connect(aus)}
// Sattheit schwillt für jede Stimme in eigenem Takt an und ab: dünn heißt ein Oberton und leise, satt heißt viele und voll.
const S=(k,t)=>{const x=.5+.5*Math.sin(t*6.283/[27,19,34][k]+[1.2,3.4,5.1][k]);return dichte<.02?0:(.10+.90*x*x*(3-2*x))*dichte};
const hz=m=>220*Math.pow(2,(m-57)/12);
function klang(k,m,t,d,s){if(s<.01)return;const l=.35+.65*s;const g=c.createGain(),p=c.createStereoPanner?c.createStereoPanner():c.createGain();if(p.pan)p.pan.value=[-.5,0,.5][k];g.connect(p);p.connect(aus);p.connect(hall);
 // Ein Oszillator je Note: alle Obertöne stecken in einer Wellenform (Grundton ist die 2. Teilschwingung, darunter die Oktave)
 const im=new Float32Array(16);im[2]=k===0?.82:1;if(k===0){im[6]=-.09;im[10]=.033}for(let n=2;n<8;n++){const a=Math.max(0,s*1.25-(n-2)*.17)*.62/n;if(a>.01)im[2*n]+=a}if(s>.6)im[1]=(s-.6)*.6;
 const pk=l*[.34,.22,.17][k];g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(pk,t+(k===0?.09:.03));g.gain.exponentialRampToValueAtTime(.0008,t+d);g.gain.linearRampToValueAtTime(0,t+d+.04);
 const o=c.createOscillator();o.setPeriodicWave(c.createPeriodicWave(new Float32Array(16),im,{disableNormalization:true}));o.frequency.value=hz(m)/2;o.connect(g);o.start(t);o.stop(t+d+.05)}
function plan(){if(zeit<c.currentTime+.05)zeit=c.currentTime+.12;while(zeit<c.currentTime+2.5){const a=AKK[takt%AKK.length];for(const[k,s]of TAKT){const t=zeit+s*SCHLAG,l=S(k,t);const m=a[k]+(k===2&&s===6?12:0);klang(k,m,t,k===0?3.6:2.4,l);ev.push({k,m,t,l})}zeit+=8*SCHLAG;takt++}}
return{satt,farbe,dicht(x){dichte=x;if(c&&an)aus.gain.setTargetAtTime(x<.02?.0:.9,c.currentTime,1.2)},pe,get an(){return an},name(k,l){return ton[k]==null?'':(l==='de'?NAME:EN)[ton[k]%12]},
start(ctx){if(!c)bau(ctx);an=true;zeit=c.currentTime+.12;ev=[];aus.gain.cancelScheduledValues(c.currentTime);aus.gain.setTargetAtTime(.9,c.currentTime,.25);plan();timer=setInterval(plan,200)},
stop(){an=false;clearInterval(timer);aus?.gain.setTargetAtTime(0,c.currentTime,.12);ev=[];ton.fill(null);ziel.fill(.7)},
leise(x){if(c&&an)aus.gain.setTargetAtTime(x?.22:.9,c.currentTime,.3)},
tick(dt){if(an){const n=c.currentTime-(c.outputLatency||0);ev=ev.filter(e=>{if(e.t>n)return true;ton[e.k]=e.m;ziel[e.k]=e.l;pe[e.k]=Math.max(pe[e.k],e.l);return false})}
 for(let k=0;k<3;k++){pe[k]*=Math.exp(-dt*1.7);satt[k]+=(ziel[k]-satt[k])*Math.min(1,dt*1.6);const f=an&&ton[k]!=null?HUE(ton[k]%12):FEST[k],q=an?.35+.65*satt[k]:1,z=f.map(x=>.86+(x-.86)*q);for(let i=0;i<3;i++)farbe[k][i]+=(z[i]-farbe[k][i])*Math.min(1,dt*4)}}}};
