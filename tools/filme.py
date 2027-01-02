"""Lässt Nyala auf einem simulierten Android echte Filme bauen und prüft die fertigen MP4-Dateien.
Aufruf: python3 tools/filme.py sporthalle,wellness,…  Alle Angaben in den Filmen sind erfunden."""
import base64, io, json, os, re, subprocess, sys, time

A = 'de.nyala.app.test'
O = 'filme'
ORTE = [] if sys.argv[1] in ('grenzen', 'weiter', 'gesten') else sys.argv[1].split(',')
os.makedirs(O, exist_ok=True)
gut, schlecht = 0, []


def adb(*a, t=120):
    return subprocess.run(['adb', *a], capture_output=True, timeout=t).stdout


def frei():
    """Hängt auf dem langsamen Rechner eine fremde App, liegt ihre Meldung über Nyala. Sie wird beendet, Nyala nie"""
    m = re.search(r'Not Responding: ([\w.]+)', adb('shell', 'dumpsys window | grep mCurrentFocus').decode('utf8', 'replace'))
    if m and not m.group(1).startswith('de.nyala'):
        print('    fremde App hängt, wird beendet:', m.group(1), flush=True); adb('shell', 'am force-stop ' + m.group(1)); time.sleep(2)


def sh(c, t=120):
    if c.startswith('input '): frei()
    return adb('shell', c, t=t).decode('utf8', 'replace')



def ok(was, b, mehr=''):
    global gut
    if b:
        gut += 1
        print('OK  ', was, flush=True)
    else:
        schlecht.append(was)
        print('FEHL', was, str(mehr)[:700], flush=True)


import websocket

S = None
nr = 0


def verbinde():
    """Nur die Test-App lässt sich so fernsteuern, die Fassung für den Play Store nicht"""
    global S
    for _ in range(40):
        pid = sh(f'pidof {A}').strip()
        if pid:
            adb('forward', 'tcp:9333', f'localabstract:webview_devtools_remote_{pid}')
            try:
                import urllib.request
                l = json.load(urllib.request.urlopen('http://127.0.0.1:9333/json', timeout=5))
                u = next(x for x in l if x['type'] == 'page')['webSocketDebuggerUrl']
                S = websocket.create_connection(u, suppress_origin=True, timeout=240)
                return
            except Exception as e:
                f = e
        time.sleep(2)
    raise RuntimeError(f'keine Verbindung: {f!r}')


def js(t, warte=True):
    global nr
    nr += 1
    S.send(json.dumps({'id': nr, 'method': 'Runtime.evaluate', 'params': {'expression': t, 'awaitPromise': warte, 'returnByValue': True}}))
    while True:
        r = json.loads(S.recv())
        if r.get('id') == nr:
            r = r['result']
            if 'exceptionDetails' in r: raise RuntimeError(json.dumps(r['exceptionDetails'])[:400])
            return r['result'].get('value')


def bis(t, sek=240):
    e = time.time() + sek
    while time.time() < e:
        v = js(t)
        if v: return v
        time.sleep(.4)
    return None


# Tippt auf etwas, das es auf der Seite wirklich gibt. aktion() ruft eine Seite auf, die sonst mehrere Tipps braucht
tipp = lambda a, v=None: js(f"(()=>{{const e=[...document.querySelectorAll('[data-a={a}]')].find(x=>{json.dumps(v)}===null||x.dataset.v==={json.dumps(v)});if(!e)return false;e.click();return true}})()")
aktion = lambda a, v='': js(f"(()=>{{const e=document.createElement('button');e.dataset.a={json.dumps(a)};e.dataset.v={json.dumps(v)};document.body.append(e);e.click();e.remove()}})()")
text = lambda: js("document.querySelector('#dlg').innerText")


def bild(name):
    d = adb('exec-out', 'screencap', '-p')
    open(f'{O}/{name}.png', 'wb').write(d)
    try:
        from PIL import Image
        i = Image.open(io.BytesIO(d)).convert('RGB'); i.thumbnail((300, 700)); b = io.BytesIO(); i.save(b, 'JPEG', quality=60)
        print(f'BILD {name} ' + base64.b64encode(b.getvalue()).decode(), flush=True)
    except Exception as e:
        print('   kein Bild', repr(e)[:80])


def daten(ort, ende):
    import datetime as D
    a, z = (D.date(2026, 10, 5), D.date(2026, 12, 27)) if ende else (D.date(2026, 12, 7), D.date(2027, 2, 28))
    log, d = {}, a
    while d <= min(z, D.date(2026, 12, 27)):
        log[str(d)] = {'a': 1, **({'b': 1} if d.weekday() % 2 else {})} if d.weekday() < 5 else {}
        d += D.timedelta(1)
    return dict(v=2, id='A', regel=2, n=12, start=str(a), end=str(z), theme=ort, wofuer={'e': 'laufe ich 5 km am Stück'}, goals=[{'id': 'a', 'k': 3, 'name': 'x', 'week': 5}, {'id': 'b', 'name': 'Zeit draußen', 'week': 2}], runs=[], weeks={}, log=log, pause={}, gruss='2026-12-28', nurZiele=False, foto=False, mass=[{'id': 'gewicht', 'name': 'Gewicht', 'unit': 'kg', 'step': .1, 'on': True, 'vals': [{'d': str(a), 'v': 88.4}, {'d': '2026-12-20', 'v': 85.1}]}], messv=1, finale=str(z), abl={'n': 0, 'last': None, 'used': True}, sp={'da': '2026-12-28', 'next': '2030-01-01'})


def lade(s, sprache='de'):
    js(f"localStorage.setItem('challenge-v1',{json.dumps(json.dumps(s))});localStorage.setItem('nyala-sprache',{json.dumps(sprache)});sessionStorage.setItem('start','1');localStorage.setItem('challenge-v1-ansprache','Alex');setTimeout(()=>location.reload(),50);1")
    time.sleep(3)
    bis("!!document.querySelector('nav')&&!document.querySelector('nav').hidden&&!document.querySelector('#splash')&&!!window.NATIVE?.film", 60)


def oeffne(art, kurz=False):
    if art == 'auftakt':
        # Der kurze Film steht vorn, der eigene liegt dahinter
        aktion('auftaktfilm')
        if not bis("document.querySelector('.gfilm')?.dataset.z==='ende'", 90): raise RuntimeError('Der kurze Auftaktfilm fehlt: ' + str(text())[:200])
        if not kurz: tipp('gabepers'); time.sleep(1.5)
        return
    aktion('bericht'); time.sleep(.6); tipp('film')
    if not bis("!!document.querySelector('.filmw [data-a=filmbau]')", 20): raise RuntimeError('Auswahl fehlt: ' + str(text())[:200])
    # Ambiente und Inhalt liegen hinter „Inhalt ändern“
    tipp('filmauf'); time.sleep(.6)


def innen(name):
    """Persönliche Filme sind gegen Bildschirmfotos gesperrt. Für die Prüfung hebt der Test die Sperre auf"""
    js("NATIVE.geheim(false).then(()=>1)"); time.sleep(2); bild(name)
    return js("(()=>{const c=document.querySelector('.gfilm canvas');if(!c)return 0;const d=c.getContext('2d').getImageData(0,Math.round(c.height*.35),c.width,Math.round(c.height*.2)).data;let m=0;for(let i=0;i<d.length;i+=4)m=Math.max(m,d[i]);return m})()")


def geschenk(name, teil):
    """Ansehen bis zum Schluss, dann erst speichern. Das Video entsteht erst dabei"""
    z = lambda w, n=90: bis(f"document.querySelector('.gfilm')?.dataset.z==='{w}'", n)
    bild(f'g-{name}-1'); ok(name + ': Film beginnt von selbst', z('spielt', 60), text()); time.sleep(6); innen(f'g-{name}-2')
    ok(name + ': Schlussbild steht', z('ende') and js("document.querySelector('.gunten .btn').textContent!==''"), text()); time.sleep(.5); ok(name + ': Der Film ist wirklich zu sehen', innen(f'g-{name}-3') > 200)
    if teil:
        tipp('gabeteil'); time.sleep(1); innen(f'g-{name}-4'); tipp('gabeneutral'); ok(name + ': Fassung ohne persönliche Angaben läuft', z('spielt', 60)); time.sleep(6); bild(f'g-{name}-5'); z('ende'); tipp('gabesave')
    else: tipp('gabesave'); time.sleep(.6); tipp('gabesaveok')


def baue(name, soll, start='filmbau'):
    t = time.time()
    if start == 'geschenk' and name.endswith('kurz'):
        ok(name + ': Der kurze Film ist wirklich zu sehen', innen(f'g-{name}') > 200); k = js("[...document.querySelectorAll('.gunten button')].map(b=>b.dataset.a).join()"); ok(name + ': Teilen, Speichern, Zurück, persönliche Version', k == 'gabeteil,gabesave,back,gabepers', k)
        t = time.time(); tipp('gabesave')
    if start == 'geschenk':
        if not name.endswith('kurz'): geschenk(name, name.endswith('teil')); t = time.time()
        p = js("new Promise(r=>{const l=[],t=setInterval(()=>{const b=document.querySelector('.gunten .fbalken');if(b)l.push(+b.getAttribute('aria-valuenow'));const m=document.querySelector('.gunten .fstand')?.textContent;if(m){clearInterval(t);r({l:[...new Set(l)],src:/gespeichert/.test(m)?'_capacitor_file_'+NATIVE.filmInfo.pfad:'',fehl:m})}},100)})")
        return fertig(name, soll, t, p)
    tipp(start)
    p = js("new Promise(r=>{const l=[],t=setInterval(()=>{const b=document.querySelector('.fbalken');if(b)l.push(+b.getAttribute('aria-valuenow'));const v=document.querySelector('.fbox video'),e=document.querySelector('.filmw .err');if(v||e?.textContent){clearInterval(t);r({l:[...new Set(l)],src:v?.src,fehl:e?.textContent})}},100)})")
    return fertig(name, soll, t, p)


def fertig(name, soll, t, p):
    if not p.get('src'):
        ok(name + ': gebaut', False, p); print(sh('logcat -d -s NyalaFilm MediaCodec CCodec ACodec | tail -20')); return None
    sek = time.time() - t; i = js('NATIVE.filmInfo'); pfad = p['src'].split('_capacitor_file_')[1]
    d = adb('exec-out', 'cat', pfad); z = f'{O}/{name}.mp4'; open(z, 'wb').write(d)
    f = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-count_packets', '-of', 'json', z], capture_output=True).stdout or b'{}')
    s = f.get('streams', []); v = s[0] if s else {}; dauer = float(f.get('format', {}).get('duration', 0))
    print(f"FILM {name} {v.get('codec_name')} {v.get('width')}x{v.get('height')} {v.get('r_frame_rate')} {v.get('nb_read_packets')} Bilder {dauer:.2f}s {len(d)/1e6:.1f} MB Spuren {len(s)} gebaut in {i['ms']/1000:.0f}s, mit Ebenen {sek:.0f}s, Tags {f.get('format',{}).get('tags')}", flush=True)
    if name.endswith('erinnerung-teil'):
        # Farben an vier Stellen kurz vor Schluss, mit beiden üblichen Umrechnungen
        from PIL import Image, ImageStat
        m = {}
        for c in ('bt709', 'bt601'):
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '27', '-i', z, '-frames:v', '1', '-vf', f'scale=in_color_matrix={c}:in_range=tv:out_range=pc,format=rgb24', f'/tmp/{c}.png'])
            i = Image.open(f'/tmp/{c}.png'); m[c] = [[round(w, 1) for w in ImageStat.Stat(i.crop((x, y, x + 200, y + 200))).mean] for x, y in ((100, 420), (800, 420), (300, 1500), (500, 100))]
        print('FARBE', name, v.get('color_space'), v.get('color_range'), v.get('color_primaries'), v.get('color_transfer'), v.get('profile'), m, flush=True)
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', z, '-f', 'null', '-'], capture_output=True).stderr
    ok(name + ': H.264, 9:16, 24 Bilder, stumm, richtige Dauer, fehlerfrei lesbar', len(s) == 1 and v.get('codec_name') == 'h264' and v.get('width') * 16 == v.get('height') * 9 and v.get('r_frame_rate') == '24/1' and -.2 < dauer - soll < 2.6 or soll == 45 and 35 < dauer < 55 and not r, (v.get('width'), dauer, soll, r[:200]))
    ok(name + ': Fortschritt steigt', len(p['l']) > 2 and p['l'] == sorted(p['l']), p['l'])
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(dauer - .2), '-i', z, '-frames:v', '1', f'{O}/{name}-schluss.jpg'])
    k = f'/tmp/{name}.jpg'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', z, '-vf', f'fps={8 if soll == 45 else 6}/{dauer:.2f},scale=180:-1,tile={8 if soll == 45 else 6}x1', '-frames:v', '1', '-q:v', '5', k])
    print(f'BILD film-{name} ' + base64.b64encode(open(k, 'rb').read()).decode(), flush=True)
    return z


print(adb('install', '-r', 'Nyala-Test.apk', t=300).decode().strip())
adb('root'); time.sleep(3); adb('wait-for-device')
sh('settings put global hide_error_dialogs 1'); sh('settings put global auto_time 0'); sh('svc wifi disable'); sh('svc data disable'); sh('date 122810002026.00'); adb('logcat', '-c')
print('Android', sh('getprop ro.build.version.release').strip(), sh('getprop ro.product.cpu.abi').strip())
def anlauf():
    print('    Start', sh(f'am start -W -n {A}/de.nyala.app.MainActivity').replace('\n', ' ')[:300], 'Last', sh('cat /proc/loadavg').strip(), flush=True); time.sleep(6); verbinde(); bis("!!window.NATIVE?.film", 60)


try: anlauf()
except Exception as e:
    # Warum war die App weg? Ein Absturz ist immer ein Fehler. Beendet Android sie, weil der frisch gestartete Emulator überlastet ist, beginnt der Test noch einmal
    l0 = adb('logcat', '-d', '-b', 'all').decode('utf8', 'replace')
    print('    Verbindung weg:', repr(e)[:120], 'Last', sh('cat /proc/loadavg').strip(), 'pid', sh(f'pidof {A}').strip())
    for x in [x for x in l0.split('\n') if re.search(r'FATAL|am_anr|am_kill|am_proc_died|am_crash|ANR in|Reason:|Fatal signal|Killing|has died|OutOfMemory|lowmemorykiller|CPU usage from|TOTAL:', x) and (A in x or re.search(r'Reason:|TOTAL|CPU usage|FATAL|Fatal', x))][:30]: print('     |', x[:260], flush=True)
    ok('Start: kein Absturz der App', not re.search(r'FATAL EXCEPTION[\s\S]{0,300}' + re.escape(A) + r'|Fatal signal[^\n]*nyala|am_crash[^\n]*' + re.escape(A), l0))
    adb('logcat', '-c'); sh(f'am force-stop {A}'); time.sleep(20); anlauf()
try:
    for ort in ORTE:
        for art, modus, soll in (('erinnerung', 'ich', 33), ('erinnerung', 'teil', 28), ('auftakt', 'kurz', 13), ('auftakt', 'ich', 22.5), ('auftakt', 'teil', 22)):
            lade(daten(ort, art == 'erinnerung')); oeffne(art, modus == 'kurz')
            if modus == 'teil' and art == 'erinnerung': tipp('filmmod', 'teil')
            z = baue(f'{ort}-{art}-{modus}', soll, 'geschenk' if art == 'auftakt' else 'filmbau')
            if z and ort == ORTE[0] and modus == 'teil' and art == 'erinnerung':
                time.sleep(1.5); bild('vorschau')
                ok('Vorschau spielt das fertige Video', bis("(()=>{const v=document.querySelector('.fbox video');return v&&v.currentTime>.5&&v.videoWidth})()", 30), js("(()=>{const v=document.querySelector('.fbox video');return [v.currentTime,v.videoWidth,v.error&&v.error.message,v.paused]})()"))
                tipp('filmsave'); ok('Gespeichert wird gemeldet', bis("document.querySelector('.fstand')?.textContent.includes('Video gespeichert')", 60), text())
                l = sh('ls -l /sdcard/Movies/Nyala'); ok('Video liegt in der Galerie', re.search(r'Nyala-Erinnerungsfilm-\d{4}-\d\d-\d\d\.mp4', l), l)
                q = sh('content query --uri content://media/external/video/media --projection _display_name:is_pending:relative_path'); ok('Eintrag ist fertig, nichts halb', 'is_pending=0' in q and 'is_pending=1' not in q, q)
                tipp('filmteil'); time.sleep(4); bild('teilen'); t = sh('dumpsys activity activities | grep -m3 -i "resumed"'); ok('Android zeigt die Auswahl zum Teilen', re.search(r'[Cc]hooser|intentresolver', t), t)
                
                # Das Menü braucht manchmal zwei Mal Zurück. Erst weiter, wenn Nyala wieder vorn ist
                for _ in range(4):
                    if 'MainActivity' in sh('dumpsys activity activities | grep -m1 topResumedActivity'): break
                    sh('input keyevent KEYCODE_BACK'); time.sleep(2)
                ok('Nach dem Abbruch ist die Vorschau noch da, ohne Erfolgsmeldung', js("!!document.querySelector('.fbox video')&&!/geteilt/.test(document.querySelector('.fstand').textContent)"), text())
                n = sh(f'find /data/data/{A}/cache/film -type f 2>/dev/null'); ok('Im Zwischenspeicher liegt nur dieses Video', n.count('\n') == 1 and 'film.mp4' in n, n)
                time.sleep(2); frei(); sh('am start -W -a android.settings.SETTINGS')  # nicht über den Startbildschirm, der hängt hier manchmal minutenlang
                # Android meldet der App erst nach einer Weile, dass sie wirklich im Hintergrund ist
                for _ in range(30):
                    z2 = re.findall(r'ActivityRecord\{[^\n]*' + re.escape(A) + r'[\s\S]*?state=(\w+)', sh('dumpsys activity activities'))
                    if 'STOPPED' in z2[:1]: break
                    time.sleep(1)
                for _ in range(40):
                    if not sh(f'find /data/data/{A}/cache/film -type f 2>/dev/null').strip(): break
                    time.sleep(1)
                print('    Zustand', z2[:2], 'gewartet', _, sh('dumpsys activity activities | grep -A2 -m2 "topResumed\\|Stopping"').strip()[:300]); sh(f'am start -W -n {A}/de.nyala.app.MainActivity'); time.sleep(2)
                ok('Nach dem Verlassen ist die Vorschau weg', bis("!document.querySelector('.fbox')&&/Du hast Nyala verlassen/.test(document.querySelector('#dlg').innerText)", 15), text()); n = sh(f'find /data/data/{A}/cache/film -type f 2>/dev/null'); ok('Und die Datei auch', not n.strip(), n)
                tipp('filmmod', 'teil'); tipp('filmbau'); bis("+(document.querySelector('.fbalken')?.getAttribute('aria-valuenow')||0)>30", 60); tipp('filmhalt'); time.sleep(4); n = sh(f'find /data/data/{A}/cache/film -type f 2>/dev/null'); ok('Abbrechen räumt auf', not n.strip() and js("!!document.querySelector('[data-a=filmbau]')"), n)
            if z and ort == ORTE[0] and modus == 'ich' and art == 'erinnerung':
                tipp('filmteil'); time.sleep(1); bild('hinweis'); f = sh('dumpsys window windows | grep -i -c "SECURE"'); ok('Persönliche Vorschau ist in der App-Übersicht verborgen', int(f.strip() or 0) > 0, f)
    if sys.argv[1] == 'gesten':
        # Echte Berührungen und die echte Zurück-Geste von Android, langsam, abgebrochen und vollendet
        sh('cmd overlay enable-exclusive --category com.android.internal.systemui.navbar.gestural'); sh('settings put global enable_back_animation 1'); time.sleep(8)
        W, H = map(int, re.findall(r'(\d+)x(\d+)', sh('wm size'))[-1]); vorn = lambda: 'MainActivity' in sh('dumpsys activity activities | grep -m1 topResumedActivity')
        lade(daten('wald', False), 'de'); offen = "document.querySelector('#dlg').open"; schub = "document.querySelector('#dlg').style.transform"; reiter = "document.querySelector('#main').className"
        js("window.__z=[];const z0=APP.zug;APP.zug=(p,r)=>{__z.push([p,r]);z0(p,r)};1")
        def zug(rechts, bis_, los=None):
            x = lambda q: int(W - 2 - q * W) if rechts else int(2 + q * W)
            sh(f'input motionevent DOWN {x(0)} {H//2}; ' + ' '.join(f'input motionevent MOVE {x(bis_*k/8)} {H//2};' for k in range(1, 9))); time.sleep(1)
            return x
        def lass(x, q): sh(f'input motionevent MOVE {x(q)} {H//2}; input motionevent UP {x(q)} {H//2}'); time.sleep(2)
        for rechts in (False, True):
            n = 'rechts' if rechts else 'links'
            tipp('view', 'menu') or aktion('view', 'menu'); time.sleep(1.5); aktion('einst'); time.sleep(1.5); js('__z.length=0;1')
            x = zug(rechts, .45); t = js(schub); print('    gemeldet', js('__z.slice(-3)'), js('__z.length'), t); bild(f'zurueck-{n}')
            ok(f'{n}: Android meldet den Fortschritt, die Seite folgt', js('__z.some(q=>q[0]>0)') and t and ('-' in t) == rechts, (js('__z'), t))
            for q in (.3, .15, .03): sh(f'input motionevent MOVE {x(q)} {H//2}')
            lass(x, .01); ok(f'{n}: Abgebrochen, alles bleibt', js(offen) and not js(schub) and not js("!!document.querySelector('.zug-alt,#vorschau,#alt')"), (js(offen), js(schub), js('__z.slice(-2)')))
            x = zug(rechts, .5); lass(x, .5); ok(f'{n}: Vollendet, genau eine Ebene zurück', not js(offen) and js(reiter).startswith('menu') and not js("!!document.querySelector('.zug-alt,#vorschau,#alt')"), (js(offen), js(reiter)))
        tipp('view', 'verlauf') or aktion('view', 'verlauf'); time.sleep(1.5); x = zug(False, .45); bis("+document.querySelector('#main').style.opacity<.6&&document.querySelector('#main').style.opacity!==''", 10); o = js("document.querySelector('#main').style.opacity"); print('    Reiter', o, js('__z.slice(-6)')); bild('zurueck-reiter'); ok('Reiter: Vorschau auf Heute', o and float(o) < 1, o)
        lass(x, .5); ok('Reiter: Heute', js(reiter).startswith('heute') and not js("document.querySelector('#main').style.opacity"), js(reiter))
        # Wochen und Blatt mit echten Berührungen
        tipp('view', 'verlauf') or aktion('view', 'verlauf'); time.sleep(1.5); f = js('devicePixelRatio'); q = js("(()=>{const r=document.querySelector('.eine').getBoundingClientRect();return [r.left,r.top,r.width,r.height]})()"); y = int((q[1] + q[3] / 2) * f)
        # Bei altem WebView rückt Capacitor die Seite unter das Kameraloch
        m = re.search(r'type=statusBars frame=\[0,0\]\[\d+,(\d+)\]', sh('dumpsys window')); oben = int(m.group(1)) if m and H - js('innerHeight') * f > 20 else 0; y += oben; print('    Versatz', oben, H, js('innerHeight') * f); k0 = js("document.querySelector('.ekopf b').textContent")
        sh(f'input swipe {int(W*.3)} {y} {int(W*.8)} {y} 220'); time.sleep(1.2); k1 = js("document.querySelector('.ekopf b').textContent"); ok('Wisch nach rechts: Woche davor', k1 != k0 and js("!!document.querySelector('.wjetzt')"), (k0, k1)); bild('woche')
        sh(f'input swipe {int(W*.8)} {y} {int(W*.3)} {y} 220'); time.sleep(1.2); ok('Wisch nach links: wieder zurück', js("document.querySelector('.ekopf b').textContent") == k0, js("document.querySelector('.ekopf b').textContent"))
        js("[...document.querySelectorAll('.day:not(:disabled)')].at(-1).click();1"); time.sleep(1.2); g = js("(()=>{const r=document.querySelector('.zgriff').getBoundingClientRect(),d=document.querySelector('#dlg');return [r.top,d.offsetHeight,innerHeight]})()"); y0 = int((g[0] + 14) * f) + oben
        sh(f'input swipe {W//2} {y0} {W//2} {int(y0+g[1]*.12*f)} 700'); time.sleep(1); ok('Blatt: kurz gezogen bleibt offen', js(offen), g)
        sh(f'input swipe {W//2} {y0} {W//2} {int(y0+g[1]*.7*f)} 350'); time.sleep(1.2); ok('Blatt: weggezogen ist zu', not js(offen) and js(reiter).startswith('verlauf'), g)
        aktion('view', 'heute'); time.sleep(1.5); x = zug(False, .5); lass(x, .5)
        for _ in range(12):
            time.sleep(1)
            if not vorn(): break
        ok('Heute: Android legt Nyala in den Hintergrund', not vorn())
        # Drei Tasten: Android hat keine Randgeste, das Wischen übernimmt Nyala auf den Unterseiten selbst
        sh(f'am force-stop {A}'); time.sleep(1); anlauf()
        ok('Nyala weiß, dass es vorn ist', js('document.hasFocus()') is True)
        ok('Mit Gesten hält sich Nyala zurück', js('NATIVE.gesten') is True, js('NATIVE.gesten'))
        sh('cmd overlay enable-exclusive --category com.android.internal.systemui.navbar.threebutton'); time.sleep(8); sh(f'am force-stop {A}'); anlauf(); lade(daten('wald', False), 'de'); ok('Drei Tasten erkannt', js('NATIVE.gesten') is False, js('NATIVE.gesten')); f = js('devicePixelRatio')
        def innen_zug(bis_, ms=300): sh(f'input swipe {int(36*f)} {H//2} {int(36*f+bis_*W)} {H//2} {ms}'); time.sleep(1.5)
        aktion('view', 'menu'); time.sleep(1.5); aktion('einst'); time.sleep(1.5); innen_zug(.08, 900); ok('Kurz gewischt: Seite bleibt', js(offen) and not js(schub), js(schub)); innen_zug(.6); ok('Weit gewischt: genau eine Ebene zurück', not js(offen) and js(reiter).startswith('menu'), (js(offen), js(reiter)))
        aktion('view', 'heute'); time.sleep(1); innen_zug(.6); ok('Auf Heute passiert nichts', js(reiter).startswith('heute') and vorn(), js(reiter)); aktion('story'); time.sleep(1.5); sh('input keyevent KEYCODE_BACK'); time.sleep(1.5); ok('Zurück-Taste schließt die Geschichte', not js(offen) and vorn()); bild('drei-tasten')
    elif sys.argv[1] == 'weiter':
        # Nyala weitergeben: jeder Ort, jede Sprache, Bild, Film und Text. Eingetragen sind private Angaben, die nirgends auftauchen dürfen
        vorn = lambda: 'MainActivity' in sh('dumpsys activity activities | grep -m1 topResumedActivity')
        def zurueck():
            for _ in range(5):
                if vorn(): return True
                sh('input keyevent KEYCODE_BACK'); time.sleep(2)
            return vorn()
        waehler = lambda: re.search(r'[Cc]hooser|intentresolver', sh('dumpsys activity activities | grep -m3 -i "resumed"'))
        WE = ('sporthalle', 'wellness', 'wald', 'laufbahn', 'strand', 'rooftop', 'berge')
        for l, ort in zip(('de', 'de', 'de', 'en', 'fr', 'es', 'it'), WE):
            lade(daten('sporthalle', False), l); stand = js("localStorage['challenge-v1']")
            if ort == 'sporthalle': tipp('view', 'menu') or aktion('view', 'menu'); time.sleep(1.5); bild('w-mehr')
            aktion('weitergeben'); time.sleep(1)
            if ort == 'sporthalle':
                bild('w-seite'); ok('Link ist gesperrt, solange es keine Store-Seite gibt', js("document.querySelector('[data-a=wglink]').disabled"))
            else: tipp('wgort'); time.sleep(.5); tipp('wgwahl', ort); time.sleep(.5)
            tipp('wgbild'); ok(f'{l} {ort}: Bild steht', bis("document.querySelector('.fbox img')?.naturalWidth===1080", 60)); time.sleep(1)
            if ort in ('sporthalle', 'strand'): bild(f'w-bild-{l}')
            tipp('wgsave'); ok(f'{l} {ort}: Bild gespeichert', bis("document.querySelector('.fstand')?.textContent.length>3", 60) and js("!document.querySelector('.err')"), text())
            print('    Meldung:', js("document.querySelector('.fstand')?.textContent")); q = sh('ls -t /sdcard/Pictures/Nyala'); n = q.split('\n')[0].strip(); f = f'{O}/bild-{ort}-{l}.jpg'
            r = subprocess.run(['adb', 'pull', f'/sdcard/Pictures/Nyala/{n}', f], capture_output=True); d = open(f, 'rb').read() if os.path.isfile(f) else b''
            if len(d) < 1000: print('    Galerie:', q[:300], r.stderr[:200], r.stdout[:200], d[:80], sh('content query --uri content://media/external/images/media --projection _display_name:is_pending:relative_path:_size')[:500])
            try:
                from PIL import Image
                i = Image.open(io.BytesIO(d)); ok(f'{l} {ort}: JPG in der Galerie, 1080 × 1920', i.size == (1080, 1920) and i.format == 'JPEG' and n.startswith('Nyala-Einladung-'), (i.size, n)); ok(f'{l} {ort}: gespeicherte Datei gleicht der Vorschau', len(d) == js("fetch(document.querySelector('.fbox img').src).then(r=>r.blob()).then(b=>b.size)"))
            except Exception as e: ok(f'{l} {ort}: JPG lesbar', False, repr(e))
            if ort == 'sporthalle':
                tipp('wgteil'); time.sleep(4); bild('w-teilen-bild'); ok('Android zeigt die Auswahl für das Bild', waehler()); ok('Zurück in der Vorschau ohne Erfolgsmeldung', zurueck() and js("!!document.querySelector('.fbox img')&&!document.querySelector('.fstand').textContent"), text())
                js("NATIVE.textTeilen('Nyala Probe').then(()=>1)"); time.sleep(4); bild('w-teilen-text'); ok('Android zeigt die Auswahl für Text', waehler()); zurueck()
            aktion('back'); time.sleep(.6)
            z = baue(f'weiter-{ort}-{l}', 13, 'wgfilm')
            if ort in ('sporthalle', 'strand'): time.sleep(5); bild(f'w-film-{l}')
            if z and ort == 'sporthalle':
                tipp('wgsave'); ok('Film gespeichert', bis("document.querySelector('.fstand')?.textContent.includes('Film gespeichert')", 60), text()); ok('Film liegt in der Galerie', 'Nyala-Einladung-' in sh('ls /sdcard/Movies/Nyala'))
                tipp('wgteil'); time.sleep(4); ok('Android zeigt die Auswahl für den Film', waehler()); ok('Film-Vorschau bleibt', zurueck() and js("!!document.querySelector('.fbox video')"))
            aktion('back'); time.sleep(1); ok(f'{l} {ort}: Challenge unverändert', js("localStorage['challenge-v1']") == stand); n = sh(f'find /data/data/{A}/cache/film -type f 2>/dev/null'); ok(f'{l} {ort}: Zwischenspeicher leer', not n.strip(), n)
        sh('wm size 720x1280'); sh('wm density 320'); time.sleep(4); verbinde()
        lade(daten('sporthalle', False), 'fr'); aktion('view', 'menu'); time.sleep(1.5); js("document.querySelector('[data-a=weitergeben]').scrollIntoView({block:'center'})"); time.sleep(1); bild('w-klein-mehr'); aktion('weitergeben'); time.sleep(1); bild('w-klein-seite'); tipp('wgbild'); bis("!!document.querySelector('.fbox img')", 60); time.sleep(1); bild('w-klein-bild'); aktion('back'); time.sleep(.5); baue('weiter-klein', 13, 'wgfilm'); time.sleep(2); bild('w-klein-film')
        sh('wm size reset'); sh('wm density reset')
    elif not ORTE:
        # Grenzfälle: fünf Sprachen, alles eingeschaltet, Fotos, fünf Vorhaben, schwierige Texte, kleiner Film
        def fotos():
            js("(async()=>{const d=await new Promise(o=>{const r=indexedDB.open('challenge-fotos',1);r.onupgradeneeded=()=>r.result.createObjectStore('f',{keyPath:'id'});r.onsuccess=()=>o(r.result)});for(const [i,t,c] of [[1,'2026-10-06','#8a6'],[2,'2026-12-20','#68a']]){const k=document.createElement('canvas');k.width=900;k.height=1200;const x=k.getContext('2d');x.fillStyle=c;x.fillRect(0,0,900,1200);x.fillStyle='#fff';x.font='200px sans-serif';x.fillText('Bild '+i,180,640);const b=await new Promise(r=>k.toBlob(r,'image/jpeg',.9));await new Promise(o=>{const q=d.transaction('f','readwrite');q.objectStore('f').put({id:'p'+i,date:t,at:i,blob:b});q.oncomplete=o})}d.close()})()")
        lange = ['Mit den Jungs in den Wald', 'Früh schlafen gehen', 'Ohne Handy frühstücken', 'Dehnen', 'Wasser trinken']
        ziele = {'de': 'möchte ich mit meinen Kindern den ganzen Tag draußen sein', 'en': 'I run 5 km without stopping', 'fr': 'Je veux marcher chaque jour.', 'es': 'más energía 🏃🏽', 'it': 'السلام عليكم'}
        fotos()
        for l, ort in zip(('de', 'en', 'fr', 'es', 'it'), ('wald', 'rooftop', 'berge', 'strand', 'wellness')):
            s = daten(ort, True); s['wofuer'] = {'e': ziele[l]}; s['foto'] = True
            s['goals'] = [{'id': f'g{i}', 'name': n, 'week': 2} for i, n in enumerate(lange)]
            s['log'] = {t: {f'g{i}': 1 for i in range(5)} for t in s['log']}
            lade(s, l); oeffne('erinnerung')
            n = js("[...document.querySelectorAll('[data-a=filmopt]')].map(e=>e.dataset.v+':'+e.getAttribute('aria-checked')).join()")
            ok(f'{l}: Ziel und Vorhaben an, Name, Werte und Fotos aus', n == 'ziel:true,vorh:true,name:false,werte:false,fotos:false', n)
            for o in ('name', 'werte', 'fotos'): tipp('filmopt', o); time.sleep(.3)
            z = baue(f'{l}-alles', 45)
            if z and l == 'de':
                tipp('filmteil'); time.sleep(1); t = text(); ok('Vor dem Teilen steht genau, was drin ist', 'Im Film: dein Name, deine Wochen, dein Ziel, deine Vorhaben, Messwerte, Fotos' in t, t); aktion('back'); time.sleep(.5)
                tipp('filmgross'); time.sleep(1.5); ok('Große Ansicht füllt den Bildschirm', (lambda m: m and m[0] < 1 and m[1] < 1 and abs(m[2] - m[4]) < 2 and abs(m[3] - m[5]) < 2)(js("(()=>{const r=document.querySelector('.fbox.gross')?.getBoundingClientRect();return r&&[Math.abs(r.left),Math.abs(r.top),r.width,r.height,document.documentElement.clientWidth,document.documentElement.clientHeight]})()")), js("(()=>{const b=document.querySelector('.fbox'),r=b?.getBoundingClientRect();return [b?.className,r?.left,r?.top,r?.width,r?.height,innerWidth,innerHeight,visualViewport.height]})()")); bild('gross'); fokus = sh('dumpsys window | grep -m2 mCurrentFocus'); sh('input keyevent KEYCODE_BACK'); g1 = bis("!!document.querySelector('.fbox:not(.gross) video')", 25)
                if not g1: print('    Zurück kam nicht an', fokus, sh('dumpsys window | grep -m2 mCurrentFocus')); sh('input keyevent KEYCODE_BACK')
                ok('Zurück verkleinert, die Vorschau bleibt', bis("!!document.querySelector('.fbox:not(.gross) video')", 25), js("[document.querySelector('.fbox')?.className,document.querySelector('#dlg').className,document.querySelector('#dlg').open].join()"))
        # Der persönliche Auftaktfilm zeigt jedes Vorhaben, auch wenn es viele sind
        s = daten('sporthalle', False); s['goals'] = [{'id': f'g{i}', 'name': n, 'week': 2} for i, n in enumerate(lange + ['Lesen', 'Spazieren gehen'])]; lade(s); oeffne('auftakt'); baue('viele-auftakt', 33.5, 'geschenk')
        print('   ', sh(f'cd /data/data/{A}/files; touch film-klein; chown $(stat -c %u:%g .) film-klein; chcon $(stat -c %C .) film-klein; ls -laZ film-klein 2>&1').strip()[:400])
        lade(daten('sporthalle', True)); oeffne('erinnerung'); tipp('filmmod', 'teil'); z = baue('klein-teilen', 28)
        b = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', z or ''], capture_output=True).stdout.decode().strip(); ok('Ausweg auf 720 × 1280 funktioniert', b == '720,1280', b)
        bild('klein')
        # Speichern über die Dateiauswahl, der Weg für Android 8 und 9
        sh(f'cd /data/data/{A}/files; rm -f film-klein; touch film-waehler; chown $(stat -c %u:%g .) film-waehler; chcon $(stat -c %C .) film-waehler; rm -rf /sdcard/Download/Nyala*')
        auswahl = lambda: 'documentsui' in sh('dumpsys activity activities | grep -m1 topResumedActivity').lower()
        def warte(f, n=20):
            for _ in range(n):
                if f(): return True
                time.sleep(1)
            return False
        tipp('filmsave'); ok('Dateiauswahl öffnet sich', warte(auswahl)); time.sleep(2); bild('waehler')
        for _ in range(4):
            if not auswahl(): break
            sh('input keyevent KEYCODE_BACK'); warte(lambda: not auswahl(), 12); time.sleep(2)
        time.sleep(2); ok('Abbruch: keine Meldung, keine Datei, Vorschau bleibt', js("document.querySelector('.fstand').textContent==='' && !!document.querySelector('.fbox video')") and not sh('find /sdcard/Download -name "Nyala*"').strip(), text())
        if not js("!!document.querySelector('.fbox video')"): lade(daten('sporthalle', True)); oeffne('erinnerung'); tipp('filmmod', 'teil'); baue('waehler-neu', 28)
        tipp('filmsave'); warte(auswahl); time.sleep(3); sh('uiautomator dump /sdcard/w.xml'); x = sh('cat /sdcard/w.xml')
        m = re.search(r'text="(?:SAVE|Save)"[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', x)
        if m: a = list(map(int, m.groups())); sh(f'input tap {(a[0]+a[2])//2} {(a[1]+a[3])//2}')
        ok('Gespeichert über die Dateiauswahl', m and bis("document.querySelector('.fstand')?.textContent.includes('Video gespeichert')", 40), text())
        f = sh('find /storage/emulated/0/ -name "Nyala-*.mp4" -newer /storage/emulated/0/w.xml 2>/dev/null').split('\n')[0].strip(); subprocess.run(['adb', 'pull', f, f'{O}/waehler.mp4'], capture_output=True)
        b = subprocess.run(['ffprobe', '-v', 'error', '-count_packets', '-show_entries', 'stream=codec_name,nb_read_packets', '-of', 'csv=p=0', f'{O}/waehler.mp4'], capture_output=True).stdout.decode().strip(); ok('Diese Datei lässt sich öffnen', b.startswith('h264,') and int(b.split(',')[1] or 0) > 600, (f, b, sh('ls -lR /storage/emulated/0/Download /storage/emulated/0/Movies')[:400]))
        # Beendet Android die App genau beim Speichern: Fertiges bleibt, Halbes verschwindet
        def marke(n): sh(f'cd /data/data/{A}/files; rm -f film-waehler ende-vor ende-nach' + (f'; touch {n}; chown $(stat -c %u:%g .) {n}; chcon $(stat -c %C .) {n}' if n else ''))
        def neu(): sh(f'am start -W -n {A}/de.nyala.app.MainActivity'); time.sleep(4); verbinde(); bis("!!document.querySelector('nav')&&!document.querySelector('nav').hidden&&!document.querySelector('#splash')&&!!window.NATIVE?.film", 60); time.sleep(2)
        eintraege = lambda: re.findall(r'_display_name=(\S+), is_pending=(\d)', sh('content query --uri "content://media/external/video/media?includePending=1" --projection _display_name:is_pending'))
        for wo in ('ende-nach', 'ende-vor'):
            if not js("!!document.querySelector('.fbox video')"): lade(daten('sporthalle', True)); oeffne('erinnerung'); tipp('filmmod', 'teil'); baue(f'abbruch-{wo}', 28)
            marke(wo); vorher = sh('ls /sdcard/Movies/Nyala').split(); js("setTimeout(()=>document.querySelector('[data-a=filmsave]').click(),50);1")
            for _ in range(30):
                time.sleep(1)
                if not sh(f'pidof {A}').strip(): break
            ok(f'{wo}: App ist mitten im Speichern beendet', not sh(f'pidof {A}').strip()); marke(''); mitte = eintraege(); neu(); time.sleep(3); jetzt = sh('ls /sdcard/Movies/Nyala').split(); mehr = sorted(set(jetzt) - set(vorher)); print('    ', wo, mitte[-2:], mehr, eintraege()[-2:])
            if wo == 'ende-nach':
                subprocess.run(['adb', 'pull', '/sdcard/Movies/Nyala/' + (mehr[0] if mehr else 'x'), f'{O}/ende.mp4'], capture_output=True); b = subprocess.run(['ffprobe', '-v', 'error', '-count_packets', '-show_entries', 'stream=nb_read_packets', '-of', 'csv=p=0', f'{O}/ende.mp4'], capture_output=True).stdout.decode().strip(); ok('Der fertige Film bleibt und lässt sich öffnen', len(mehr) == 1 and b.isdigit() and int(b) > 600, (mehr, b))
            else: ok('Der halbe Eintrag ist weg', not mehr and all(p == '0' for _, p in eintraege()), (mehr, eintraege()))
        # Gleich nach dem Start etwas erzeugen, während noch alte Reste aufgeräumt werden
        g = 0
        for k in range(5):
            sh(f'am force-stop {A}; for i in 1 2 3 4 5 6; do mkdir -p /data/data/{A}/cache/film/alt$i; dd if=/dev/zero of=/data/data/{A}/cache/film/alt$i/e.png bs=1M count=4 2>/dev/null; done; chown -R $(stat -c %u:%g /data/data/{A}/files) /data/data/{A}/cache/film; chcon -R $(stat -c %C /data/data/{A}/files) /data/data/{A}/cache/film')
            sh(f'am start -n {A}/de.nyala.app.MainActivity'); time.sleep(1.5); verbinde()
            r = js("(async()=>{for(let i=0;i<200&&!window.NATIVE?.bild;i++)await new Promise(r=>setTimeout(r,20));const c=document.createElement('canvas');c.width=1080;c.height=1920;c.getContext('2d').fillRect(0,0,9,9);const b=await new Promise(r=>c.toBlob(r,'image/jpeg',.9));try{await NATIVE.bild(b);await new Promise(r=>setTimeout(r,1200));return await NATIVE.filmSave('Nyala-Einladung-2026-12-28.jpg')?'gut':'?'}catch(e){return 'FEHL '+e.message}})()")
            g += r == 'gut'; time.sleep(1); alt = sh(f'ls /data/data/{A}/cache/film').split(); print('    Kaltstart', k, r, alt)
        ok('Direkt nach dem Start entsteht nichts Kaputtes, alte Reste sind weg', g == 5 and not [x for x in alt if x.startswith('alt')], (g, alt))
except Exception as e:
    ok('Durchlauf', False, repr(e))
log = adb('logcat', '-d').decode('utf8', 'replace'); open(f'{O}/protokoll.txt', 'w').write(log)
ok('Kein Absturz', not re.search(r'FATAL EXCEPTION[\s\S]{0,300}' + re.escape(A) + '|ANR in ' + re.escape(A), log))
ok('Keine Texte aus dem Film im Protokoll', not re.search(r'laufe ich 5 km|Zeit draußen', log))
print(f'{gut} OK, {len(schlecht)} FEHL', schlecht)
sys.exit(1 if schlecht else 0)
