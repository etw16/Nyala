/* Filmregie. Rechnet für jedes Einzelbild aus, welche Ebene wo und wie hell liegt. Gezeichnet wird das im Browser auf einer Leinwand,
   in der App von Android (Filmbau.java). Beide bekommen dieselbe Liste. Texte kommen fertig herein und werden nur als Text gesetzt */
(()=>{'use strict';
const W=1080,H=1920,FPS=24,WARM='#F4E7CC',ZWEIT='#D5CBB7',X0=92,BREIT=888,OBEN=1024,UNTEN=1590,RAND=240,HOCH=H+2*RAND,LM=655,CLAIM=[940,1035];
/* RAND: So weit geht das Foto oben und unten über das Filmformat hinaus. Die Videodatei zeigt davon nichts, auf langen Displays füllt es den Schirm.
   LM: Mitte des Logos im Schlussbild. CLAIM: Grundlinien der beiden Zeilen, beide liegen im Lichtkegel */
const glatt=t=>{t=Math.min(1,Math.max(0,t));return t*t*(3-2*t);};
const lw=(w,h)=>{const c=document.createElement('canvas');c.width=Math.max(1,Math.ceil(w));c.height=Math.max(1,Math.ceil(h));return c;};
const M=px=>`700 ${px}px Montserrat,"Noto Sans",sans-serif`,HK=px=>`400 ${px}px Hanken,"Noto Sans",sans-serif`;
/* Rolle: Schrift, Größe, kleinste Größe, Zeilenabstand, Abstand davor, höchstens so viele Zeilen */
const SCH=(g,n)=>px=>`${g} ${px}px ${n},"Noto Sans",sans-serif`,M8=SCH(800,'Montserrat'),H5=SCH(500,'Hanken'),H6=SCH(600,'Hanken');
const R={riese:[M,158,98,.98,2,1],zahl:[M,124,90,1.06,18,1],wert:[M,98,75,1.08,34,1],gross:[M,100,75,1.1,14,2],haupt:[M,85,60,1.2,24,3],kopf:[M,72,60,1.18,14,2],text:[HK,62,56,1.2,22,3],klein:[HK,60,54,1.2,14,2],zitat:[M,62,60,1.26,0,5],name:[HK,48,48,1.2,34,2],
  /* Gemeinsam für Auftakt- und Erinnerungsfilm: Der Inhalt des Menschen ist groß, die Einleitung leise. Letzter Wert: Farbe */
  introHero:[M8,125,94,1.05,0,2],introSub:[H5,68,58,1.23,26,3],chapter:[H5,56,52,1.22,0,2,ZWEIT],goalTime:[H5,60,54,1.2,12,2,ZWEIT],goalHero:[M,96,68,1.12,38,4],action:[H6,82,62,1.16,19,2],actionLang:[H6,62,52,1.16,19,5],actionMore:[HK,53,48,1.22,28,2,ZWEIT],shortQuote:[H5,82,68,1.22,0,5],signature:[HK,53,48,1.22,40,2,ZWEIT],dataValue:[M,96,75,1.08,34,1],dataLabel:[H6,68,54,1.2,12,2],meta:[HK,53,48,1.22,14,2,ZWEIT]};
/* Passt ein Text in seiner neuen Rolle nicht, gilt der bisherige Satz, bevor Inhalt wegfällt */
const VORHER={introHero:'gross',introSub:'text',chapter:'kopf',goalTime:'klein',goalHero:'haupt',action:'klein',actionMore:'name',shortQuote:'zitat',signature:'name',dataValue:'wert',dataLabel:'klein',meta:'name'},START={introHero:1050,goalHero:1000,action:1010,dataValue:1010},FREI=860;
const seg=t=>window.Intl?.Segmenter?[...new Intl.Segmenter(undefined,{granularity:'grapheme'}).segment(t)].map(x=>x.segment):[...t];
const ctx0=lw(8,8).getContext('2d');
const breite=(t,f)=>{ctx0.font=f;return ctx0.measureText(t).width;};
/* Zeilen nur zwischen Wörtern. Ein Wort, das allein zu breit ist, darf an einer Zeichengrenze brechen, aber nur wenn es sein muss */
/* Wörter, die zum nächsten gehören: Artikel, Präpositionen, Bindewörter der fünf Sprachen */
let fein=false;const KLEB=/(^|[\s«„“"])(für|der|die|das|den|dem|des|ein|eine|einen|im|in|am|an|um|zu|zum|zur|mit|von|und|ohne|the|a|to|of|for|on|my|with|and|la|le|les|un|une|de|à|au|et|mes|c’est|pour|el|los|las|una|en|con|y|mis|por|il|lo|gli|i|di|da|al|e|per|miei|è)$/i;
function zeilen(t,f,max,hart){if(t.includes('\n')){const l=t.split('\n').map(x=>zeilen(x,f,max,hart));return l.some(x=>!x)?null:l.flat();}const z=[];let a='';t=t.replace(/(\d) (?=\S{1,3}(\s|$))/g,'$1\u00a0');
  for(const w of t.split(' ')){const p=a?a+' '+w:w;if(breite(p,f)<=max){a=p;continue;}if(a)z.push(a);a=w;
    if(breite(w,f)>max){if(!hart)return null;a='';for(const g of seg(w)){if(breite(a+g,f)>max){z.push(a);a='';}a+=g;}}}
  if(a)z.push(a);
  /* Zwei Zeilen werden ausgeglichen, damit kein Wort allein steht */
  if(z.length===2&&!hart){const l=t.split(' ');let best=null;for(let i=1;i<l.length;i++){const p=l.slice(0,i).join(' '),q=l.slice(i).join(' '),m=Math.max(breite(p,f),breite(q,f)),k=m+(fein&&KLEB.test(p)?200:0);if(m<=max&&(!best||k<best[0]))best=[k,p,q];}if(best)return best.slice(1);}
  return z;}
/* Mehr als zwei Zeilen gleichmäßig verteilen, damit am Ende kein Wort allein steht */
function ruhig(t,f,z){if(z.length<3||t.includes('\n'))return z;let l=0,o=BREIT;while(o-l>4){const m=(l+o)/2,q=zeilen(t,f(1),m,false);if(q&&q.length===z.length)o=m;else l=m;}return zeilen(t,f(1),o,false);}
/* Setzt einen Text in seiner Rolle. null heißt: passt auch in der kleinsten lesbaren Größe nicht */
function satz(t,rolle,ab){const alt=VORHER[rolle],s=alt?satzNeu(t,rolle,ab):satzAlt(t,rolle);return s||(alt?satzAlt(t,alt):null);}
/* fein: Im Auftakt endet eine Zeile möglichst nicht auf einem kurzen Wort wie „für“ oder „la“ */
function satzNeu(t,rolle,ab){fein=true;try{return satzFein(t,rolle,ab);}finally{fein=false;}}
function satzFein(t,rolle,ab){const [f,g,k,,,n]=R[rolle],los=ab||g,alle=[];if(rolle==='introHero')t=t.replace(/(\d) /g,'$1\u00a0');
  for(let px=los;px>=k;px--){const z=zeilen(t,f(px),BREIT,false);if(z&&z.length<=n)alle.push({z,px});}
  if(!alle.length)return null;
  /* Die Dauer bleibt möglichst in einer Zeile. Ein Zitat nutzt höchstens so viele Zeilen wie nötig, zwei sind immer recht */
  const min=alle.at(-1).z.length,wahl=rolle==='introHero'?alle.find(x=>x.z.length===min):rolle==='shortQuote'?alle.find(x=>x.z.length<=Math.max(2,min)):rolle==='goalHero'&&alle.find(x=>x.z.length===1&&x.px>=.88*g)||alle[0];
  return {z:ruhig(t,()=>f(wahl.px),wahl.z),px:wahl.px,rolle};}
/* Zeilenhöhe und Abstand eines gesetzten Teils */
const regel=(p,s)=>[R[s?.rolle||VORHER[p.r]||p.r],p.vor??R[p.r][4]];
/* Vorhaben, Zahlen und ihre Bezeichnungen stehen in einer Szene je in derselben Größe. Wird es eng, werden sie gemeinsam kleiner */
function gemeinsam(teile){const G=new Map(),von=r=>teile.filter(p=>p.r===r),setze=()=>{for(const [r,px] of G)for(const p of von(r))p.satz=satzNeu(p.t,r,px);},
    hoch=()=>teile.reduce((h,p,i)=>{const s=p.satz||satz(p.t,p.r),[x,vor]=regel(p,s);return h+(i?vor:0)+(s?s.z.length*s.px*x[3]:0);},0);
  for(const r of ['action','dataValue','dataLabel']){const v=von(r),[,g,k]=R[r];if(!v.length)continue;let px=g;while(px>=k&&!v.every(p=>satzNeu(p.t,r,px)?.px===px))px--;if(px>=k){G.set(r,px);continue;}
    /* Lange Vorhaben aus früheren Fassungen: mehr Zeilen, alle in derselben Größe. Getrennt wird ein Wort nur, wenn es allein zu breit ist */
    if(r==='action'){const [f,g,k,,,n]=R.actionLang,los=hart=>{for(let px=g;px>=k;px-=2){const l=v.map(p=>zeilen(p.t,f(px),BREIT,hart));if(l.every(z=>z&&z.length<=n))return l.map(z=>({z,px,rolle:'actionLang'}));}};(los(false)||los(true)||[]).forEach((x,i)=>v[i].satz=x);if(v.every(p=>p.satz))continue;}
    /* Bisheriger Satz, auch der für alle gleich groß */
    const a=VORHER[r],q=Math.min(...v.map(p=>satzAlt(p.t,a)?.px||R[a][2]));for(const p of v){const z=zeilen(p.t,R[a][0](q),BREIT,false);p.satz=z&&z.length<=R[a][5]?{z,px:q}:satzAlt(p.t,a);}}
  setze();while(G.size&&hoch()>UNTEN-FREI&&[...G].some(([r,px])=>px>R[r][2])){for(const [r,px] of G)G.set(r,Math.max(R[r][2],px-1));setze();}}
/* Teilt alle Vorhaben auf Szenen auf: möglichst gleichmäßig zwei oder drei, bei langen Texten weniger. Jede Szene passt in voller Schriftgröße auf ihren Platz */
function gruppen(l,kopf){const mass=q=>{const t=[{t:kopf,r:'chapter'},...q.map(t=>({t,r:'action'}))];gemeinsam(t);let h=0,n=0;for(const [i,p] of t.entries()){const s=p.satz||satz(p.t,p.r);if(!s)return null;const [x,vor]=regel(p,s);h+=(i?vor:0)+s.z.length*s.px*x[3];if(i)n+=s.z.length;}return {h,n};},
    teil=q=>{const m=mass(q);return q.length>1&&(!m||m.h>UNTEN-FREI)?[...teil(q.slice(0,Math.ceil(q.length/2))),...teil(q.slice(Math.ceil(q.length/2)))]:[{l:q,n:m?.n||q.length}];};
  const k=Math.ceil(l.length/3),r=[];let i=0;for(let j=0;j<k;j++){const n=Math.ceil((l.length-i)/(k-j));r.push(...teil(l.slice(i,i+n)));i+=n;}return r;}
function satzAlt(t,rolle){const [f,g,k,,,n]=R[rolle];
  /* Beim Zitat lieber zwei Punkt kleiner als eine Zeile mehr */
  if(rolle==='zitat'){const l=[g,k].map(px=>({z:zeilen(t,f(px),BREIT,false),px})).filter(x=>x.z);return l.length?l.reduce((a,b)=>b.z.length<a.z.length?b:a):null;}
  for(let px=g;px>=k;px-=2){const z=zeilen(t,f(px),BREIT,false);if(z&&z.length<=n)return {z,px};}
  const z=zeilen(t,f(k),BREIT,true);return z&&z.length<=n?{z,px:k}:null;}
/* Kann die Schrift jedes Zeichen zeigen? Verglichen wird mit dem Bild eines Zeichens, das es sicher nicht gibt */
const probe=new Map();
function malbar(t){const c=lw(64,64),x=c.getContext('2d',{willReadFrequently:true}),bild=g=>{x.clearRect(0,0,64,64);x.font=HK(40);x.fillStyle='#fff';x.fillText(g,6,46);const d=x.getImageData(0,0,64,64).data;let h=0;for(let i=3;i<d.length;i+=4)h=(h*31+d[i])|0;return h;};
  const leer=bild('\u{10FFFE}'),nix=(x.clearRect(0,0,64,64),0);for(const g of new Set(seg(t))){if(/^[\s\u0020-\u024f\u2010-\u2027€]+$/.test(g))continue;if(!probe.has(g))probe.set(g,bild(g)!==leer&&bild(g)!==nix);if(!probe.get(g))return false;}return true;}
const rtl=t=>/^[^A-Za-z\u00c0-\u024f\u0370-\u05ff]*[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufeff]/.test(t);
const bildLaden=async q=>{const m=new Image();m.src=q;await m.decode();return m;};

/* ---------- Ebenen ---------- */
/* Ein Foto des Ortes im festen Ausschnitt. Der Textbereich ist von Anfang an gleichmäßig ruhiger, das ändert sich im Film nicht */
/* Wo das Foto selbst zu Ende ist, läuft es weich in den dunklen Grund aus */
const saum=(x,h)=>{const l=Math.max(0,(HOCH-h)/2);if(!l)return;for(const u of [0,1]){const g=x.createLinearGradient(0,u?HOCH-l:l,0,u?HOCH-l-120:l+120);g.addColorStop(0,'rgba(6,10,11,1)');g.addColorStop(1,'rgba(6,10,11,0)');x.fillStyle=g;x.fillRect(0,u?HOCH-l-120:0,W,l+120);}};
function ort(m,fokus,band){const c=lw(W,HOCH),x=c.getContext('2d'),s=Math.max(W/m.naturalWidth,H/m.naturalHeight),[fx,fy]=fokus.split(' ').map(v=>parseFloat(v)/100),w=m.naturalWidth*s,h=m.naturalHeight*s;
  x.imageSmoothingQuality='high';x.fillStyle='#060a0b';x.fillRect(0,0,W,HOCH);x.drawImage(m,(W-w)*fx,RAND+(H-h)*fy,w,h);saum(x,h);const g=x.createLinearGradient(0,RAND,0,RAND+H);for(const [p,a] of [[0,.38],[.1,.3],[.17,.16],[.36,.16],[.425,.21],[.475,.3],[.575,.49],[.675,.67],[.725,.74],[.78,.77],[1,.74]])g.addColorStop(p,`rgba(9,13,14,${a})`);x.fillStyle=g;x.fillRect(0,0,W,HOCH);
  if(band){const v=x.createLinearGradient(0,RAND+640,0,RAND+1260);for(const [p,a] of [[0,0],[.22,.45],[.42,1],[.66,1],[1,0]])v.addColorStop(p,`rgba(9,13,14,${(a*band).toFixed(3)})`);x.fillStyle=v;x.fillRect(0,RAND+640,W,620);}return c;}
/* Das Original-Logo in seinen Teilen: Buchstaben, Lampenkörper, Lichtkegel. Alle in der Größe des Schlussbilds */
function logo(){const E=1000,f='800 '+E+'px NyalaLogo',b=l=>breite(l,f)/E,n=b('N'),y=b('Y'),l=b('L'),a=b('A'),lx=n+y-.02,ges=lx+.742+.06+l+a,fs=515/ges,ue=6,c=lw(515+2*ue+8,fs*.7+2*ue),x=c.getContext('2d');
  x.font=`800 ${fs}px NyalaLogo`;x.fillStyle=WARM;x.textBaseline='alphabetic';let p=0;for(const [z,q] of [['N',0],['Y',n],['L',lx+.802],['A',lx+.802+l]])x.fillText(z,ue+q*fs,ue+.7*fs);
  const s=.7*fs/100,teil=(pfad,fuell)=>{const c=lw(106*s+4,100*s+4),x=c.getContext('2d');x.translate(2,2);x.scale(s,s);x.fillStyle=fuell(x);x.fill(new Path2D(pfad));return c;},K='M46 0H60V9C70 12 76 20 77 31H29C30 20 36 12 46 9Z';
  return {wort:c,ue,fs,lx:lx*fs,s,hoch:.7*fs,korbA:teil(K,()=>'#5E5B52'),korbB:teil(K,()=>WARM),kegel:teil('M28 38H78L106 100H0Z',x=>{const g=x.createLinearGradient(0,38,0,100);g.addColorStop(0,WARM);g.addColorStop(1,'rgba(244,231,204,.42)');return g;})};}
/* Weicher Lichtfächer unter der Lampe: 700 tief, Rand 33 weich. Er beginnt so schmal wie die Öffnung. Wie weit er sich öffnet, richtet sich nach den Buchstaben des Claims:
   Auf der Höhe jeder Zeile reicht der Kegel auf beiden Seiten mindestens 36 über den äußersten hinaus, nie weniger als 1050 je Seite am Ende. Er darf über das Bild hinausgehen */
const FH=790,OEFF=28;
function oeffnung(claim,px){if(!claim)return 1050;const x=ctx0,s=.7*(515/(()=>{const E=1000,f='800 '+E+'px NyalaLogo',b=l=>breite(l,f)/E;return b('N')+b('Y')-.02+.742+.06+b('L')+b('A');})())/100,oben0=LM-50*s+38*s-20;let w=1050;
  claim.forEach((t,i)=>{x.font=M(px);const m=x.measureText(t),b=m.width/2,h=Math.max(b,Math.abs(m.actualBoundingBoxRight-b),Math.abs(m.actualBoundingBoxLeft+b))+36+6,y=CLAIM[i]-m.actualBoundingBoxAscent-oben0-20;w=Math.max(w,OEFF+(h-OEFF)*700/y);});return Math.ceil(w);}
function faecher(st,w=1050){const FW=2*(w+50),c=lw(FW,FH),x=c.getContext('2d'),o=lw(FW,FH),y=o.getContext('2d'),g=y.createLinearGradient(0,20,0,720);for(const [p,a] of [[0,.29],[.18,.23],[.45,.17],[.66,.1],[.85,.03],[1,0]])g.addColorStop(p,`rgba(244,231,204,${a*st})`);
  y.fillStyle=g;y.beginPath();y.moveTo(FW/2-OEFF,20);y.lineTo(FW/2+OEFF,20);y.lineTo(FW/2+w,720);y.lineTo(FW/2-w,720);y.fill();x.filter='blur(16.5px)';x.drawImage(o,0,0);x.filter='none';return c;}
/* Beide Zeilen des Claims gleich groß. Passt eine Sprache nicht, werden beide gleich kleiner */
const claimPx=c=>{let p=78;while(Math.max(...c.map(t=>breite(t,M(p))))>864)p-=2;return p;},KEGEL=.9;
const einsFarbe=(r,g,b)=>{const c=lw(2,2),x=c.getContext('2d');x.fillStyle=`rgb(${r},${g},${b})`;x.fillRect(0,0,2,2);return c;};

/* ---------- Drehbuch ---------- */
/* Je Ort: Raumlicht zum Schluss in der Erinnerung (e) und im Auftakt (a), ein weiches dunkleres Band hinter dem Zitat, wo Horizont oder Wasser hell sind (b) */
const ORTE={sporthalle:{e:.42,a:.24},wellness:{e:.4,a:.16,b:.32},wald:{e:.42,a:.12},laufbahn:{e:.3,a:.12,b:.14},strand:{e:.44,a:.14,b:.4},rooftop:{e:.42,a:.16},berge:{e:.44,a:.14,b:.22}};
/* Pause vor dem Zitat, Standzeit bei zwei Zeilen, Schluss ab der Bewegung des Logos */
const ZEIT={erinnerung:[.55,4.05,6.05],teilen:[.8,4,5.95],auftakt:[.35,4.1,5.3]};
let schrift=null;
const schriften=()=>schrift||=Promise.all([document.fonts.load('800 100px NyalaLogo','NYLA'),...[M(80),M8(80),HK(60),H5(60),H6(60)].map(f=>document.fonts.load(f,'Aäé'))]).catch(e=>{schrift=null;throw e;});
/* Kurz Luft holen, damit Berührung und Bewegung nicht warten müssen */
const luft=()=>new Promise(r=>setTimeout(r));
/* Was beim Auftakt für alle gleich ist: die Bilder des Ortes, das Logo und der Lichtfächer. Vorgehalten wird immer nur ein Ort, eigene Texte nie */
let vorrat=new Map(),vorOrt='';
const fest=(ort,was,mach)=>{if(vorOrt!==ort){vorrat=new Map();vorOrt=ort;}if(!vorrat.has(was)){const v=vorrat,p=(async()=>mach())();v.set(was,p);p.catch(()=>v.delete(was));}return vorrat.get(was);};
const ortsbild=(d,i)=>fest(d.ort,'bild'+i,async()=>{const m=await bildLaden(d.bilder[i]);await luft();return ort(m,d.fokus,(ORTE[d.ort]||ORTE.sporthalle).b);});
const frei=()=>{vorrat=new Map();vorOrt='';};
/* d: {art,ort,bilder:[6 Pfade],fokus,szenen:[{dauer,luecke,teile:[{t,r,ab?,vor?}],foto?}],zitat,figur,claim:[a,b]}
   ab: Sekunden, die ein Teil später kommt als seine Szene */
async function plan(d){
  await schriften();const auf=d.art==='auftakt',O=ORTE[d.ort]||ORTE.sporthalle,Z=ZEIT[d.art];
  const E=[],fuege=(c,art)=>{E.push({c,art});return E.length-1;},T=[],pruef=[];
  const n=auf?2:6,orte=[];
  if(auf)for(const c of await Promise.all([0,1].map(i=>ortsbild(d,i))))orte.push(fuege(c,'jpg'));
  else for(let i=0;i<n;i++)orte.push(fuege(ort(await bildLaden(d.bilder[i]),d.fokus,O.b),'jpg'));
  await luft();
  /* Ein Textblock wächst von OBEN nach unten. Ist er zu hoch, rückt er nach oben */
  const block=(teile,von,bis,oben=OBEN,mitte=false)=>{gemeinsam(teile);let y=0;const l=[];for(const [i,p] of teile.entries()){const s=p.satz||satz(p.t,p.r),[[f,,,ab],vor]=regel(p,s),farbe=R[p.r][6]||(p.r==='name'?ZWEIT:WARM);if(!s){pruef.fehlt=(pruef.fehlt||0)+1;continue;}if(i)y+=vor;
      /* Der Einstieg steht immer gleich hoch. Ein Name oder eine Überschrift davor rückt darüber */
      if(p.r==='introHero')oben-=y;for(const z of s.z){l.push({z,px:s.px,f:f(s.px),y,farbe,p});y+=s.px*ab;}}
    const y0=Math.min(oben,UNTEN-y),gr=new Map();for(const q of l){if(!gr.has(q.p))gr.set(q.p,[]);gr.get(q.p).push(q);}
    for(const [p,z] of gr){const o=z[0].y,hh=z.at(-1).y-o+z.at(-1).px*1.5,c=lw(BREIT+60,hh+20),x=c.getContext('2d');x.textBaseline='alphabetic';let rechts=0;
      for(const q of z){x.font=q.f;x.fillStyle=q.farbe;x.direction=rtl(q.z)?'rtl':'ltr';x.textAlign='left';
        /* Der weiche Schatten. In der Erinnerung wird der Raum hell, dort liegt er dichter */
        const gy=10+q.y-o+q.px*.95;if(!auf){x.shadowOffsetX=4000;for(const [a,b] of [[.9,34],[.8,20],[.55,12]]){x.shadowColor=`rgba(5,8,9,${a})`;x.shadowBlur=b;x.fillText(q.z,20-4000,gy);}x.shadowOffsetX=0;}
        x.shadowColor='rgba(5,8,9,.55)';x.shadowBlur=18;x.fillText(q.z,20,gy);rechts=Math.max(rechts,X0+breite(q.z,q.f));}
      pruef.push({t:p.t,x0:X0,x1:rechts,y0:y0+o,y1:y0+z.at(-1).y+z.at(-1).px*1.2,px:z[0].px,rolle:p.r,n:z.length,von:von+(p.ab||0),bis});T.push({b:fuege(c,'png'),x:X0-20,y:y0+o-10,w:c.width,h:c.height,von:von+(p.ab||0),bis});}};
  let t=0;for(const [i,s] of d.szenen.entries()){/* Ein Ziel über vier Zeilen bekommt dieselbe Zugabe wie eine weitere Zeile im Zitat */
    const mehr=s.teile.some(p=>p.r==='goalHero'&&satz(p.t,p.r)?.z.length>3)?.9:0,von=t+(i?s.luecke??.45:.65),bis=von+s.dauer+mehr;
    if(s.foto){const m=await createImageBitmap(s.foto),w=594,h=792,c=lw(w,h),x=c.getContext('2d'),q=Math.max(w/m.width,h/m.height);x.beginPath();x.roundRect(0,0,w,h,20);x.clip();x.imageSmoothingQuality='high';x.drawImage(m,(w-m.width*q)/2,(h-m.height*q)*.12,m.width*q,m.height*q);m.close?.();
      T.push({b:fuege(c,'png'),x:X0,y:700,w,h,von,bis});block(s.teile,von,bis,1524);}
    else block(s.teile,von,bis,START[s.teile.map(p=>p.r).find(x=>START[x])]);t=bis;await luft();}
  const za=satz(d.zitat,'zitat')||{z:[d.zitat],px:60},zl=satz(d.zitat,'shortQuote')||za,zv=t+Z[0],zd=Z[1]+Math.max(0,za.z.length-2,zl.z.length-2)*.9,zb=zv+zd;
  block([{t:d.zitat,r:'shortQuote',satz:zl},{t:d.figur,r:'signature',ab:.65}],zv,zb,1008-(zl.z.length-2)*78);
  const los=zb-.15,ende=los+Z[2],raum=auf?O.a:O.e,cp=claimPx(d.claim),weit=oeffnung(d.claim,cp),L=auf?await fest(d.ort,'logo',logo):logo(),lf=auf?await fest(d.ort,'licht'+weit,()=>faecher(KEGEL,weit)):faecher(KEGEL,weit),FW=lf.width,worte=fuege(L.wort,'png'),kA=fuege(L.korbA,'png'),kB=fuege(L.korbB,'png'),kg=fuege(L.kegel,'png'),warm=fuege(einsFarbe(244,231,204),'png'),tief=fuege(einsFarbe(6,8,9),'png'),fa=fuege(lf,'png');
  d.claim.forEach((c,i)=>{const b=breite(c,M(cp)),k=lw(b+60,cp*1.5+20),x=k.getContext('2d');x.font=M(cp);x.fillStyle=WARM;x.shadowColor='rgba(5,8,9,.6)';x.shadowBlur=20;x.fillText(c,30,10+cp*.95);const gl=CLAIM[i];pruef.push({t:c,x0:540-b/2,x1:540+b/2,y0:gl-64,y1:gl+18,px:cp,von:los+1.15+i*.25,bis:ende,claim:1});T.push({b:fuege(k,'png'),x:540-b/2-30,y:gl-10-cp*.95,w:k.width,h:k.height,von:los+1.15+i*.25,bis:1e9});});
  const N=Math.round(ende*FPS),basis=ende-3,stufe=auf?[[.6,2.9]]:[0,1,2,3,4].map(i=>[(i+.1)*basis/5,3.9*basis/30]);
  /* Keyframes der echten Startanimation */
  const kurve=(k,t)=>{for(let i=1;i<k.length;i++)if(t<=k[i][0])return k[i-1][1]+(k[i][1]-k[i-1][1])*(t-k[i-1][0])/(k[i][0]-k[i-1][0]);return k.at(-1)[1];},
    AN=[[0,0],[.26,0],[.32,.5],[.37,.34],[.42,.4],[.52,.1],[.62,.16],[.8,.88],[1,1]],KO=[[0,0],[.26,0],[.32,.8],[.37,.573],[.42,.633],[.52,.213],[.62,.293],[.8,1],[1,1]],PE=[[0,0],[.18,1.1],[.4,-.8],[.62,.45],[.82,-.2],[1,0]];
  const F=[];for(let k=0;k<N;k++){if(k%90===89)await luft();const s=k/FPS,q=[],viereck=(b,a,x,y,w,h)=>{if(a>.003)q.push([b,+a.toFixed(3),+w.toFixed(2),0,0,+h.toFixed(2),+x.toFixed(2),+y.toFixed(2)]);};
    let i=0,m=0;for(const [v,w] of stufe){const z=glatt((s-v)/w);if(z>=1)i++;else{m=z;break;}}
    viereck(orte[i],1,0,-RAND,W,HOCH);if(m>0&&orte[i+1]!==undefined)viereck(orte[i+1],m,0,-RAND,W,HOCH);
    const p=glatt((s-los)/1.17);if(p>0)viereck(tief,(raum+.06)*p,0,-RAND,W,HOCH);
    /* Logo: von oben links (360 breit) zur Mitte (515 breit, Mitte bei 540/655) */
    const g0=360/515,g=g0+(1-g0)*p,lx=X0+(540-257.5-X0)*p,ly=100+(LM-L.hoch/2-100)*p,lampeX=lx+L.lx*g,mx=lampeX+53*L.s*g;
    if(p>0){const oy=ly+38*L.s*g;q.push([fa,+p.toFixed(3),+(FW*(.55+.45*p)).toFixed(2),0,0,+(FH*p).toFixed(2),+(mx-FW/2*(.55+.45*p)).toFixed(2),+(oy-20*p).toFixed(2)]);}
    for(const e of T){const a=Math.min(glatt((s-e.von)/.55),e.bis>1e8?1:glatt((e.bis-s)/.55));viereck(e.b,a,e.x,e.y,e.w,e.h);}
    viereck(worte,1,lx-L.ue*g,ly-L.ue*g,L.wort.width*g,L.wort.height*g);
    /* Lampe und Kabel pendeln am Anfang um einen Punkt weit oben, die Buchstaben ruhen */
    const w=kurve(PE,s/1.5)*Math.PI/180,co=Math.cos(w),si=Math.sin(w),py=ly-.38*H,dreh=(b,a,x,y,ww,h)=>{if(a<=.003)return;const rx=x-mx,ry=y-py;q.push([b,+a.toFixed(3),+(ww*co).toFixed(3),+(ww*si).toFixed(3),+(-h*si).toFixed(3),+(h*co).toFixed(3),+(mx+rx*co-ry*si).toFixed(2),+(py+rx*si+ry*co).toFixed(2)]);},
      li=kurve(AN,s),ko=kurve(KO,s),kb=3.6*L.s*g,lh=c=>[(c.width)*g,(c.height)*g];
    dreh(warm,.38+.62*ko,mx-kb/2,Math.min(-RAND-60,py),kb,ly+4*L.s*g-Math.min(-RAND-60,py));
    dreh(kg,li,lampeX-2*g,ly-2*g,...lh(L.kegel));dreh(kA,1,lampeX-2*g,ly-2*g,...lh(L.korbA));dreh(kB,ko,lampeX-2*g,ly-2*g,...lh(L.korbB));F.push(q);}
  return {w:W,h:H,fps:FPS,n:N,dauer:N/FPS,ebenen:E,bilder:F,pruef,mitte:{x:540,los,ende}};}
/* ---------- Der kurze Auftaktfilm ---------- */
/* 13 Sekunden, für alle am selben Ort gleich: ein Gedanke, das Zitat der Figur, der Schluss. Keine eigenen Angaben. Ein Bild in einer festen Einstellung, das aus dem Dunkeln bis zur ersten Lichtquelle aufhellt, also über Stufe 20 bis 40.
   Claim, Lichtkegel, Logo und Raumlicht sind die des langen Auftakts. d: {ort,bilder:[6 Pfade],fokus,anfang,zitat,figur,claim:[a,b]} */
async function auftaktKurz(d){
  await schriften();const E=[],fuege=(c,art)=>{E.push({c,art});return E.length-1;},T=[],pruef=[],DAUER=13,LOS=8,WEG=.5,O=ORTE[d.ort]||ORTE.sporthalle;
  const orte=[];for(const c of await Promise.all([0,1,2].map(i=>ortsbild(d,i))))orte.push(fuege(c,'jpg'));await luft();
  const block=(teile,von,bis,oben)=>{let y=0;for(const [i,p] of teile.entries()){const s=p.satz||satz(p.t,p.r),[[f,,,ab],vor]=regel(p,s),F=f(s.px),c=lw(BREIT+60,s.z.length*s.px*ab+s.px*.5+20),x=c.getContext('2d');if(i)y+=vor;x.font=F;x.fillStyle=R[p.r][6]||WARM;x.shadowColor='rgba(5,8,9,.55)';x.shadowBlur=18;s.z.forEach((z,k)=>x.fillText(z,20,10+k*s.px*ab+s.px*.95));
      const a=von+(p.ab||0),h=s.z.length*s.px*ab;pruef.push({t:p.t,x0:X0,x1:X0+Math.max(...s.z.map(z=>breite(z,F))),y0:oben+y,y1:oben+y+h,px:s.px,rolle:p.r,n:s.z.length,von:a,bis});T.push({b:fuege(c,'png'),x:X0-20,y:oben+y-10,w:c.width,h:c.height,von:a,bis});y+=h;}};
  block([{t:d.anfang,r:'introHero'}],.8,3,START.introHero);
  const zl=satz(d.zitat,'shortQuote')||satz(d.zitat,'zitat');block([{t:d.zitat,r:'shortQuote',satz:zl},{t:d.figur,r:'signature',ab:.35}],2.75,8.3,1008-(zl.z.length-2)*78);
  const cp=claimPx(d.claim),weit=oeffnung(d.claim,cp),L=await fest(d.ort,'logo',logo),lf=await fest(d.ort,'licht'+weit,()=>faecher(KEGEL,weit)),FW=lf.width,worte=fuege(L.wort,'png'),kA=fuege(L.korbA,'png'),kB=fuege(L.korbB,'png'),kg=fuege(L.kegel,'png'),warm=fuege(einsFarbe(244,231,204),'png'),tief=fuege(einsFarbe(6,8,9),'png'),fa=fuege(lf,'png');
  d.claim.forEach((c,i)=>{const b=breite(c,M(cp)),k=lw(b+60,cp*1.5+20),x=k.getContext('2d'),gl=CLAIM[i],von=8.8+i*.15;x.font=M(cp);x.fillStyle=WARM;x.shadowColor='rgba(5,8,9,.6)';x.shadowBlur=20;x.fillText(c,30,10+cp*.95);const m=x.measureText(c);
    /* rand: So weit reicht der Lichtkegel auf der Oberkante dieser Zeile über ihre äußersten Buchstaben hinaus */
    const oy=LM-L.hoch/2+38*L.s-20+20,y=gl-m.actualBoundingBoxAscent,halb=OEFF+(weit-OEFF)*(y-oy)/700,h=Math.max(Math.abs(m.actualBoundingBoxRight-b/2),Math.abs(m.actualBoundingBoxLeft+b/2));
    pruef.push({t:c,x0:540-b/2,x1:540+b/2,y0:gl-64,y1:gl+18,px:cp,von,bis:DAUER,claim:1,rand:halb-h});T.push({b:fuege(k,'png'),x:540-b/2-30,y:gl-10-cp*.95,w:k.width,h:k.height,von,bis:1e9});});
  const kurve=(k,t)=>{for(let i=1;i<k.length;i++)if(t<=k[i][0])return k[i-1][1]+(k[i][1]-k[i-1][1])*(t-k[i-1][0])/(k[i][0]-k[i-1][0]);return k.at(-1)[1];},AN=[[0,0],[.26,0],[.32,.5],[.37,.34],[.42,.4],[.52,.1],[.62,.16],[.8,.88],[1,1]];
  const F=[],N=DAUER*FPS;for(let k=0;k<N;k++){if(k%90===89)await luft();const s=k/FPS,q=[],viereck=(b,a,x,y,w,h)=>{if(a>.003)q.push([b,+a.toFixed(3),+w.toFixed(2),0,0,+h.toFixed(2),+x.toFixed(2),+y.toFixed(2)]);};
    for(const [b,a] of [[0,1],[1,glatt((s-.7)/3)],[2,glatt((s-3)/4.8)]])viereck(orte[b],a,0,-RAND,W,HOCH);
    const p=glatt((s-LOS)/1.17);viereck(tief,(O.a+.06)*p,0,-RAND,W,HOCH);
    const g0=360/515,g=g0+(1-g0)*p,lx=X0+(540-257.5-X0)*p,ly=100+(LM-L.hoch/2-100)*p,lampeX=lx+L.lx*g,mx=lampeX+53*L.s*g,oy=ly+38*L.s*g,li=kurve(AN,s),kb=3.6*L.s*g;
    if(p>0)viereck(fa,p,mx-FW/2*(.55+.45*p),oy-20*p,FW*(.55+.45*p),FH*p);
    for(const e of T)viereck(e.b,Math.min(glatt((s-e.von)/WEG),e.bis>1e8?1:glatt((e.bis-s)/WEG)),e.x,e.y,e.w,e.h);
    viereck(warm,.38+.62*li,mx-kb/2,-RAND-60,kb,ly+4*L.s*g+RAND+60);viereck(worte,1,lx-L.ue*g,ly-L.ue*g,L.wort.width*g,L.wort.height*g);
    for(const [b,a,c] of [[kg,li,L.kegel],[kA,1,L.korbA],[kB,li,L.korbB]])viereck(b,a,lampeX-2*g,ly-2*g,c.width*g,c.height*g);F.push(q);}
  return {w:W,h:H,fps:FPS,n:N,dauer:N/FPS,ebenen:E,bilder:F,pruef};}
/* ---------- Nyala weitergeben ---------- */
/* Bild und Film zum Weitergeben, für alle gleich. d: {ort,bilder:[6 Pfade],fokus,saetze:[[a,b],[a,b]],claim:[a,b],fuss:[a,b?]}
   nurBild: ein einziges Einzelbild, die feste Karte bei Licht 80. Sonst 13 Sekunden mit festem Licht und fester Einstellung */
const BAND={sporthalle:.14,wellness:.23,wald:.22,laufbahn:.15,strand:.3,rooftop:.23,berge:.25};
function ortMarke(m,fokus,band){const c=lw(W,HOCH),x=c.getContext('2d'),s=Math.max(W/m.naturalWidth,H/m.naturalHeight),[fx,fy]=fokus.split(' ').map(v=>parseFloat(v)/100),w=m.naturalWidth*s,h=m.naturalHeight*s;
  x.imageSmoothingQuality='high';x.fillStyle='#060a0b';x.fillRect(0,0,W,HOCH);x.drawImage(m,(W-w)*fx,RAND+(H-h)*fy,w,h);saum(x,h);for(const [y,z,st] of [[0,H,[[0,.28],[.22,.13],[.38,.13],[.56,.37],[.74,.56],[1,.6]]],[640,1320,[[0,0],[.4,band],[.65,band],[1,0]]]]){const g=x.createLinearGradient(0,RAND+y,0,RAND+z);for(const [p,a] of st)g.addColorStop(p,`rgba(6,8,9,${a})`);x.fillStyle=g;if(y)x.fillRect(0,RAND+y,W,z-y);else x.fillRect(0,0,W,HOCH);}return c;}
async function marke(d,nurBild){
  await schriften();const E=[],fuege=(c,art)=>{E.push({c,art});return E.length-1;},T=[],pruef=[],DAUER=13,LOS=8.55,HF=px=>`550 ${px}px Hanken,"Noto Sans",sans-serif`;
  const orte=[];for(const i of nurBild?[4]:[0,1,2,3,4,5])orte.push(fuege(ortMarke(await bildLaden(d.bilder[i]),d.fokus,BAND[d.ort]??.2),'jpg'));
  /* Zusammengehörige Zeilen haben immer dieselbe Größe */
  const gleich=(l,f,px,max)=>{while(px>38&&Math.max(...l.map(t=>breite(t,f(px))))>max)px-=2;return px;};
  const setz=(t,f,px,farbe,links,grund,von,bis,weg,blur,deck)=>{const b=breite(t,f(px)),x0=links??540-b/2,c=lw(b+60,px*1.5+40),x=c.getContext('2d');x.font=f(px);x.fillStyle=farbe;x.shadowColor=`rgba(5,8,9,${deck})`;x.shadowBlur=blur;x.fillText(t,30,20+px*.95);pruef.push({t,x0,x1:x0+b,y0:grund-px*.82,y1:grund+px*.25,px,von,bis});T.push({b:fuege(c,'png'),x:x0-30,y:grund-20-px*.95,w:c.width,h:c.height,von,bis,weg});};
  if(!nurBild)d.saetze.forEach((l,i)=>{const px=gleich(l,M,83,BREIT),[von,bis]=[[2.1,5.25],[5.45,8.5]][i];l.forEach((t,k)=>setz(t,M,px,WARM,X0,1110+k*103,von,bis,.45,17,.72));});
  const cp=gleich(d.claim,M,78,864),fp=gleich(d.fuss,HF,45,820);d.claim.forEach((t,i)=>setz(t,M,cp,WARM,null,CLAIM[i],9.65,1e9,.55,15,.65));d.fuss.forEach((t,i)=>setz(t,HF,fp,i?ZWEIT:WARM,null,1390+i*62,10,1e9,.55,15,.65));
  const L=logo(),worte=fuege(L.wort,'png'),kA=fuege(L.korbA,'png'),kB=fuege(L.korbB,'png'),kg=fuege(L.kegel,'png'),warm=fuege(einsFarbe(244,231,204),'png'),tief=fuege(einsFarbe(6,8,9),'png'),lf=faecher(KEGEL,oeffnung(d.claim,cp)),FW=lf.width,fa=fuege(lf,'png');
  const kurve=(k,t)=>{for(let i=1;i<k.length;i++)if(t<=k[i][0])return k[i-1][1]+(k[i][1]-k[i-1][1])*(t-k[i-1][0])/(k[i][0]-k[i-1][0]);return k.at(-1)[1];},AN=[[0,0],[.26,0],[.32,.5],[.37,.34],[.42,.4],[.52,.1],[.62,.16],[.8,.88],[1,1]],stufe=[[.5,1.2],[1.8,1.4],[3.3,1.7],[5.3,1.7],[7.3,1.1]];
  const F=[],N=nurBild?1:DAUER*FPS;for(let k=0;k<N;k++){const s=nurBild?DAUER:k/FPS,q=[],viereck=(b,a,x,y,w,h)=>{if(a>.003)q.push([b,+a.toFixed(3),+w.toFixed(2),0,0,+h.toFixed(2),+x.toFixed(2),+y.toFixed(2)]);};
    let i=0,m=0;if(!nurBild)for(const [v,w] of stufe){const z=glatt((s-v)/w);if(z>=1)i++;else{m=z;break;}}
    viereck(orte[i],1,0,-RAND,W,HOCH);if(m>0&&orte[i+1]!==undefined)viereck(orte[i+1],m,0,-RAND,W,HOCH);
    const p=glatt((s-LOS)/1.17);viereck(tief,(nurBild?.34:.41)*p,0,-RAND,W,HOCH);
    const g0=360/515,g=g0+(1-g0)*p,lx=X0+(540-257.5-X0)*p,ly=100+(LM-L.hoch/2-100)*p,lampeX=lx+L.lx*g,mx=lampeX+53*L.s*g,oy=ly+38*L.s*g,li=kurve(AN,s),kb=3.6*L.s*g;
    viereck(fa,p,mx-FW/2*g,oy-20*g,FW*g,FH*g);
    for(const e of T)viereck(e.b,Math.min(glatt((s-e.von)/e.weg),e.bis>1e8?1:glatt((e.bis-s)/e.weg)),e.x,e.y,e.w,e.h);
    viereck(warm,.38+.62*li,mx-kb/2,-RAND-60,kb,ly+4*L.s*g+RAND+60);viereck(worte,1,lx-L.ue*g,ly-L.ue*g,L.wort.width*g,L.wort.height*g);
    for(const [b,a,c] of [[kg,li,L.kegel],[kA,1,L.korbA],[kB,li,L.korbB]])viereck(b,a,lampeX-2*g,ly-2*g,c.width*g,c.height*g);F.push(q);}
  return {w:W,h:H,fps:FPS,n:N,dauer:N/FPS,ebenen:E,bilder:F,pruef};}
/* Ein Einzelbild auf eine Leinwand zeichnen. Reihenfolge und Zahlen genau wie in Filmbau.java */
/* Ist die Leinwand höher als der Film, steht er in der Mitte, darüber und darunter geht das Foto weiter */
function zeichne(x,p,k){const s=x.canvas.width/p.w,o=Math.max(0,(x.canvas.height-p.h*s)/2);x.setTransform(1,0,0,1,0,0);x.globalAlpha=1;if(o){x.fillStyle='#060a0b';x.fillRect(0,0,x.canvas.width,x.canvas.height);}x.imageSmoothingQuality='high';for(const [b,a,m0,m1,m2,m3,e,f] of p.bilder[Math.min(p.n-1,Math.max(0,k))]){const c=p.ebenen[b].c;x.globalAlpha=a;x.setTransform(m0/c.width*s,m1/c.width*s,m2/c.height*s,m3/c.height*s,e*s,f*s+o);x.drawImage(c,0,0);}x.setTransform(1,0,0,1,0,0);x.globalAlpha=1;}
const base64=(c,art)=>new Promise((ja,nein)=>c.toBlob(b=>{if(!b)return nein(new Error('Ebene'));const r=new FileReader();r.onload=()=>ja(String(r.result).split(',')[1]);r.onerror=nein;r.readAsDataURL(b);},art==='jpg'?'image/jpeg':'image/png',.94));
window.Film={plan,auftaktKurz,frei,marke,schriften,zeichne,base64,satz,malbar,seg,gruppen,oeffnung,claimPx};
})();
