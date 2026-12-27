# Wandelt die Original-PNGs in WebP um und schreibt das Manifest neu.  python3 tools/build_themes.py <Paketordner>
import json,sys,os
from PIL import Image
src=sys.argv[1]; out=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'www')
m=json.load(open(os.path.join(src,'theme-manifest.json')))
key='themes' if 'themes' in m else next(k for k,v in m.items() if isinstance(v,list) and v and 'images' in v[0])
# Bildausschnitt je Welt: "focus" für Vollbild, "band" für den unteren Streifen im Verlauf
P={'sporthalle':('62% 50%','60% 34%'),'wellness':('60% 50%','70% 48%'),'wald':('50% 50%','55% 38%'),'laufbahn':('40% 50%','35% 42%'),'strand':('50% 50%','50% 48%'),'rooftop':('45% 50%','50% 46%'),'berge':('50% 50%','50% 50%')}
total=0
for t in m[key]:
    d=os.path.join(out,'themes',t['id']); os.makedirs(d,exist_ok=True)
    for i in t['images']:
        im=Image.open(os.path.join(src,i['path'])).convert('RGB'); i['path']=i['path'].replace('.png','.webp')
        p=os.path.join(out,i['path']); im.save(p,quality=84,method=6); i['width'],i['height']=im.size; total+=os.path.getsize(p)
        if i['level']==75:
            t['thumb']=f"themes/{t['id']}/thumb.webp"; im.resize((400,round(400*im.height/im.width)),Image.LANCZOS).crop((0,150,400,650)).save(os.path.join(out,t['thumb']),quality=80,method=6)
    # Fünf Etappen: aus den beiden dunkelsten Bildern entsteht das Bild der ersten Etappe, danach 0 bis 100 in Zwanzigern
    a,b=[Image.open(os.path.join(src,'themes',t['id'],n+'.png')).convert('RGB') for n in ('000','025')]
    im=Image.blend(a,b.resize(a.size,Image.LANCZOS),.5); q=f"themes/{t['id']}/012.webp"; im.save(os.path.join(out,q),quality=84,method=6)
    t['images'].insert(1,{'level':0,'path':q,'width':im.width,'height':im.height})
    for k,i in enumerate(t['images']): i['level']=k*20
    # optionale Zusatzbilder: themes/<id>/verlauf.png, menue.png und geschichte.png
    for n in ('verlauf','menue','geschichte'):
        q=os.path.join(src,'themes',t['id'],n+'.png')
        if os.path.exists(q):
            t[n]=f"themes/{t['id']}/{n}.webp"; im=Image.open(q).convert('RGB'); im.thumbnail((1080,2400)); im.save(os.path.join(out,t[n]),quality=84,method=6); total+=os.path.getsize(os.path.join(out,t[n]))
    story_webp=f"themes/{t['id']}/geschichte.webp"
    if os.path.isfile(os.path.join(out,story_webp)): t['geschichte']=story_webp
    t['focus'],t['band']=P[t['id']]
    # Deckkraft der Flächen je Lichtstufe, nur wo der Standard nicht reicht
    if t['id']=='rooftop': t['deck']={'100':.9}
    if t['id']=='sporthalle': t['deck']={'80':.86,'100':.88}
m['levels']=[0,20,40,60,80,100]
json.dump(m,open(os.path.join(out,'theme-manifest.json'),'w'),ensure_ascii=False,indent=1)
print(key,{k:v for k,v in m.items() if k!=key},round(total/1e6,1),'MB')
