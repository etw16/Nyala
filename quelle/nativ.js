/* Brücke zwischen der Web-App und Android. Im Browser tut diese Datei nichts */
(()=>{
  const C=window.Capacitor;if(!C?.isNativePlatform?.())return;
  const ruf=(was,mit={})=>C.nativePromise('Nyala',was,mit);
  const leise=p=>p.catch(()=>{});
  let da=false;

  /* Häkchen aus Nachrichten übernehmen. Android löscht sie erst, wenn sie hier wirklich angekommen sind */
  let holt=false,filmP=null;
  async function abholen(){const APP=window.APP;if(!APP)return;
    if(holt||!da)return;holt=true;
    try{const {liste=[]}=await ruf('abholen');const weg=[];
      /* Quittiert wird nur, was gespeichert ist oder nie mehr zählen kann. Alles andere bleibt liegen und kommt beim nächsten Mal wieder */
      for(const h of liste){try{if(APP.haken(h.id,h.tag,h.lauf,h.nr)||APP.gilt?.(h.id,h.tag,h.lauf)===false)weg.push(h.nr);}catch(e){}}
      if(weg.length)await ruf('abgeholt',{nr:weg});}catch(e){}
    holt=false;
  }

  const base64=b=>new Promise((ja,nein)=>{const r=new FileReader();r.onload=()=>ja(String(r.result).split(',')[1]||'');r.onerror=nein;r.readAsDataURL(b);});

  window.NATIVE={
    /* Erinnerungen der nächsten 14 Tage */
    plan:l=>leise(ruf('plan',{liste:JSON.stringify(l)})),
    /* Inhalt in der App-Übersicht verbergen */
    geheim:an=>leise(ruf('geheim',{an})),
    impuls:art=>leise(ruf('impuls',{art})),
    /* Statusleiste aus- oder einblenden. Die untere Leiste gehört immer dem System */
    leiste:weg=>leise(ruf('leiste',{weg}).then(r=>document.documentElement.style.setProperty('--st-fest',(r.hoch||0)+'px'))),
    /* Gibt es in der App etwas zurückzugehen? */
    rueck:kann=>leise(ruf('rueck',{kann})),
    /* Ein Foto aus der Auswahl von Android. null heißt: abgebrochen. Die Zwischendatei wird sofort nach dem Lesen gelöscht */
    async foto(){const r=await ruf('foto');if(!r.ok)return null;try{const a=await fetch(C.convertFileSrc(r.pfad));if(!a.ok)throw 0;return {blob:await a.blob(),zeit:r.zeit||0};}catch(e){throw new Error('bild');}finally{leise(ruf('fotoWeg'));}},
    erlaubnis:()=>ruf('erlaubnis').then(r=>!!r.ok,()=>false),
    /* Datei an einem selbst gewählten Ort speichern, in Stücken von 1,5 MB. false heißt: abgebrochen */
    async save(name,blob){
      const {ok}=await ruf('dateiNeu',{name});if(!ok)return false;
      try{for(let i=0;i<blob.size;i+=1572864)await ruf('dateiTeil',{d:await base64(blob.slice(i,i+1572864))});await ruf('dateiEnde',{gut:true});}
      catch(e){const r=await ruf('dateiEnde',{gut:false}).catch(()=>null);throw Object.assign(new Error('datei'),{rest:!!r?.rest});}
      return true;
    },
    /* Film: Ebenen einzeln hinüberreichen und gleich wieder freigeben, dann baut Android das Video. Fortschritt in Prozent, die Ebenen zählen bis 20 */
    async film(plan,weiter,gilt){
      await ruf('filmNeu');const l=plan.ebenen;
      for(let i=0;i<l.length;i++){if(!gilt())throw new Error('halt');await ruf('filmEbene',{art:l[i].art,d:await Film.base64(l[i].c,l[i].art)});/* Der Auftakt läuft auf der Leinwand mit denselben Ebenen weiter, sie bleiben */if(!plan.bleibt)l[i].c.width=l[i].c.height=1;weiter(Math.round((i+1)/l.length*20));}
      if(!gilt())throw new Error('halt');
      filmP=p=>weiter(20+Math.round(p*.8));
      try{const r=await ruf('filmStart',{w:plan.w,h:plan.h,fps:plan.fps,bilder:JSON.stringify(plan.bilder)});window.NATIVE.filmInfo={pfad:r.pfad,ms:r.ms,groesse:r.groesse};return C.convertFileSrc(r.pfad);}finally{filmP=null;}
    },
    /* Zurücksetzen: Wecker, Nachrichten, wartende Häkchen und Filmreste. Erst wenn Android das bestätigt, gilt es als erledigt */
    allesWeg:()=>Promise.race([ruf('allesWeg'),new Promise((_,nein)=>setTimeout(()=>nein(new Error('zeit')),10000))]),
    filmWeg:alles=>leise(ruf('filmWeg',{alles:!!alles})),
    /* false heißt: abgebrochen */
    filmSave:name=>ruf('filmSpeichern',{name}).then(r=>!!r.ok),
    filmTeilen:name=>ruf('filmTeilen',{name}),
    /* Nyala weitergeben: ein fertiges JPG, danach speichern und teilen wie beim Film */
    bild:async blob=>ruf('bildNeu',{d:await base64(blob)}),
    textTeilen:text=>ruf('textTeilen',{text}),
    /* Die erste Seite steht */
    async bereit(){
      if(da)return;da=true;leise(ruf('bereit'));
      try{const i=await ruf('info');window.NATIVE.vorlesen=!!i.vorlesen;window.NATIVE.gesten=i.gesten!==false;if(i.finger)window.NATIVE.finger=()=>ruf('finger',{titel:'Nyala',pin:'PIN'}).then(r=>!!r.ok,()=>false);}catch(e){}
      await abholen();window.APP?.melden();if(window.NATIVE.vorlesen)window.APP?.neuzeichnen?.();
      C.addListener('Nyala','haken',abholen);
      C.addListener('Nyala','film',e=>{if(e?.weg)window.APP?.filmFort?.();else filmP?.(e?.p||0);});
      C.addListener('Nyala','oeffne',e=>{if(e?.ziel)window.APP?.oeffne(e.ziel);});
    }
  };
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)abholen();});
})();
