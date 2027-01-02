"""Bedient Nyala auf einem simulierten Android wie ein Mensch und prüft, was nur dort zu prüfen ist.
Läuft auf GitHub (siehe .github/workflows/bau.yml). Die App ist dort englisch, das Netz ist aus."""
import io, json, os, re, subprocess, sys, time
import xml.etree.ElementTree as ET

A = 'de.nyala.app.test'
START = A + '/de.nyala.app.MainActivity'
O = 'probelauf'
os.makedirs(O, exist_ok=True)
gut, schlecht, nr = 0, [], 0


def adb(*a, t=60):
    try:
        return subprocess.run(['adb', *a], capture_output=True, timeout=t).stdout.decode('utf8', 'replace')
    except subprocess.TimeoutExpired:
        return ''


def frei():
    """Hängt auf dem langsamen Rechner eine fremde App, liegt ihre Meldung über Nyala. Sie wird beendet, Nyala nie"""
    m = re.search(r'Not Responding: ([\w.]+)', adb('shell', 'dumpsys window | grep mCurrentFocus'))
    if m and not m.group(1).startswith('de.nyala'):
        print('    fremde App hängt, wird beendet:', m.group(1), flush=True); adb('shell', 'am force-stop ' + m.group(1)); time.sleep(2)


def sh(c, t=60):
    if c.startswith('input '): frei()
    return adb('shell', c, t=t)



def bild(name):
    global nr
    nr += 1
    with open(f'{O}/{nr:02d}-{name}.png', 'wb') as f:
        f.write(subprocess.run(['adb', 'exec-out', 'screencap', '-p'], capture_output=True).stdout)
    # Kleine Fassung ins Protokoll, damit man den Lauf auch ohne Herunterladen ansehen kann
    try:
        import base64, io
        from PIL import Image
        im = Image.open(f'{O}/{nr:02d}-{name}.png').convert('RGB'); im.thumbnail((300, 700)); b = io.BytesIO(); im.save(b, 'JPEG', quality=55)
        print(f'BILD {nr:02d}-{name} ' + base64.b64encode(b.getvalue()).decode(), flush=True)
    except Exception as e:
        print('   kein kleines Bild:', repr(e)[:80])


def baum():
    for _ in range(4):
        sh('uiautomator dump /sdcard/u.xml')
        x = adb('exec-out', 'cat', '/sdcard/u.xml')
        try:
            return list(ET.fromstring(x[x.index('<?xml'):]).iter('node'))
        except (ValueError, ET.ParseError):
            time.sleep(1)
    return []


def name(n):
    a, b = n.get('text') or '', n.get('content-desc') or n.get('hint') or ''
    return a if not b or a == b else (a + ' ' + b).strip()


kasten = lambda n: [int(z) for z in re.findall(r'\d+', n.get('bounds'))]
texte = lambda: [name(n) for n in baum() if name(n)]


def finde(muster, warte=12, rolle=False):
    ende = time.time() + warte
    while True:
        b = baum(); fremd = next((name(n) for n in b if re.search(r"isn.t responding", name(n))), '')
        if fremd and 'Nyala' not in fremd:
            # Eine andere App des langsamen Rechners hängt. Mit Nyala hat das nichts zu tun
            w = next((kasten(n) for n in b if name(n) == 'Wait'), None)
            if w: print('   fremde Meldung weggetippt:', fremd); sh(f'input tap {(w[0] + w[2]) // 2} {(w[1] + w[3]) // 2}'); time.sleep(3); ende += 20; continue
        for n in b:
            x0, y0, x1, y1 = kasten(n)
            if re.search(muster, name(n), re.I | re.S) and x1 - x0 > 4 and y1 - y0 > 4:
                return [x0, y0, x1, y1]
        if time.time() > ende:
            return None
        if rolle:
            sh('input swipe 500 1500 500 900 300')
        time.sleep(1)


def tipp(muster, warte=12, rolle=False, pause=1.2):
    n = finde(muster, warte, rolle)
    if n is None:
        print('   nicht gefunden:', muster, '| zu sehen:', texte()[:30])
        return False
    # Während eine Ansicht wechselt, meldet Android die Leiste kurz an falscher Stelle. Erst tippen, wenn sie zweimal gleich steht
    for _ in range(4):
        if muster not in (r'^More$', r'^Today$', r'^Body$'): break
        time.sleep(.6); m = finde(muster, 3)
        if m == n and n[1] > 1200: break
        n = m or n
    x0, y0, x1, y1 = n
    print('   tipp', muster[:30], (x0 + x1) // 2, (y0 + y1) // 2)
    sh(f'input tap {(x0 + x1) // 2} {(y0 + y1) // 2}')
    time.sleep(pause)
    return True


def ok(was, bedingung, mehr=''):
    global gut
    if bedingung:
        gut += 1
        print('OK  ', was, flush=True)
    else:
        schlecht.append(was)
        print('FEHL', was, str(mehr)[:600], flush=True)
        bild('FEHL')


def teil(was, f):
    """Ein Abschnitt darf scheitern, ohne die anderen mitzureißen"""
    print('---', was, flush=True)
    if adb('get-state').strip() != 'device':
        print('Der Emulator ist weg. Das sagt nichts über die App'); print(f'{gut} OK, {len(schlecht)} FEHL', schlecht); os._exit(3)
    try:
        f()
    except Exception as e:
        ok(was, False, repr(e))


zurueck = lambda: (sh('input keyevent KEYCODE_BACK'), time.sleep(1))
def starten(): sh(f'am start -W -n {START}'); time.sleep(4)
def heim(): sh('input keyevent KEYCODE_HOME'); time.sleep(1.5)
def uhr(z): sh(f'date {z}'); time.sleep(2)
wecker = lambda: [l.strip() for l in sh('dumpsys alarm').split('\n') if A in l and 'RTC_WAKEUP' in l]
def nachrichten():
    d = sh('dumpsys notification --noredact')
    return [b for b in re.split(r'NotificationRecord\(', d)[1:] if A in b[:200]]
def neuesHeute():
    for _ in range(5):
        if finde(r'^Today$', 1) and not finde(r'^(Back|Cancel)$', 0): break
        zurueck()
    tipp(r'^Today$', 4)


def einrichten():
    sh(f'am start -W -n {START}'); time.sleep(1); bild('start'); time.sleep(6); bild('startseite')
    if int(sh('getprop ro.build.version.sdk') or 0) < 33 and finde(r'System WebView', 8):
        ok('Zu altes WebView: Die App sagt, was zu tun ist', True); print(f'{gut} OK, 0 FEHL'); os._exit(0)
    # Erster Start: Name, dann ohne Zutun fünf Seiten Einführung, dann die Ortsauswahl
    ok('Erster Start: Die Einführung beginnt von selbst', finde(r'This is about you', 40) and not finde(r'^Skip introduction$', 1) and not finde(r'^Set up a challenge$', 0), texte()); bild('tour-1')
    tipp(r'^Next$'); time.sleep(1); bild('tour-2'); sh(f'am force-stop {A}'); starten(); ok('Beendet mitten in der Einführung: geht an derselben Stelle weiter', finde(r'Small steps', 30), texte())
    tipp(r'^Next$'); time.sleep(1); bild('tour-3'); tipp(r'^Next$'); ok('Vierte Seite: die Haltung', finde(r'An app that lets you go', 8), texte()); time.sleep(1); bild('tour-haltung'); tipp(r'^Next$'); ok('Letzte Seite führt zum Ort', finde(r'^Choose a place$', 8) and finde(r'Not for others', 5), texte()); bild('tour-5')
    tipp(r'^Choose a place$'); ok('Ortsauswahl', finde(r'^Choose your place$', 10) and finde(r'^Set up a challenge$', 8) and finde(r'^Take a moment$', 4) and not finde(r'^Get to know Nyala$', 0), texte()); time.sleep(1); bild('ortsauswahl')
    zurueck(); ok('Zurück: letzte Seite der Einführung', finde(r'Not for others', 8), texte()); tipp(r'^Choose a place$'); finde(r'^Set up a challenge$', 8)
    sh(f'am force-stop {A}'); starten(); time.sleep(4); ok('Nächster Start: keine zweite Einführung, keine alte Startseite', finde(r'^Set up a challenge$', 25) and not finde(r'This is about you|^Choose a place$', 0), texte())
    tipp(r'^Take a moment$'); ok('Mein Ort', finde(r'room for you here', 12) and finde(r'^Take a breather$', 4) and finde(r'^Body$', 3) and not finde(r'^History$', 1), texte()); time.sleep(1); bild('mein-ort')
    tipp(r'^Take a breather$'); ok('Auszeit: ein Tipp, dann zurück', tipp(r'^I.ll do it$', 10) and finde(r'room for you here', 8), texte())
    sh(f'am force-stop {A}'); starten(); time.sleep(5); ok('Nach dem Neustart weiter Mein Ort', finde(r'room for you here', 25), texte())
    tipp(r'^More$'); ok('Mehr ohne Challenge', finde(r'^About Nyala', 6) and finde(r'^Support Nyala$', 2) and not finde(r'^Goal and actions|^Get to know Nyala$|^Help', 1), texte()); bild('mein-ort-mehr'); zurueck()
    for m in (r'^Start a challenge$', r'^Next$'): tipp(m, 15)
    ok('Zwei Vorhaben gewählt', tipp(r'^Workout') and tipp(r'^No alcohol')); bild('vorhaben')
    tipp(r'^Next$'); time.sleep(1); bild('ziel'); ok('Challenge gestartet', tipp(r'^Start without a goal$', 15)); gruss = finde(r'(hall is ready|time for you here|path starts here|track is yours|beach is waiting|room for you up here|path lies ahead)', 3); bild('begruessung'); print('   Begrüßung gesehen:', bool(gruss))
    ok('Direkt danach Heute, ohne Film und ohne Frage', finde(r'Workout.*this week 0 of', 10) and not finde(r'gentle reminder of your actions|^(Later|Pause|Show controls|Let.s go)$', 1), texte()); time.sleep(5); ok('Die Begrüßung ist von selbst gegangen', not finde(r'(hall is ready|time for you here|path starts here|track is yours|beach is waiting|room for you up here|path lies ahead)', 0), texte()); bild('heute')
    sh(f'am force-stop {A}'); starten(); time.sleep(5); ok('Nach hartem Beenden: dieselbe Challenge, keine Frage vor dem ersten Häkchen', finde(r'Workout.*this week 0 of', 25) and not finde(r'gentle reminder of your actions', 1), texte())
    ok('Heute zeigt beide Vorhaben', finde(r'Workout.*this week 0 of', 15) and finde(r'No alcohol.*this week 0 of', 5), texte())


def raumhell():
    """Mittlere Helligkeit des Raumbilds unter dem Kopf und über den Vorhaben"""
    from PIL import Image, ImageStat
    r = subprocess.run(['adb', 'exec-out', 'screencap', '-p'], capture_output=True, timeout=30).stdout
    i = Image.open(io.BytesIO(r)).convert('L'); w, h = i.size
    return round(ImageStat.Stat(i.crop((0, int(h * .2), w, int(h * .42)))).mean[0], 2)


def abhaken():
    time.sleep(2); vor = raumhell()
    ok('Abhaken', tipp(r'Workout.*this week 0 of') and finde(r'Workout.*this week 1 of', 6), texte()); time.sleep(1); an = raumhell(); bild('ein-licht')
    ok('Das erste Licht ist zu sehen', an > vor + .3, (vor, an)); tipp(r'Workout.*this week 1 of'); finde(r'Workout.*this week 0 of', 6); time.sleep(1); aus = raumhell(); ok('Zurückgenommen: wieder so dunkel wie vorher', abs(aus - vor) < .4, (vor, an, aus))
    tipp(r'Workout.*this week 0 of'); ok('Wieder abgehakt', finde(r'Workout.*this week 1 of', 6), texte()); print('   Raum', vor, an, aus)
    sh(f'am force-stop {A}'); starten(); time.sleep(3)
    ok('Spätere Rückkehr nach dem ersten Häkchen: Die Figur fragt nach der Erinnerung', finde(r'gentle reminder of your actions', 20), texte()); bild('erinnerungsfrage')
    ok('Nein, danke führt zu Heute, kein Film', tipp(r'^No, thanks$') and finde(r'Workout.*this week 1 of', 10) and not finde(r'^(Later|Pause|Show controls)$', 2), texte())
    sh(f'am force-stop {A}'); starten(); time.sleep(3); ok('Die Frage kommt nicht wieder, kein Hinweis auf die Auszeit', not finde(r'moment to breathe|gentle reminder', 4), texte())
    ok('Häkchen nach hartem Beenden noch da', finde(r'Workout.*this week 1 of', 15), texte()); bild('nach-neustart')


def auftaktfilm():
    # Der freiwillige Film aus der Geschichte der Figur: kurz, mit der persönlichen Version dahinter
    ok('Geschichte der Figur', tipp(r'^Read the story: ', 20)); ok('Mein Auftaktfilm läuft', tipp(r'^My opening film$', 8) and finde(r'^(Pause|Show controls)$', 40), texte()); time.sleep(4); bild('kurzfilm')
    ok('Am Ende Teilen, Speichern und die persönliche Version', finde(r'^Watch personal version$', 40) and finde(r'^Share$', 2) and finde(r'^Save$', 2), texte()); bild('kurzfilm-ende')
    zurueck(); ok('Zurück schließt den Film', finde(r'^My opening film$', 8), texte()); neuesHeute()


def zurueckTaste():
    tipp(r'^More$'); time.sleep(1); bild('mehr'); tipp(r'^Settings'); ok('Einstellungen offen', finde(r'Reminders', 6), texte())
    zurueck(); ok('Zurück schließt nur die Seite', finde(r'^More$', 5) and finde(r'^Settings', 3), texte())
    zurueck(); ok('Zurück führt zu Heute', finde(r'Workout.*this week', 6), texte())
    zurueck(); ok('Danach geht die App in den Hintergrund', A not in sh('dumpsys activity activities | grep -m1 topResumedActivity')); starten()


def erinnerungen():
    tipp(r'^More$'); tipp(r'^Settings'); tipp(r'^Adjust reminders'); tipp(r'^In the evening')
    ok('Android fragt nach der Erlaubnis', finde(r'Allow .*send you notifications', 10), texte()); bild('erlaubnis')
    tipp(r'^Allow$'); time.sleep(2); bild('erinnerungen'); zurueck(); zurueck(); time.sleep(2)
    ok('Wecker ist gestellt', wecker(), sh('dumpsys alarm | grep -i nyala | head -5'))
    heim(); sh(f'am kill {A}'); ok('App ist beendet', bis(lambda: (sh(f'am kill {A}'), not sh(f'pidof {A}').strip())[1]))
    uhr('122919592026.30')
    n = []
    for _ in range(40):
        n = nachrichten()
        if n: break
        time.sleep(8)
    ok('Erinnerung kommt bei beendeter App', n, (sh('date'), wecker()))
    if not n: starten(); time.sleep(3); return
    ok('Zwei Knöpfe zum Abhaken', 'Workout' in n[0] and 'No alcohol' in n[0], n[0][:900])
    ok('Auf dem Sperrbildschirm ohne Namen', re.search(r'vis=PRIVATE', n[0]) and 'publicVersion' in n[0], n[0][:900])
    sh('cmd statusbar expand-notifications'); time.sleep(3); bild('nachricht')
    if not finde(r'^No alcohol$', 3): tipp(r'^Expand$', 4)
    ok('Abhaken in der Nachricht', tipp(r'^No alcohol$', 8), texte()); time.sleep(2); bild('nachricht-abgehakt')
    ok('Nachricht bestätigt das Häkchen', finde(r'Ticked off: No alcohol', 6), texte())
    sh('cmd statusbar collapse'); starten(); time.sleep(3); bild('nach-nachricht')
    ok('Häkchen aus der Nachricht zählt', finde(r'No alcohol.*this week 1 of', 15), texte())
    heim(); starten(); ok('Es zählt nur einmal', finde(r'No alcohol.*this week 1 of', 10), texte())
    ok('Nachricht ist weggeräumt', not nachrichten())


def sicherung():
    neuesHeute(); tipp(r'^More$'); tipp(r'^Settings'); tipp(r'^Back up, restore, reset', rolle=True); bild('daten')
    tipp(r'^(Back up|Export|Save).*file', 6) or tipp(r'file', 4); tipp(r'^Save backup file$', 8); time.sleep(2); bild('ablageort')
    ok('Android fragt nach dem Ort', tipp(r'^SAVE$', 15), texte()); time.sleep(4)
    f = sh('ls /sdcard/Download/').split()
    ok('Datei liegt im Ordner', any('nyala' in x for x in f), f)
    j = [x for x in f if 'nyala' in x]
    if not j: return
    try: d = json.loads(adb('exec-out', 'cat', '/sdcard/Download/' + j[0]))
    except ValueError as e: d = None; print(e)
    ok('Sicherung ist lesbar und vollständig', d and len(d['S']['goals']) == 2 and len(d['S']['log']) >= 2, d and d['S'].get('log'))
    neuesHeute(); tipp(r'^No alcohol.*this week', 6); tipp(r'^More$'); tipp(r'^Settings'); tipp(r'^Back up, restore, reset', rolle=True)
    tipp(r'Replaces', 6); time.sleep(3); bild('auswahl')
    ok('Sicherung auswählbar', tipp(r'^nyala', 15), texte()); time.sleep(2); bild('ersetzen')
    ok('Nachfrage vor dem Ersetzen', tipp(r'^Replace data$', 10), texte()); ok('Sicherung wiederhergestellt', finde(r'Backup restored', 10), texte())
    neuesHeute(); ok('Stand wie in der Datei', finde(r'No alcohol.*this week 1 of', 8), texte())


def messtag():
    """Auf „Körper“ zur Messtag-Seite. Beim ersten Mal steht ein Hinweis davor"""
    neuesHeute(); tipp(r'^Body$'); r = tipp(r'^Open measurement day$', 8); time.sleep(1)
    if finde(r'^Just for you', 2): bild('nur-fuer-dich'); tipp(r'^Next$')
    return r


def kamera():
    neuesHeute(); tipp(r'^Body$'); time.sleep(1); bild('koerper-leer'); ok('Fotos und Messwerte ist erreichbar', tipp(r'^Photos and measurements$', 8), texte()); time.sleep(1); tipp(r'^Photo$', 6); tipp(r'^Weight', 6); bild('messwerte'); print('   zu sehen:', texte())
    ok('Dein Messtag steht in einer Zeile', tipp(r'^(Every Sunday|No measurement day set yet)', 6, rolle=True), texte()); time.sleep(1); t = time.strptime(sh('date +%Y-%m-%d').strip(), '%Y-%m-%d'); tag = time.strftime('%A', t); print('   heute', tag); tipp(f'^{tag}$', 6); time.sleep(1); bild('messtag-wahl'); tipp(r'^Done$', 5)
    ok('Messtag öffnet sich mit dem Hinweis', messtag() and finde(r'^Take a photo', 8), texte()); bild('messtag')
    tipp(r'^Take a photo', 8); ok('Android fragt nach der Kamera', tipp(r'While using the app', 12, pause=2), texte())
    # Erscheint die Frage gerade erst, geht der erste Tipp manchmal ins Leere
    if finde(r'While using the app', 1): tipp(r'While using the app', 2)
    time.sleep(5); bild('kamera'); ok('Timer steht auf fünf Sekunden', finde(r'Timer 5 s', 4), texte())
    aktiv = lambda: re.search(r'Client Package Name: ' + re.escape(A), sh('dumpsys media.camera')) is not None
    ok('Kamera läuft', aktiv(), sh('dumpsys media.camera | head -30')); heim(); time.sleep(2)
    ok('Im Hintergrund ist die Kamera aus', bis(lambda: not aktiv())); starten(); time.sleep(3)
    ok('Beim Zurückkehren läuft sie wieder', aktiv()); zurueck(); time.sleep(2); ok('Nach Zurück ist sie aus', not aktiv()); ok('Zurück im Messtag, noch nichts gespeichert', finde(r'^Take a photo', 6), texte())


def leisteDa():
    z = [l.strip() for l in sh('dumpsys window').split('\n') if re.search(r'type=statusBars', l) and 'visible=' in l]
    return None if not z else any('visible=true' in l for l in z)


def statusleiste():
    """Oben ausgeblendet, wo ein Bild die Seite trägt, sonst da. Unten bleibt immer alles beim System"""
    neuesHeute(); time.sleep(2); bild('heute-ohne-leiste'); logo = finde(r'Take a breather|Take a moment|Nyala:', 5); print('   Logo', logo, 'Leiste', leisteDa(), [l.strip()[:160] for l in sh('dumpsys window').split('\n') if 'type=statusBars' in l][:3])
    ok('Heute: Statusleiste ausgeblendet', bis(lambda: leisteDa() is False, 6), leisteDa())
    tipp(r'^More$'); time.sleep(1.5); ok('Mehr: Statusleiste ausgeblendet', bis(lambda: leisteDa() is False, 6), leisteDa()); bild('mehr-ohne-leiste')
    sh('input swipe 540 2 540 700 250'); time.sleep(.6); print('   nach dem Wisch', leisteDa()); bild('leiste-nach-wisch'); ok('Ein Wisch verlässt Nyala nicht', A in sh('dumpsys activity activities | grep -m1 topResumedActivity'))
    sh('cmd statusbar expand-notifications'); time.sleep(2); sh('cmd statusbar collapse'); time.sleep(2); ok('Nach den Benachrichtigungen wieder ausgeblendet', bis(lambda: leisteDa() is False, 8), leisteDa())
    heim(); starten(); ok('Nach der Rückkehr ausgeblendet', bis(lambda: leisteDa() is False, 6), leisteDa())
    neuesHeute(); time.sleep(1.5); ok('Wieder Heute: ausgeblendet, Logo am selben Platz', bis(lambda: leisteDa() is False, 6) and finde(r'Take a breather|Take a moment|Nyala:', 5) == logo, (leisteDa(), logo))


def fotowahl():
    """Ein Bild über die Fotoauswahl von Android, ohne eine einzige Medienberechtigung. Ein altes Bild zählt am Messtag nicht"""
    from PIL import Image, ImageDraw
    i = Image.new('RGB', (3000, 4000), (120, 110, 100)); ImageDraw.Draw(i).ellipse((1100, 500, 1900, 3600), fill=(200, 170, 140)); i.save('/tmp/probe.jpg', quality=90); sh('mkdir -p /sdcard/Pictures')
    def waehle(alt):
        t = int(sh('date +%s')) - (9 * 86400 if alt else 60); os.utime('/tmp/probe.jpg', (t, t)); n = 'alt' if alt else 'neu'
        sh('rm -f /sdcard/Pictures/probe*'); adb('push', '-a', '/tmp/probe.jpg', f'/sdcard/Pictures/probe-{n}.jpg'); sh('content call --uri content://media --method scan_volume --arg external_primary'); time.sleep(5)
        messtag(); tipp(r'^(Take a|Change) photo', 8); time.sleep(2); ok(f'Auswahl geöffnet ({n})', tipp(r'^Choose from gallery$', 8), texte()); time.sleep(5); bild(f'fotoauswahl-{n}')
        o = sh('dumpsys activity activities | grep -m1 topResumedActivity').strip(); print('   Auswahl:', o, texte()[:14]); ok('Galerie ohne zusätzliche Berechtigung', A not in o and 'permission' not in o.lower(), o)
        b = finde(r'(Photo|Image|Media) taken|^Photo\b.*20\d\d|probe', 12)
        if b is None:
            k = [kasten(x) for x in baum() if x.get('clickable') == 'true']; k = [x for x in k if 150 < x[2] - x[0] < 700 and 150 < x[3] - x[1] < 700]; b = k[0] if k else None
        ok(f'Bild steht zur Wahl ({n})', b, texte()[:30])
        if b is None: zurueck(); return False
        sh(f'input tap {(b[0] + b[2]) // 2} {(b[1] + b[3]) // 2}'); time.sleep(3); tipp(r'^(Done|Add.*|Select)$', 2); return True
    if waehle(True):
        time.sleep(3); bild('foto-alt'); ok('Altes Bild wird abgelehnt', finde(r'isn.t from today|Is this photo from today', 15) and not finde(r'^Use it$', 0), texte()); print('   gemeldet:', texte()[:12])
        for _ in range(3):
            if finde(r'^Today$', 1): break
            zurueck()
    if not waehle(False): return
    if finde(r'Is this photo from today', 3): print('   Android nennt kein Datum'); tipp(r'^Yes, it')
    ok('Bild kommt in Nyala an', finde(r'Without concrete wall|concrete|^Use it$', 25), texte()); time.sleep(6); bild('foto-gewaehlt')
    r = sh(f'find /data/data/{A}/cache/fotowahl -type f 2>/dev/null'); ok('Zwischendatei ist wieder weg', not r.strip(), r)
    # Das Freistellen rechnet auf dem Gerät. Ohne Grafikkarte dauert es hier lange
    t = time.time(); ok('Hintergrund ausgetauscht', bis(lambda: not finde(r'Replacing the background', 0), 240), texte()); print('   Freistellen: %.0f s' % (time.time() - t)); bild('foto-wand')
    ok('Foto liegt im Entwurf', tipp(r'^Use it$', 20, rolle=True) and finde(r'^Change photo', 20), texte()); bild('messtag-foto')
    n = finde(r'Weight in kg', 4)
    if n is None:
        # Manche WebView-Fassungen nennen das leere Feld nicht. Es steht links neben der Einheit
        n = finde(r'^kg$', 4); n = n and [n[0] - 190, n[1], n[0] - 20, n[3]]
    ok('Feld für das Gewicht', n, texte())
    if n: sh(f'input tap {n[2] - 30} {(n[1] + n[3]) // 2}'); time.sleep(1.5); ok('Zahlentastatur offen', tastatur()); sh('input text 85.7'); time.sleep(1); bild('gewicht-tastatur')
    if not tipp(r'^Done$', 4): zurueck(); tipp(r'^Done$', 6)
    ok('Alles zusammen gespeichert, am Messtag noch zu berichtigen', finde(r'^Edit measurements', 10) and finde(r'85.7 kg|85.7', 15) and finde(r'^Next measurement day', 6) and not finde(r'^Open measurement day$', 0), texte()); bild('koerper-foto')
    # Berichtigen: dasselbe Datum, neuer Wert, kein zweiter Eintrag
    tipp(r'^Edit measurements', 6, rolle=True); time.sleep(1.5); n = finde(r'Weight in kg', 4)
    if n is None: n = finde(r'^kg$', 4); n = n and [n[0] - 190, n[1], n[0] - 20, n[3]]
    ok('Berichtigen öffnet das Formular', n and finde(r'^Change photo', 6) and not finde(r'^Not today$', 0), texte()); bild('berichtigen')
    if n:
        sh(f'input tap {n[2] - 30} {(n[1] + n[3]) // 2}'); time.sleep(1); sh('input keyevent --longpress $(printf "67 %.0s" $(seq 8))'); time.sleep(.5); sh('input text 85.2'); time.sleep(1)
        if not tipp(r'^Done$', 4): zurueck(); tipp(r'^Done$', 6)
        ok('Berichtigter Wert steht da', finde(r'85.2', 12) and not finde(r'85.7', 0), texte())
    sh(f'am force-stop {A}'); starten(); time.sleep(5); tipp(r'^Later$', 3); neuesHeute(); tipp(r'^Body$'); ok('Nach dem Neustart kein zweiter Messtag', finde(r'^Next measurement day', 10) and not finde(r'^Open measurement day$', 0), texte())


def haptik():
    v = lambda: sh('dumpsys vibrator_manager 2>/dev/null || dumpsys vibrator').count(A)
    neuesHeute(); a = v(); tipp(r'No alcohol.*this week'); time.sleep(1); b = v(); tipp(r'No alcohol.*this week'); time.sleep(1); print('   Einträge im Vibrationsprotokoll', a, b, v())


def tastatur(): return 'mInputShown=true' in sh('dumpsys input_method')


def eingaben():
    # Neues Vorhaben mit offener Tastatur
    neuesHeute(); tipp(r'^More$'); tipp(r'^Goal and actions'); bild('ziele'); ok('Ziele als Liste', finde(r'Your actions', 4) and finde(r'Workout.*days a week', 4), texte())
    tipp(r'^Add an action'); tipp(r'^Your own action'); tipp(r'What will you do', 5); time.sleep(1.5); ok('Tastatur offen', tastatur())
    sh('input text Violin'); time.sleep(1); bild('neues-vorhaben'); ok('Speichern neben der Tastatur erreichbar', tipp(r'^Save$', 6, rolle=False) or (zurueck(), tipp(r'^Save$', 4))[1], texte())
    time.sleep(1); ok('Vorhaben steht in der Liste', finde(r'Violin.*3 days a week', 6), texte()); neuesHeute()


def bis(f, sek=15):
    # Der Emulator ist mal schnell, mal langsam: nachfragen statt feste Zeit abwarten
    ende = time.time() + sek
    while not f():
        if time.time() > ende: return False
        time.sleep(1)
    return True


def hell():
    from PIL import Image, ImageStat
    r = subprocess.run(['adb', 'exec-out', 'screencap', '-p'], capture_output=True, timeout=30).stdout
    i = Image.open(io.BytesIO(r)).convert('L'); w, h = i.size
    return [round(ImageStat.Stat(i.crop(k)).mean[0]) for k in ((0, 0, w, h // 24), (0, h // 24, w, h * 23 // 24), (0, h * 23 // 24, w, h))]


def flaechen():
    # Kalter und warmer Start: nie eine helle Fläche. Auch mit drei Tasten unten
    heim(); sh(f'am force-stop {A}'); time.sleep(1); sh(f'am start -n {START}'); k = []
    for _ in range(10): k.append(hell())
    j = next((i for i, x in enumerate(k) if x[1] < 60), len(k)); print('   Kaltstart', k); ok('Kaltstart bleibt dunkel', j <= 3 and all(x[1] < 75 for x in k[j:]), k)
    heim(); sh(f'am start -n {START}'); k = [hell() for _ in range(6)]; j = next((i for i, x in enumerate(k) if x[1] < 60), len(k)); print('   Rückkehr', k); ok('Rückkehr bleibt dunkel', j <= 2 and all(x[1] < 75 for x in k[j:]), k)
    sh('cmd overlay enable com.android.internal.systemui.navbar.threebutton'); time.sleep(6); starten(); finde(r'^Today$', 20); bild('drei-tasten')
    u = finde(r'^Today$', 4); h = int(re.findall(r'(\d+)x(\d+)', sh('wm size'))[-1][1]); ok('Drei Tasten verdecken die Leiste nicht', u and u[3] <= h - 60, (u, h)); sh('cmd overlay enable com.android.internal.systemui.navbar.gestural'); time.sleep(3)


def neustart():
    neuesHeute(); heim(); adb('reboot'); time.sleep(20)
    adb('wait-for-device', t=240)
    for _ in range(60):
        if sh('getprop sys.boot_completed').strip() == '1': break
        time.sleep(3)
    for _ in range(20):
        time.sleep(4)
        if wecker(): break
    ok('Wecker steht nach dem Neustart des Geräts wieder', wecker(), sh('dumpsys alarm | grep -i nyala | head'))
    sh('input keyevent 82'); netzAus(); starten(); time.sleep(5); ok('Daten nach dem Neustart da', finde(r'Workout.*this week', 25), texte())


def verweigert():
    neuesHeute(); heim(); sh(f'pm revoke {A} android.permission.POST_NOTIFICATIONS'); time.sleep(1); starten(); time.sleep(3)
    tipp(r'^More$'); tipp(r'^Settings'); tipp(r'^Adjust reminders'); tipp(r'^In the evening'); tipp(r'^In the evening')
    ok('Ablehnen möglich', tipp(r'^Don.t allow$', 10), texte()); time.sleep(1); bild('verweigert')
    ok('Hinweis statt stillem Einschalten', finde(r'turned off|switched off|not allowed|off for', 6), texte())


def grosseSchrift():
    heim(); sh('settings put system font_scale 1.0'); starten(); neuesHeute()
    nav = lambda: [kasten(n) for n in baum() if name(n) in ('Today', 'History', 'Body', 'More')]
    bild('schrift-100'); sh('settings put system font_scale 2.0'); time.sleep(3); sh(f'am force-stop {A}'); starten(); time.sleep(5); finde(r'^More$', 15); bild('schrift-200')
    k = sorted(nav()); print('   Leiste', k, [(name(n), kasten(n)) for n in baum()][-14:]); ok('Vier Reiter, nichts überlagert', len({tuple(x) for x in k}) >= 4 and all(a[2] <= b[0] + 6 or a[:1] == b[:1] or b[2] <= a[2] for a, b in zip(k, k[1:])), k)
    ok('Vorhaben erreichbar', finde(r'Workout.*this week', 8), texte())
    tipp(r'^More$'); time.sleep(1); bild('mehr-200'); tipp(r'^Place\b', rolle=True); time.sleep(1); bild('ort-200'); tipp(r'Caretaker', 5, rolle=True); time.sleep(1); bild('geschichte-200')
    ok('Geschichte offen', finde(r'The Caretaker', 6), texte()); sh('settings put system font_scale 1.0')


def schriftWechsel():
    """Schriftgröße und Navigation ändern, während Nyala offen ist. Android baut die Ansicht dabei neu auf"""
    neuesHeute()
    for g in ('2.0', '1.0', '2.0', '1.0'):
        sh(f'settings put system font_scale {g}'); time.sleep(5)
    sh('cmd overlay enable com.android.internal.systemui.navbar.threebutton'); time.sleep(5); sh('cmd overlay enable com.android.internal.systemui.navbar.gestural'); time.sleep(5)
    starten(); ok('Nach dem Wechsel der Schriftgröße steht alles noch da', finde(r'Workout.*this week', 25), texte())


def folge():
    """Eine Challenge für später planen, während die alte läuft. Am Starttag geht es direkt zu Heute, ohne Film und ohne zweite Frage"""
    # Nach dem Neustart des Geräts muss adb wieder root sein, sonst lässt sich die Uhr nicht stellen
    adb('root'); time.sleep(4); adb('wait-for-device'); sh('settings put global auto_time 0'); heim(); uhr('123010002026.00'); starten(); time.sleep(8); neuesHeute()
    tipp(r'^More$'); tipp(r'^Challenge dates'); tipp(r'^Start a new challenge$', 8, rolle=True); time.sleep(1); tipp(r'^Start a new challenge$', 2); print('   zu sehen:', texte())
    tipp(r'^Start\b(?! challenge).*|\d+/\d+/20\d\d|.*[Dd]ate picker.*', 8); time.sleep(2); bild('folge-kalender'); print('   Kalender:', texte())
    if not finde(r'(^|\s)0?4 January 2027', 1): tipp(r'^Next month$', 6)
    ok('Starttag in der Zukunft gewählt', tipp(r'(^|\s)0?4 January 2027', 6) and tipp(r'^(Set|OK)$', 6), texte()); bild('folge')
    ok('Die alte Challenge läuft weiter', finde(r'goes on until', 6), texte()); tipp(r'^Start challenge$', 6); time.sleep(2)
    neuesHeute(); ok('Beim Planen kein Film', not finde(r'^(Later|Pause|Show controls)$', 5), texte())
    heim(); sh(f'am force-stop {A}'); uhr('010409002027.00'); ok('Uhr steht auf dem Starttag', sh('date +%F').strip() == '2027-01-04', sh('date')); starten()
    ok('Am Starttag: gleich Heute, ohne Film und ohne zweite Frage', finde(r'this week 0 of', 40) and not finde(r'gentle reminder|^(Later|Pause|Show controls)$', 3), texte()); bild('folge-start')
    neuesHeute(); ok('Heute zeigt die neue Challenge', finde(r'this week 0 of', 15), texte())


def rueckblicke():
    """Der Wochenrückblick an allen sieben Orten, wie er wirklich erscheint: Ort wählen, eine Woche weiter, öffnen"""
    if int(sh('getprop ro.build.version.sdk') or 0) < 36: return
    for k, (ort, tag) in enumerate((('Sports hall', '0111'), ('Spa', '0118'), ('Forest', '0125'), ('Running track', '0201'), ('Beach', '0208'), ('Rooftop', '0215'), ('Mountains', '0222'))):
        neuesHeute(); tipp(r'^More$'); tipp(r'^Place\b', rolle=True); time.sleep(1)
        if not k: print('   Orte:', texte())
        ok('Ort gewählt: ' + ort, tipp('^' + ort, 6) and tipp(r'^Apply$', 6), texte()); time.sleep(1); heim(); sh(f'am force-stop {A}'); uhr(tag + '09002027.00'); starten()
        ok('Rückblick: ' + ort, finde(r'^On to a new week$', 30), texte()); time.sleep(1); bild('rueckblick-' + ort.lower().replace(' ', '-')); tipp(r'^On to a new week$')


def zuruecksetzen():
    ablage = lambda: sh(f'cat /data/data/{A}/shared_prefs/nyala.xml')
    # Nach dem Neustart des Geräts braucht der Test wieder seine Rechte, sonst liest er nichts und alles sähe leer aus
    adb('root'); time.sleep(4); adb('wait-for-device'); heim(); sh(f'pm grant {A} android.permission.POST_NOTIFICATIONS'); starten(); neuesHeute()
    tipp(r'^More$'); tipp(r'^Settings'); tipp(r'^Adjust reminders')
    for _ in range(3):
        if wecker(): break
        tipp(r'^In the evening'); time.sleep(4)
    neuesHeute(); time.sleep(2); print('   vorher', len(ablage()), wecker()); ok('Vor dem Zurücksetzen ist ein Wecker gestellt', wecker())
    ok('Vor dem Zurücksetzen kennt Android den Plan', 'Workout' in ablage() or 'Violin' in ablage(), ablage()[:300])
    tipp(r'^More$'); tipp(r'^Settings'); tipp(r'^Back up, restore, reset', rolle=True); tipp(r'^Reset', 8, rolle=True); time.sleep(1); bild('zuruecksetzen')
    ok('Zurücksetzen bestätigt', tipp(r'^Delete all app data', 8), texte()); time.sleep(2.5); sh(f'kill -9 $(pidof {A})'); time.sleep(2); a = ablage()
    ok('Danach sofort beendet: Android hat keinen Text mehr', not re.search(r'Workout|alcohol|Violin|name="(?:plan|haken|zuletzt)"', a) or re.search(r'name="plan">\[\]<', a) and not re.search(r'Workout|alcohol|Violin', a), a[:500])
    ok('Kein Wecker, keine Nachricht', not wecker() and not nachrichten()); n = sh(f'find /data/data/{A}/cache/film /data/data/{A}/cache/teilen -type f 2>/dev/null'); ok('Keine Filmreste', not n.strip(), n)
    starten(); # Je nachdem, ob die Namenserklärung vor dem harten Beenden schon durch war, kommt danach die Ortsauswahl oder die Startseite
    ok('Beginnt von vorn', finde(r'This is about you|^Set up a challenge$', 45), texte())


def geschuetzt():
    d = sh(f'dumpsys package {A}')
    r = sorted(set(re.findall(r'android\.permission\.[A-Z_]+', d.split('requested permissions:')[1].split('install permissions:')[0])))
    ok('Nur die erklärten Berechtigungen', set(r) <= {'android.permission.' + x for x in ('INTERNET', 'CAMERA', 'POST_NOTIFICATIONS', 'RECEIVE_BOOT_COMPLETED', 'VIBRATE', 'USE_BIOMETRIC')}, r)
    print('   ', r); ok('Keine Datensicherung durch Google', 'ALLOW_BACKUP' not in d, re.findall(r'(?:pkgFlags|flags)=\[.*?\]', d))


def verkehr():
    """Bytes je Kennung laut Android, gesendet und empfangen"""
    sh('cmd netstats force-update; dumpsys netstats --poll'); d = sh('dumpsys netstats detail', t=90); s, u = {}, None
    for z in d.split('Xt stats:')[-1].split('\n'):
        m = re.search(r'\buid=(-?\d+) .*tag=(0x[0-9a-f]+)', z)
        if m: u = int(m[1]) if m[2] == '0x0' else None
        elif 'ident=' in z: u = None
        m = re.search(r'\brb=(\d+).*\btb=(\d+)', z)
        if m and u is not None: s[u] = s.get(u, 0) + int(m[1]) + int(m[2])
    return s


def netzverkehr():
    """Mit eingeschaltetem Netz einmal durch die App: Sendet oder lädt Nyala etwas? Der Aufruf der Shell ist die Gegenprobe, dass die Zählung stimmt"""
    if int(sh('getprop ro.build.version.sdk') or 0) < 35: return
    k = int((re.search(r'uid:(\d+)', sh(f'cmd package list packages -U {A}')) or [0, 0])[1]); sh(f'am force-stop {A}'); sh('svc wifi enable; svc data enable'); time.sleep(20); vor = verkehr()
    print('   Netz da:', sh('ping -c 3 -W 5 10.0.2.2 | tail -2').strip()); sh('for i in 1 2 3; do echo hallo | nc -w 2 10.0.2.3 53; done', t=40)
    starten(); time.sleep(6)
    for _ in range(8):
        if finde(r'^Take a moment$', 2): break
        tipp(r'^(Next|Choose a place)$', 6); time.sleep(1.5)
    tipp(r'^Take a moment$', 6); time.sleep(2)
    for r in ('Body', 'More', 'Today'): tipp(f'^{r}$', 6); time.sleep(3)
    time.sleep(45); nach = verkehr(); netzAus()
    print('   Kennung', k, 'Nyala:', nach.get(k, 0) - vor.get(k, 0), 'Bytes. Alle anderen zusammen:', sum(nach.values()) - sum(vor.values()) - nach.get(k, 0) + vor.get(k, 0), '· gezählte Kennungen', len(nach)); bild('netz')


def netzAus(): sh('svc wifi disable'); sh('svc data disable'); time.sleep(2)


adb('root'); time.sleep(3); adb('wait-for-device'); adb('logcat', '-c')
# Hängt auf dem langsamen Rechner eine Google-App, darf ihre Meldung nicht im Weg stehen. Abstürze von Nyala stehen im Protokoll
sh('settings put global hide_error_dialogs 1')
print(sh('getprop ro.build.version.release').strip(), sh('dumpsys webviewupdate | grep -m1 "Current WebView"').strip())
print(adb('install', '-r', 'Nyala-Test.apk', t=180).strip())
netzAus(); sh('settings put global auto_time 0'); uhr('122810002026.00'); print(sh('date').strip())
for was, f in (('Einrichten', einrichten), ('Abhaken', abhaken), ('Auftaktfilm', auftaktfilm), ('Zurück', zurueckTaste), ('Erinnerungen', erinnerungen), ('Sicherung', sicherung), ('Kamera', kamera), ('Statusleiste', statusleiste), ('Fotoauswahl', fotowahl), ('Haptik', haptik), ('Eingaben', eingaben), ('Start und Leisten', flaechen), ('Große Schrift', grosseSchrift), ('Schriftwechsel', schriftWechsel), ('Berechtigungen', geschuetzt)):
    teil(was, f)
log = adb('logcat', '-d', t=120)
teil('Neustart', neustart)
teil('Verweigerte Erlaubnis', verweigert)
teil('Folge-Challenge', folge)
teil('Rückblicke', rueckblicke)
teil('Zurücksetzen', zuruecksetzen)
teil('Netzverkehr', netzverkehr)
log += adb('logcat', '-d', t=120)
open(f'{O}/protokoll.txt', 'w').write(log)
ok('Kein Absturz', not re.search(r'FATAL EXCEPTION[\s\S]{0,300}' + re.escape(A) + r'|ANR in ' + re.escape(A), log))
z = [l for l in log.split('\n') if 'destroyed WebView' in l]; ok('Kein Aufruf an eine abgebaute Ansicht', not z, z[:6])
fehler = [l for l in log.split('\n') if 'chromium' in l and re.search(r'Uncaught|Refused to|ERROR:CONSOLE', l)]
ok('Keine Fehler in der Web-App', not fehler, fehler[:6])
print(f'{gut} OK, {len(schlecht)} FEHL', schlecht)
sys.exit(1 if schlecht else 0)
