/* Stellt die Person im Foto frei und setzt sie vor die Betonwand. Läuft vollständig auf dem Gerät.
   Verschoben und gleichmäßig skaliert wird nur das ganze Bild der Person, der Körper selbst bleibt unverändert. */
window.Freisteller={
  W:1080,H:1440,base:'koerper/seg/',
  load(){return this.p??=(async()=>{
    await new Promise((ok,no)=>{const s=document.createElement('script');s.src=this.base+'selfie_segmentation.js';s.onload=ok;s.onerror=no;document.head.append(s);});
    const seg=new SelfieSegmentation({locateFile:f=>this.base+f});seg.setOptions({modelSelection:0,selfieMode:false});
    seg.onResults(r=>this.res?.(r));await seg.initialize();
    const w=new Image();w.src='koerper/betonwand.webp';await w.decode();this.wand=w;return seg;
  })().catch(e=>{this.p=null;throw e;});},
  cv(w,h){const c=document.createElement('canvas');c.width=w;c.height=h;return c;},
  async mask(seg,img){const r=await new Promise((ok,no)=>{const t=setTimeout(()=>no(new Error('Zeit')),20000);this.res=x=>{clearTimeout(t);ok(x);};seg.send({image:img}).catch(no);});
    const c=this.cv(256,256),x=c.getContext('2d',{willReadFrequently:true});x.drawImage(r.segmentationMask,0,0,256,256);const d=x.getImageData(0,0,256,256).data,m=new Float32Array(65536);let mn=255;for(let i=0;i<65536;i++)mn=Math.min(mn,d[i*4+3]);
    for(let i=0;i<65536;i++)m[i]=(mn<250?d[i*4+3]:d[i*4])/255;return m;},
  box(m,w,h,t=.5){let a=w,b=h,c=-1,d=-1,n=0;for(let y=0;y<h;y++)for(let x=0;x<w;x++)if(m[y*w+x]>t){n++;if(x<a)a=x;if(x>c)c=x;if(y<b)b=y;if(y>d)d=y;}return {x:a/w,y:b/h,r:(c+1)/w,b:(d+1)/h,n:n/(w*h)};},
  up(m,mw,mh,w,h){const o=new Float32Array(w*h);for(let y=0;y<h;y++){const fy=Math.min(mh-1.001,Math.max(0,(y+.5)*mh/h-.5)),y0=fy|0,ty=fy-y0;for(let x=0;x<w;x++){const fx=Math.min(mw-1.001,Math.max(0,(x+.5)*mw/w-.5)),x0=fx|0,tx=fx-x0,i=y0*mw+x0;o[y*w+x]=(m[i]*(1-tx)+m[i+1]*tx)*(1-ty)+(m[i+mw]*(1-tx)+m[i+mw+1]*tx)*ty;}}return o;},
  blur(a,w,h,r){const t=new Float32Array(w*h),o=new Float32Array(w*h);for(let y=0;y<h;y++){let s=0,n=0;for(let x=-r;x<w;x++){if(x+r<w){s+=a[y*w+x+r];n++;}if(x-r-1>=0){s-=a[y*w+x-r-1];n--;}if(x>=0)t[y*w+x]=s/n;}}
    for(let x=0;x<w;x++){let s=0,n=0;for(let y=-r;y<h;y++){if(y+r<h){s+=t[(y+r)*w+x];n++;}if(y-r-1>=0){s-=t[(y-r-1)*w+x];n--;}if(y>=0)o[y*w+x]=s/n;}}return o;},
  /* Kante an die Bildkanten anschmiegen (Guided Filter) */
  guide(I,p,w,h,r,e){const n=w*h,mul=(a,b)=>{const o=new Float32Array(n);for(let i=0;i<n;i++)o[i]=a[i]*b[i];return o;},B=a=>this.blur(a,w,h,r),mI=B(I),mp=B(p),Ip=B(mul(I,p)),II=B(mul(I,I)),a=new Float32Array(n),b=new Float32Array(n);
    for(let i=0;i<n;i++){a[i]=(Ip[i]-mI[i]*mp[i])/(II[i]-mI[i]*mI[i]+e);b[i]=mp[i]-a[i]*mI[i];}const A=B(a),C=B(b),o=new Float32Array(n);for(let i=0;i<n;i++)o[i]=A[i]*I[i]+C[i];return o;},
  async run(src){
    const seg=await this.load(),w=src.width,h=src.height;
    const b1=this.box(await this.mask(seg,src),256,256);if(b1.n<.03)throw new Error('keine Person');
    /* zweiter Durchgang nur auf der Person: feinere Kante */
    const px=(b1.r-b1.x)*.14+.02,py=(b1.b-b1.y)*.06+.02,X=Math.max(0,b1.x-px)*w|0,Y=Math.max(0,b1.y-py)*h|0,CW=Math.min(w-X,((b1.r-b1.x+2*px)*w)|0),CH=Math.min(h-Y,((b1.b-b1.y+2*py)*h)|0);
    const c=this.cv(CW,CH);c.getContext('2d').drawImage(src,-X,-Y);
    const k=Math.min(1,720/CH),gw=Math.round(CW*k),gh=Math.round(CH*k),g=this.cv(gw,gh),gx=g.getContext('2d',{willReadFrequently:true});gx.drawImage(c,0,0,gw,gh);
    const m2=this.up(await this.mask(seg,c),256,256,gw,gh),gd=gx.getImageData(0,0,gw,gh),L=new Float32Array(gw*gh);for(let i=0;i<L.length;i++)L[i]=(gd.data[i*4]*.3+gd.data[i*4+1]*.59+gd.data[i*4+2]*.11)/255;
    const a=this.guide(L,m2,gw,gh,5,8e-4);for(let i=0;i<a.length;i++){let v=Math.min(1,Math.max(0,(a[i]*.7+m2[i]*.3-.5)/.38));a[i]=v*v*(3-2*v);gd.data[i*4]=gd.data[i*4+1]=gd.data[i*4+2]=255;gd.data[i*4+3]=a[i]*255;}
    gx.putImageData(gd,0,0);
    const P=this.cv(CW,CH),pc=P.getContext('2d');pc.imageSmoothingQuality='high';pc.drawImage(g,0,0,CW,CH);pc.globalCompositeOperation='source-in';pc.drawImage(c,0,0);
    /* gleiche Größe und Mitte in jedem Foto */
    const bb=this.box(a,gw,gh),ganz=Y+bb.b*CH<h*.985&&Y+bb.y*CH>h*.01,W=this.W,H=this.H,bh=(bb.b-bb.y)*CH,s=ganz?H*.9/bh:W/w;
    /* Mitte nach Schultern und Rumpf, nicht nach Armen */
    let sx=0,sn=0;const y0=(bb.y+(bb.b-bb.y)*.18)*gh|0,y1=(bb.y+(bb.b-bb.y)*.5)*gh|0;for(let y=y0;y<y1;y++)for(let x=0;x<gw;x++){sx+=x*a[y*gw+x];sn+=a[y*gw+x];}
    const cx=sn?sx/sn/gw*CW:CW/2,ox=W/2-cx*s,unten=Y+bb.b*CH>=h*.985,oy=ganz?H*.965-bb.b*CH*s:unten?H+2-bb.b*CH*s:Y*s;
    const o=this.cv(W,H),z=o.getContext('2d');z.imageSmoothingQuality='high';z.drawImage(this.wand,0,0,W,H);
    /* weicher Schatten an der Wand */
    const sh=this.cv(W>>2,H>>2),q=sh.getContext('2d');q.filter='blur(9px)';q.drawImage(P,(ox+26)/4,(oy+20)/4,CW*s/4,CH*s/4);q.filter='none';q.globalCompositeOperation='source-in';q.fillStyle='rgba(18,14,10,.5)';q.fillRect(0,0,W,H);z.drawImage(sh,0,0,W,H);
    z.drawImage(P,ox,oy,CW*s,CH*s);
    /* Umriss für den Morph im Zeitraffer, 64 Zeilen: außen links und rechts, dazu der Rumpf ohne die Arme. Alles als Anteil der Bildbreite */
    const um=[],mx=Math.round(cx/CW*gw);for(let k=0;k<64;k++){const y=Math.round(((k+.5)/64*H-oy)/(CH*s)*gh-.5);let l=-1,r=-1,i=-1,j=-1;
      if(y>=0&&y<gh){const da=x=>a[y*gw+x]>.5;for(let x=0;x<gw;x++)if(da(x)){if(l<0)l=x;r=x;}if(l>=0){i=l;j=r;if(da(mx)){for(i=mx;i>l&&da(i-1);)i--;for(j=mx;j<r&&da(j+1);)j++;}}}
      um.push(l<0?null:[l,r+1,i,j+1].map(v=>Math.round((ox+v/gw*CW*s)/W*1e4)/1e4));}
    return {bild:o,ganz,um};
  }
};
