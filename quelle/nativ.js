/* Brücke zwischen der Web-App und Android. Im Browser tut diese Datei nichts */
(()=>{
  const C=window.Capacitor;if(!C?.isNativePlatform?.())return;
  const ruf=(was,mit={})=>C.nativePromise('Nyala',was,mit);
  const leise=p=>p.catch(()=>{});
  let da=false;

  /* Häkchen aus Nachrichten übernehmen. Android löscht sie erst, wenn sie hier wirklich angekommen sind */
  let holt=false;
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
    druck:()=>leise(ruf('druck')),
    erlaubnis:()=>ruf('erlaubnis').then(r=>!!r.ok,()=>false),
    /* Datei an einem selbst gewählten Ort speichern, in Stücken von 1,5 MB. false heißt: abgebrochen */
    async save(name,blob){
      const {ok}=await ruf('dateiNeu',{name});if(!ok)return false;
      try{for(let i=0;i<blob.size;i+=1572864)await ruf('dateiTeil',{d:await base64(blob.slice(i,i+1572864))});await ruf('dateiEnde',{gut:true});}
      catch(e){await leise(ruf('dateiEnde',{gut:false}));throw e;}
      return true;
    },
    /* Die erste Seite steht */
    async bereit(){
      if(da)return;da=true;leise(ruf('bereit'));
      try{const i=await ruf('info');window.NATIVE.vorlesen=!!i.vorlesen;if(i.finger)window.NATIVE.finger=()=>ruf('finger',{titel:'Nyala',pin:'PIN'}).then(r=>!!r.ok,()=>false);}catch(e){}
      await abholen();window.APP?.melden();if(window.NATIVE.vorlesen)window.APP?.neuzeichnen?.();
      C.addListener('Nyala','haken',abholen);
      C.addListener('Nyala','oeffne',e=>{if(e?.ziel)window.APP?.oeffne(e.ziel);});
    }
  };
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)abholen();});
})();
