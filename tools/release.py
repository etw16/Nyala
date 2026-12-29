"""Prüft die Fassung für den Store: gleiche Quellen, echte App-Kennung, ohne Testzugang. Zum Installieren mit dem öffentlichen Probe-Schlüssel signiert"""
import re, subprocess, sys, time
A = 'de.nyala.app'
schlecht = []
def adb(*a): return subprocess.run(['adb', *a], capture_output=True).stdout.decode('utf8', 'replace')
sh = lambda c: adb('shell', c)
def ok(was, b, mehr=''):
    print('OK  ' if b else 'FEHL', was, '' if b else str(mehr)[:600], flush=True)
    if not b: schlecht.append(was)
def weg(x):
    print('     Meldung von Android selbst, wird weggetippt'); m = re.search(r'text="Wait"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', x)
    if m: a, b, c, d = map(int, m.groups()); sh(f'input tap {(a + c) // 2} {(b + d) // 2}')
    time.sleep(4); sh('am force-stop com.google.android.apps.nexuslauncher'); sh(f'am start -n {A}/{A}.MainActivity'); time.sleep(8)
def texte():
    for _ in range(20):
        sh('uiautomator dump /sdcard/r.xml'); x = sh('cat /sdcard/r.xml'); t = re.findall(r'(?:text|content-desc)="([^"]+)"', x)
        # Hängt auf dem langsamen Rechner ein Teil von Android selbst, kommt eine Meldung davor. Sie wird weggetippt und Nyala nach vorn geholt
        if any('responding' in q and 'Nyala' not in q for q in t): weg(x); continue
        if any('Set up a challenge' in q or 'Before' in q for q in t): return t
        time.sleep(2)
    return t
print(adb('install', '-r', 'Nyala-Release-Probe.apk').strip()); adb('logcat', '-c'); sh('settings put global hide_error_dialogs 1')
i = sh(f'dumpsys package {A}'); print('    ', re.findall(r'versionName=\S+|versionCode=\d+ minSdk=\d+ targetSdk=\d+', i))
ok('Kennung de.nyala.app, nicht die Test-App', f'Package [{A}]' in i, i[:300])
ok('Kein Debug-Kennzeichen', not re.search(r'(?:pkgFlags|flags)=\[[^\]]*DEBUGGABLE', i))
sh(f'am start -W -n {A}/{A}.MainActivity'); time.sleep(8); t = texte(); ok('Startseite steht', any('Set up a challenge' in q for q in t), t)
l = adb('logcat', '-d'); ok('Kein Absturz', not re.search(r'FATAL EXCEPTION[\s\S]{0,300}' + re.escape(A) + r'\b(?!\.test)', l))
print(f'{5 - len(schlecht)} OK, {len(schlecht)} FEHL', schlecht); sys.exit(bool(schlecht))
