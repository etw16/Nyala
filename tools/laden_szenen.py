"""Die acht Szenen für die Screenshots im Play Store. Alle Angaben sind erfunden. Benutzt von tools/ladenbilder.py"""
import datetime as D, json
HEUTE = D.date(2027, 1, 15)
SPRACHEN = {'de': 'de-DE', 'en': 'en-GB', 'es': 'es-ES', 'fr': 'fr-FR', 'it': 'it-IT'}


def stand(ort, **mehr):
    """Fünf Vorhaben mit zusammen 20 Lichtern pro Woche, Beginn am 14. Dezember. Diese Woche brennen 17, es fehlen drei"""
    a = D.date(2026, 12, 14); g = [('a', 0, 3), ('b', 3, 5), ('c', 5, 5), ('d', 6, 4), ('e', 11, 3)]
    # je Woche und Vorhaben die abgehakten Tage, 0 ist Montag
    W = [['024', '01345', '0236', '125', '35'], ['135', '01246', '02345', '0246', '125'], ['14', '0235', '1345', '036', '2'], ['026', '01234', '12456', '1356', '024'], ['024', '0123', '0123', '013', '134']]
    log = {}
    for w, z in enumerate(W):
        for (i, _, _), t in zip(g, z):
            for d in t: log.setdefault(str(a + D.timedelta(7 * w + int(d))), {})[i] = 1
    v = lambda l: [{'d': str(a + D.timedelta(n)), 'v': x} for n, x in l]
    s = dict(v=2, id='A', regel=2, n=12, start=str(a), end=str(a + D.timedelta(83)), theme=ort, wofuer=1,
             goals=[{'id': i, 'k': k, 'name': 'x', 'week': n} for i, k, n in g], runs=[], weeks={}, log=log, pause={}, gruss='2027-01-11',
             nurZiele=False, foto=False, messv=1, genau=True, mtag=None, abl={'n': 0, 'last': None, 'used': True}, sp={'da': '2027-01-14', 'next': '2030-01-01'},
             mass=[{'id': 'gewicht', 'on': True, 'vals': v([(0, 78.4), (5, 78.7), (10, 78.1), (16, 78.3), (21, 77.8), (26, 77.9), (31, 77.4)])},
                   {'id': 'stimmung', 'on': True, 'vals': v([(0, 2), (6, 3), (13, 3), (20, 4), (27, 3), (31, 4)])}])
    s.update(mehr); return s


klick = lambda q: f"(()=>{{const e=document.querySelector({json.dumps(q)});if(!e)throw Error('fehlt: '+{json.dumps(q)});e.click();return 1}})()"
rufe = lambda a, v='': f"(()=>{{const e=document.createElement('button');e.dataset.a={json.dumps(a)};e.dataset.v={json.dumps(v)};document.body.append(e);e.click();e.remove();return 1}})()"
# Name, gespeicherter Stand, weitere Merker, Schritte, woran man die fertige Seite erkennt
SZENEN = [
    ('01-heute', stand('sporthalle'), {}, [], "!!document.querySelector('.platz')"),
    ('02-ambiente', None, {'challenge-v1-licht': '1'}, [rufe('ambiente'), klick('.welten [data-v=wald]')], "!!document.querySelector('[data-a=ankommen]')"),
    ('03-mein-ort', None, {'challenge-v1-licht': '1', 'challenge-v1-ort': '{"ort":"wellness","lauf":null}'}, [], "!!document.querySelector('[data-a=losort]')"),
    ('04-verlauf', stand('berge'), {}, [klick('nav [data-v=verlauf]')], "!document.querySelector('#main .lage')"),
    # Nur Gewicht, damit unten keine Zeile angeschnitten ist. Die Geschichte vom Rooftop passt aus „Mein Ort“ in allen fünf Sprachen ganz ins Bild
    ('05-koerper', stand('strand', mass=[{**stand('strand')['mass'][0], 'vals': stand('strand')['mass'][0]['vals'][:5]}]), {}, [klick('nav [data-v=koerper]')], "document.querySelectorAll('#main [data-a]').length>1"),
    ('06-geschichte', None, {'challenge-v1-licht': '1', 'challenge-v1-ort': '{"ort":"rooftop","lauf":null}'}, [rufe('story')], "!!document.querySelector('.story-hero')"),
    ('07-wochenrueckblick', stand('laufbahn'), {}, [rufe('neuewoche')], "!!document.querySelector('.rueckb')"),
    ('08-film', stand('wald'), {}, [rufe('auftaktfilm')], "document.querySelector('.gfilm')?.dataset.z==='ende'"),
]


def lade(sprache, s, merker):
    m = {'nyala-sprache': sprache, **merker, **({'challenge-v1': json.dumps(s)} if s else {})}
    return f"localStorage.clear();sessionStorage.clear();for(const [k,v] of Object.entries({json.dumps(m)}))localStorage.setItem(k,v);sessionStorage.setItem('start','1');setTimeout(()=>location.reload(),50);1"


FERTIG = "!!window.APP&&!document.querySelector('#splash')&&document.readyState==='complete'"
BILDER = "document.fonts.ready.then(()=>Promise.all([...document.images].filter(i=>i.loading!=='lazy').map(i=>i.decode().catch(()=>0)))).then(()=>1)"
# Sitzt alles im Bild? Gemeldet wird Text, der über den Rand läuft oder abgeschnitten ist
RAND = "(()=>{const r=[],W=innerWidth,H=innerHeight;for(const e of document.querySelectorAll('h1,h2,h3,p,button,a,span')){if(!e.offsetParent||!e.textContent.trim()||e.closest('.sr,[inert]')||e.classList.contains('sr'))continue;const q=e.getBoundingClientRect();if(!q.width||q.bottom<0||q.top>H)continue;if(q.right>W+1||q.left<-1||e.scrollWidth>e.clientWidth+2&&getComputedStyle(e).overflowX==='hidden')r.push(e.textContent.trim().slice(0,40))}return r})()"
