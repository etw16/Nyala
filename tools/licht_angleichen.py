# Lichtstufen angleichen: Keine Stufe darf einen Bildbereich dunkler machen als die davor.
# Das Bild behält Motiv, Kanten und Material. Angehoben wird nur die weiche Helligkeit, wo sie sonst zurückginge.
# python3 tools/licht_angleichen.py <Ordner mit den Originalstufen themes/> <Zielordner themes/>
import sys, os, cv2, numpy as np
from PIL import Image
AUS, NACH = sys.argv[1:3]
lin = lambda a: ((a/255.)**2.2).astype(np.float32)
zur = lambda a: np.clip(a, 0, 1)**(1/2.2)*255
W = np.array([.2126, .7152, .0722], np.float32)
hell = lambda a, s: cv2.GaussianBlur((a@W).astype(np.float32), (0, 0), s)
def lies(o, t, n, g=None):
    i = Image.open(f'{o}/{t}/{n}.webp').convert('RGB')
    return lin(np.asarray(i if g is None or i.size == g else i.resize(g, Image.LANCZOS)))
def heb(alt, neu, plus, s, grenze):
    """plus: um so viel mindestens heller als vorher, s: Weichheit in Bildpunkten"""
    e = 2e-4; k = (hell(alt, s)*plus+e)/(hell(neu, s)+e)
    k = cv2.GaussianBlur(np.clip(k, 1, grenze).astype(np.float32), (0, 0), s*.6)[..., None]
    x = neu*k
    return np.where(x > .8, .8+(x-.8)/(1+(x-.8)*4), x)     # helle Lampen nicht überstrahlen
def ab(t, n, a):
    os.makedirs(f'{NACH}/{t}', exist_ok=True); r = np.random.default_rng(7).random(a.shape[:2])[..., None]-.5; Image.fromarray(np.clip((zur(a)+r).round(), 0, 255).astype(np.uint8)).save(f'{NACH}/{t}/{n}.webp', quality=93, method=6)
g = lambda t: Image.open(f'{AUS}/{t}/075.webp').size
# Laufbahn: der fünfte Mast kommt dazu, alle anderen leuchten weiter
ab('laufbahn', '100', heb(lies(AUS, 'laufbahn', '075'), lies(AUS, 'laufbahn', '100'), 1.24, 16, 4))
# Strand: letzte Stufe. Sporthalle und Wellness: die ersten beiden. 012 liegt wie bisher genau zwischen 000 und 025
ab('strand', '100', heb(lies(AUS, 'strand', '075'), lies(AUS, 'strand', '100', g('strand')), 1.02, 24, 1.6))
for t in ('sporthalle', 'wellness'):
    n0 = lies(AUS, t, '000'); gr = Image.open(f'{AUS}/{t}/000.webp').size; n25 = heb(n0, lies(AUS, t, '025', gr), 1.05, 30, 1.45)
    ab(t, '025', n25); ab(t, '012', lin((zur(n0)+zur(n25))/2))
