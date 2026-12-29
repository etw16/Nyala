# Baut aus quelle/app.html die Hülle www/index.html und je Sprache www/app-<sprache>.js.  python3 tools/build_sprachen.py
# Übersetzungen: quelle/sprachen.py. Bricht ab, wenn eine Stelle fehlt oder deutsch geblieben ist.
import re,sys,os,subprocess
W=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,os.path.join(W,'quelle')); sys.dont_write_bytecode=True
from sprachen import T,LOC
from figuren import F
from rueckblick import W as RB
from film_texte import Z,OFFEN,GABE
for l in F:
    for o in F[l]: F[l][o]['w']=RB[l][o]; F[l][o]['z']=Z[l][o]; F[l][o]['offen']=OFFEN[l][o]; F[l][o]['gabe']=GABE[l][o]; assert set(RB[l][o])=={'full','partial','empty','pause'}
import json
s=open(os.path.join(W,'quelle/app.html'),encoding='utf8').read()
a=s.index("<script>\n{\n'use strict'"); kopf,js=s[:a],s[a+9:s.index('</script>',a)]
lader="""<script src="nativ.js"></script>
<script>
{let l;const L=['de','en','fr','es','it'];try{l=localStorage.getItem('nyala-sprache');}catch(e){}
if(!L.includes(l))l=(navigator.languages||[navigator.language||'en']).map(x=>x.slice(0,2).toLowerCase()).find(x=>L.includes(x))||'en';
document.documentElement.lang=l;
// Ohne Animation und ohne Challenge steht gleich die Startseite da
if(!window.LOGO&&!window.NYDA&&!window.DEMO){document.body.classList.add('nurlampe');document.getElementById('splash')?.remove();const m=document.getElementById('main');m.className='start dunkel1';m.innerHTML=window.LOGOH+'<button class="link sprachwahl" lang="'+l+'">'+{de:'Deutsch',en:'English',fr:'Français',es:'Español',it:'Italiano'}[l]+'</button>';m.querySelector('button').onclick=()=>{window.SPRW=1;};}
const s=document.createElement('script');s.src='app-'+l+'.js';document.body.append(s);}
</script>
</body>
</html>
"""
LAMPE=re.search(r"const LAMPE='(.*?)';",js).group(1)
# Das Logo steht im allerersten Bild, noch bevor das Programm geladen ist
frueh='''<div id="splash" aria-hidden="true"></div>
<script>
{let q=null,start=null,ort=null;try{q=JSON.parse(localStorage.getItem('challenge-v1'));}catch(e){}try{start=sessionStorage.getItem('start');ort=sessionStorage.getItem('ort');}catch(e){}
let o=null;try{o=localStorage.getItem('challenge-v1-ort');}catch(e){}window.NYDA=!!q?.start||!!o;window.LOGOH='<span class="logo" role="img" aria-label="Nyala"><b>N</b><b>Y</b>__LAMPE__<b>L</b><b>A</b></span>';
window.LOGO=!window.DEMO&&(ort&&!NYDA||q?.anim!==false&&!start&&!(NYDA&&matchMedia('(prefers-reduced-motion:reduce)').matches));
if(LOGO){const e=document.getElementById('splash');e.className=NYDA?'kurz':'kurz neutral';e.innerHTML='<div class="halle"></div><div class="buehne">'+LOGOH+'</div>';if(!NYDA)document.body.classList.add('nurlampe');}}
</script>'''.replace('__LAMPE__',LAMPE)
assert kopf.count('<div id="splash" aria-hidden="true"></div>')==1
kopf=kopf.replace('<div id="splash" aria-hidden="true"></div>',frueh)
open(os.path.join(W,'www/index.html'),'w',encoding='utf8').write(kopf.replace('<meta name="color-scheme"','<!-- Die App darf nichts laden, was nicht in ihr steckt, und nichts hinausschicken -->\n<meta http-equiv="Content-Security-Policy" content="default-src \'self\'; script-src \'self\' \'unsafe-inline\' \'wasm-unsafe-eval\'; style-src \'self\' \'unsafe-inline\'; img-src \'self\' data: blob:; font-src \'self\' data:; media-src \'self\' blob: mediastream:; connect-src \'self\' data: blob:; worker-src \'self\' blob:; object-src \'none\'; base-uri \'none\'; form-action \'none\'">\n<meta name="color-scheme"',1)+lader)
js=re.sub(r'(?m)^\s*/\*.*?\*/\s*\n|/\*.*?\*/','',js,flags=re.S)   # Kommentare brauchen die Fassungen nicht
keys=sorted(T,key=len,reverse=True); rx=re.compile('|'.join(map(re.escape,keys))); fehler=0
for k in keys:
    if not js.count(k): print('Nicht mehr im Text:',k[:90]); fehler=1
rest=rx.sub('\0',js)
for m in re.findall(r"[^\0\n]{0,30}[äöüßÄÖÜ][^\0\n]{0,30}",rest): print('Ohne Übersetzung:',m); fehler=1
de=re.compile(r"(?<![\w.$-])(der|die|das|und|oder|nicht|kein|keine|dein|deine|ist|noch|Foto|Fotos|Tag|Tage|Woche|Wochen|Ziel|Ziele|bis|mit|von|auf|Weiter|Fertig|Speichern|Bitte|Heute|Mehr)(?![\w=(.:'-])")
de2=re.compile(r"['`>](?:[^'`<>{}$]*\s)?(?:Diese|Deine|Dein|Etwas|Schon|Noch|Mein|Ein|Eine|Woche|Wochen|Licht|Lichter|Seit|Ist)\b[^'`<>{}$]*['`<$]")
for z in rest.split('\n'):
    for m in de2.finditer(z): print('Deutsch?',m.group(0)[:90]); fehler=1
for z in rest.split('\n'):
    for m in de.finditer(z): print('Deutsch?',z[max(0,m.start()-40):m.end()+40]); fehler=1
# Jeder sichtbare Text muss durch das Wörterbuch gegangen sein, auch wenn er in mehreren Sprachen gleich aussieht („Pause“)
OK={'Enter','Deutsch','English','Español','Français','Italiano','ArrowUp','ArrowDown','Nyala','Maximilian Welter'}
for r in (r"'([A-ZÄÖÜ][a-zäöüß]{2,}[^'\n]{0,80})'",r">([A-ZÄÖÜa-zäöüß][^<>{}$`=;()\0]*[a-zäöüß]{2,}[^<>{}$`=;()\0]*)<",r'(?:aria-label|alt|placeholder)="([A-ZÄÖÜa-z][^"\0{}$]+)"'):
    for m in re.findall(r,rest):
        if m.strip() not in OK and not re.search(r'\w\.\w',m): print('Sichtbarer Text ohne Übersetzung:',m[:90]); fehler=1
if fehler: sys.exit(1)
for n,l in enumerate(('de','en','fr','es','it')):
    o=js
    if n:
        def tr(m):
            x=T[m.group(0)][n-1]
            if l=='fr': x=re.sub(r" ([?!;])","\u202f\\1",x).replace(' :','\u00a0:').replace('« ','«\u00a0').replace(' »','\u00a0»')
            return x
        o=rx.sub(tr,js).replace("LANG='de',LOC='de-DE'",f"LANG='{l}',LOC='{LOC[l]}'")
    fg=json.dumps(F[l],ensure_ascii=False)
    if l=='fr': fg=re.sub(r" ([?!;])","\u202f\\1",fg).replace(' :','\u00a0:').replace('« ','«\u00a0').replace(' »','\u00a0»')
    o=o.replace('__FIG__',fg)
    q=os.path.join(W,f'www/app-{l}.js'); open(q,'w',encoding='utf8').write(o)
    subprocess.run(['node','--check',q],check=True)
import shutil; [shutil.copy(os.path.join(W,'quelle',d),os.path.join(W,'www',d)) for d in ('nativ.js','film.js','veraltet.html')]
# Lizenztexte für „Über Nyala“, „Lizenzen“: Absätze zusammengezogen, Wortlaut unverändert
def liz(d): return [' '.join(a.split()) for a in re.split(r'\n\s*\n',open(os.path.join(W,'lizenzen',d),encoding='utf8').read()) if a.strip(' -=\n')]
LIZ=[('Montserrat','SIL Open Font License 1.1','montserrat-OFL.txt',[]),('Hanken Grotesk','SIL Open Font License 1.1','hanken-grotesk-OFL.txt',[]),('Capacitor','MIT License','capacitor-MIT.txt',[]),
  ('MediaPipe, TensorFlow Lite, AndroidX, Kotlin, Apache Cordova','Apache License 2.0','Apache-2.0.txt',['MediaPipe and TensorFlow Lite: Copyright The MediaPipe Authors, Copyright The TensorFlow Authors.','AndroidX: Copyright The Android Open Source Project.','Kotlin: Copyright JetBrains s.r.o. and Kotlin Programming Language contributors.','Apache Cordova: Copyright The Apache Software Foundation. This product includes software developed at The Apache Software Foundation (http://www.apache.org).'])]
json.dump([dict(n=n,l=l,t=v+liz(d)) for n,l,d,v in LIZ],open(os.path.join(W,'www/lizenzen.json'),'w',encoding='utf8'),ensure_ascii=False)
print('Fünf Sprachen gebaut,',len(T),'Textstellen')
