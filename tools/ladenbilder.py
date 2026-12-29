"""Nimmt auf dem Android-Emulator die Screenshots für den Play Store auf: python3 tools/ladenbilder.py de,en
Läuft mit der Test-App, sie hat bis auf Store-Link und Unterstützung dieselbe Oberfläche. Ergebnis: ladenbilder/<Sprache>/Screenshots/01-heute.png"""
import io, json, os, subprocess, sys, time, urllib.request
import websocket
from PIL import Image
from laden_szenen import *
A = 'de.nyala.app.test'; S = None; nr = 0; schlecht = []
adb = lambda *a, t=180: subprocess.run(['adb', *a], capture_output=True, timeout=t).stdout
sh = lambda c: adb('shell', c).decode('utf8', 'replace')


def verbinde():
    global S
    for _ in range(60):
        pid = sh(f'pidof {A}').strip()
        if pid:
            adb('forward', 'tcp:9333', f'localabstract:webview_devtools_remote_{pid}')
            try:
                l = json.load(urllib.request.urlopen('http://127.0.0.1:9333/json', timeout=5))
                S = websocket.create_connection(next(x for x in l if x['type'] == 'page')['webSocketDebuggerUrl'], suppress_origin=True, timeout=240); return
            except Exception as e: print('   warte', repr(e)[:80])
        time.sleep(2)
    raise RuntimeError('keine Verbindung')


def js(t):
    global nr
    nr += 1; S.send(json.dumps({'id': nr, 'method': 'Runtime.evaluate', 'params': {'expression': t, 'awaitPromise': True, 'returnByValue': True}}))
    while True:
        r = json.loads(S.recv())
        if r.get('id') == nr:
            r = r['result']
            if 'exceptionDetails' in r: raise RuntimeError(json.dumps(r['exceptionDetails'])[:400])
            return r['result'].get('value')


def bis(t, sek=120):
    e = time.time() + sek
    while time.time() < e:
        try:
            if js(t): return
        except RuntimeError: pass
        time.sleep(.3)
    raise RuntimeError('Zeit um: ' + t)


print(adb('install', '-r', 'Nyala-Test.apk', t=300).decode().strip()); adb('root'); time.sleep(3); adb('wait-for-device')
for c in ('settings put global hide_error_dialogs 1', 'settings put global auto_time 0', 'setprop persist.sys.timezone Europe/Berlin', 'svc wifi disable', 'svc data disable', 'date 011510002027.00',
          'cmd overlay enable-exclusive --category com.android.internal.systemui.navbar.gestural', 'wm size 1080x1920', 'wm density 427', 'cmd overlay enable-exclusive --category com.android.internal.display.cutout.emulation.noCutout'): print(c, sh(c).strip()[:200])
time.sleep(8); print('Android', sh('getprop ro.build.version.release').strip(), sh('wm size').strip(), sh('wm density').strip())
print(sh(f'am start -W -n {A}/de.nyala.app.MainActivity')[:200]); time.sleep(8); verbinde(); bis('!!window.NATIVE&&!!window.APP')
print('Fenster', js('[innerWidth,innerHeight,devicePixelRatio,navigator.userAgent]'))
for l in sys.argv[1].split(','):
    z = f'ladenbilder/{SPRACHEN[l]}/Screenshots'; os.makedirs(z, exist_ok=True)
    for n, s, m, t, f in SZENEN:
        try:
            for versuch in (1, 2):
                try:
                    js(lade(l, s, m)); time.sleep(3); bis(FERTIG); js('NATIVE.geheim?NATIVE.geheim(false).then(()=>1):1'); time.sleep(1)
                    for x in t: js(x); time.sleep(1.5)
                    bis(f); js(BILDER); time.sleep(1.5); js('NATIVE.geheim?NATIVE.geheim(false).then(()=>1):1'); time.sleep(.6); break
                except Exception:
                    if versuch == 2: raise
                    print('   noch einmal', l, n)
            r = js(RAND)
            for _ in range(5):
                d = adb('exec-out', 'screencap', '-p'); i = Image.open(io.BytesIO(d)).convert('RGB')
                if 'nyala' in sh('dumpsys window | grep mCurrentFocus'): break
                time.sleep(3)
            i.save(f'{z}/{n}.png', optimize=True); gut = i.size == (1080, 1920) and not r and js("document.documentElement.lang") == l
            print('OK  ' if gut else 'FEHL', l, n, i.size, r, flush=True)
            if not gut: schlecht.append((l, n))
        except Exception as e:
            schlecht.append((l, n)); print('FEHL', l, n, repr(e)[:400], flush=True); adb('exec-out', 'screencap', '-p')
print(len(schlecht), 'FEHL', schlecht); sys.exit(bool(schlecht))
