#!/usr/bin/env python3
"""Eicht das stufenlose Raumlicht je Ort. Schreibt nach www/themes/<ort>/licht-<datei>.webp und in www/theme-manifest.json.

1. Ankerbilder ohne Rückschritt: Manche Originale sind an einzelnen Stellen dunkler als das Bild davor (etwa die Hallenwand bei 20 und 40).
   Dort bleibt das Bild davor stehen. Beide Fotos liegen genau übereinander, deshalb genügt eine weiche Maske, es entsteht nichts Neues.
   Die Originale bleiben unverändert liegen, die Filme benutzen sie weiter.
2. Kurve: Wie viel vom Foto der dritten Stufe bis 60 Prozent darüberliegt, damit jedes Häkchen im Bild etwa gleich viel ausmacht."""
import cv2, json, os, sys, numpy as np
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../www/')
P = os.path.join(R, 'theme-manifest.json')
L = lambda a: a[..., 0] * .0722 + a[..., 1] * .7152 + a[..., 2] * .2126
W, H = 390, 844
def zu(a, t):
    s = max(W / a.shape[1], H / a.shape[0]); a = cv2.resize(a, (round(a.shape[1] * s), round(a.shape[0] * s)), interpolation=cv2.INTER_AREA)
    fx, fy = [float(x.strip('%')) / 100 for x in t['focus'].split()]; x = round((a.shape[1] - W) * fx); y = round((a.shape[0] - H) * fy); return a[y:y + H, x:x + W]
def halten(vor, neu, art):
    """neu, aber wo es großflächig dunkler ist als vor, bleibt vor"""
    if vor.shape != neu.shape: vor = cv2.resize(vor, (neu.shape[1], neu.shape[0]), interpolation=cv2.INTER_CUBIC)
    s = neu.shape[1] / 390 * 14; b = lambda x: cv2.GaussianBlur(L(x), (0, 0), s); v, n = b(vor), b(neu)
    m = np.clip((v - n) / (v + 3) / .10, 0, 1)
    if art == 'himmel': y = np.linspace(0, 1, neu.shape[0])[:, None]; m = m * np.clip((.56 - y) / .06, 0, 1)   # Schatten am Boden dürfen wandern
    m = cv2.GaussianBlur(m.astype(np.float32), (0, 0), s)[..., None]; return neu * (1 - m) + vor * m, float((m > .3).mean())
M = json.load(open(P, encoding='utf8'))
WAHL = {'sporthalle': (1, 2), 'wellness': (1, 2), 'laufbahn': (1, 2), 'rooftop': (5,), 'wald': (), 'strand': (), 'berge': ()}
# Erster Schritt je Ort. Dunkle Räume brauchen etwas mehr, weil manche Geräte beim Mischen in sehr dunklen Flächen abrunden
E = {'sporthalle': .16, 'wellness': .16, 'laufbahn': .15}
KN = [0, .01, .03, .06, .1, .15, .2, .25, .3, .35, .4, .45, .5, .55, .6]
for t in M['themes']:
    o = [cv2.imread(R + i['path']).astype(np.float32) for i in t['images']]
    for i in t['images']: i.pop('licht', None)
    for k in WAHL[t['id']]:
        o[k], an = halten(o[k - 1], o[k], 'himmel' if t['id'] == 'rooftop' else ''); q = os.path.dirname(t['images'][k]['path']) + '/licht-' + os.path.basename(t['images'][k]['path'])
        cv2.imwrite(R + q, np.clip(o[k] + .5, 0, 255).astype(np.uint8), [cv2.IMWRITE_WEBP_QUALITY, 86]); t['images'][k]['licht'] = q; print(t['id'], k * 20, 'gehalten auf %.0f %%' % (an * 100), os.path.getsize(R + q) // 1024, 'KB')
    a = [L(zu(x, t))[75:494].mean() for x in o]; D = np.log(a[3] / a[0]); u = []
    for p in KN:
        i = min(2, int(p * 5 + 1e-9)); s = p * 5 - i; grund = a[i] + (a[i + 1] - a[i]) * s if i < 2 else a[2]
        e = E.get(t['id'], .09); ziel = a[0] * np.exp(e * (1 - np.exp(-p / .006)) + (D - e) * p / .6); u.append(round(float(np.clip((ziel - grund) / (a[3] - grund), 0, 1)), 4))
    u[0], u[-1] = 0, 1; t['licht'] = [[p, x] for p, x in zip(KN, u)]; print(t['id'], ['%.1f' % x for x in a], u)
json.dump(M, open(P, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
# Verlauf: Helligkeit des Raumbilds bei 0, 20, 40, 60, 80, 100. Dunklere Motive beginnen etwas höher, damit Bank, Liegen, Tür und Hütte auch bei 0 zu sehen sind
for t in M['themes']:
    v = L(cv2.imread(R + t['verlauf']).astype(np.float32)); n = v.shape[0]; m = float(v[int(n * .55):int(n * .86)].mean()); h = min(.66, max(.60, 29 / m)); t['hell'] = [round(h + (.8 - h) * x, 3) for x in (0, .3, .65, 1)] + [.95, 1.1]; print(t['id'], 'Verlauf', round(m, 1), t['hell'])
json.dump(M, open(P, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
