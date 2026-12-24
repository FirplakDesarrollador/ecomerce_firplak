"""Agrega un ambiente a la Opción F editando con IA el fondo Moderno YA publicado (no se re-renderiza nada).

Ventana, cámara, sol y cáusticas son los del Moderno, así que las capas de producto (que traen las cáusticas
pintadas) y las sombras publicadas siguen valiendo. Este script corrige lo que la IA desvía y publica:
  1. unión pared-piso: se mide la recta en ambos fondos y se corrige con una deformación vertical suave;
  2. sombras: parten del alfa del Moderno; en un piso de color, el negro sobre una mancha de sol casi blanca
     se ve gris azulado, así que dentro de la sombra el piso recupera su tono y la mancha se apaga.

  python scripts/mix-match/agregar-ambiente-ia-v5.py <id> <nombre> <descripcion> <imagen-ia.png> [--publicar]
         [--decoracion-nueva | --mampara]

--mampara: ambiente sin planta ni repisa y con división de ducha a la derecha (Industrial). La imagen debe venir ya
enderezada (enderezar-industrial-v5.py); la sombra no pisa los perfiles y tras el vidrio queda atenuada.

--mascara-decoracion m.png (con --decoracion-nueva): la decoración nueva viene dada (p. ej. la bañera 3D del
Mid-century, banera-midcentury-v5.py) en vez de recortar una planta con GrabCut. Con --sin-deformar la imagen ya
trae la geometría exacta (no se deforma; la unión se mide solo donde se ve, x < 1150). --franja f.png publica además
la franja de piso de 150 px de los muebles a piso (extension) hecha junto con la placa.

--solo-sombras a,b: el ambiente YA está publicado; calcula y agrega solo las sombras de esos muebles (altas nuevas).
Placa, descripción y sombras anteriores no se tocan. <imagen-ia.png> no se usa (poner -). Los muebles a piso usan
la placa con la franja de extender-piso-v5.py; si se piden, van en una corrida aparte de los elevados.

Sin --publicar solo deja placa-<id>.png y revision/compuesto-<id>-*.png en ambientes-v5.
No pasa por catalogo-mix-match.json (compartido con la Opción D, que no tiene este ambiente en v4).
"""
import hashlib
import io
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / 'assets-fuente/generativo-63x48/ambientes-v5'
PUB = ROOT / 'public/images/muebles/capas-63x48-v5'
URL = '/images/muebles/capas-63x48-v5/'
MAN = PUB / 'manifest.json'
amb, nombre, descripcion, entrada = sys.argv[1:5]
assert amb != 'moderno', 'el Moderno es la base y no se sobrescribe'
man = json.loads(MAN.read_text(encoding='utf-8'))
base = next(e for e in man['environments'] if e['id'] == 'moderno')
W, H = base['width'], base['height']
LUM = np.array([.2126, .7152, .0722], np.float32)


def leer(url, modo='RGBA'):
    return Image.open(PUB / Path(url).name).convert(modo)


def recta_union(rgb):
    """Recta y = m·x + b de la unión pared-piso: mayor gradiente perpendicular medio en la zona posible."""
    g = cv2.GaussianBlur(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 1.5)
    g = np.minimum(np.abs(cv2.Sobel(g, cv2.CV_32F, 0, 1)), 25)  # recortado: las manchas de sol no mandan
    mejor = (-1, 0, 0)
    for y1 in np.arange(850, 900, 1.0):          # y en x = 1540 (junto a la matera)
        for y0 in np.arange(1060, 1190, 1.0):    # y en x = 560
            xs = np.arange(560, 1541, 4)
            ys = np.rint(y0 + (y1 - y0) * (xs - 560) / 980).astype(int)
            v = float(g[ys, xs].mean())
            if v > mejor[0]:
                m = (y1 - y0) / 980
                mejor = (v, m, y0 - m * 560)
    return mejor[1:]


def curva_desvio(rgb, m, b):
    """Desvío vertical (px) de la unión del fondo IA respecto de la recta y = m·x + b, como parábola en x:
    la IA curva la línea. Se sigue por tramos de 80 px desde la matera (donde casi coincide) a la izquierda."""
    g = cv2.GaussianBlur(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 1.5)
    g = np.minimum(np.abs(cv2.Sobel(g, cv2.CV_32F, 0, 1)), 25)
    centros, desvios, previo = [], [], 0
    for x0 in range(1460, 480, -80):
        xs = np.arange(x0, x0 + 80)
        ofs = np.arange(previo - 10, previo + 7)
        v = [g[np.clip(np.rint(m * xs + b + o).astype(int), 0, H - 1), xs].mean() for o in ofs]
        v = np.convolve(v, np.ones(5) / 5, 'same')
        previo = int(ofs[int(np.argmax(v))])
        centros.append(x0 + 40)
        desvios.append(previo)
    return np.polyfit(centros, desvios, 2), list(zip(centros, desvios))


def suave(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


SOLO = sys.argv[sys.argv.index('--solo-sombras') + 1].split(',') if '--solo-sombras' in sys.argv else None
EX = 0
if SOLO:
    este = next(e for e in man['environments'] if e['id'] == amb)
    alturas = {leer(base['shadows'][k]).size[1] for k in SOLO}
    assert len(alturas) == 1, 'muebles a piso y elevados van en corridas separadas'
    EX = alturas.pop() - H
ref = np.asarray(leer(base['src'], 'RGB'))
entrada = PUB / Path(este['src']).name if SOLO else entrada
ia = np.asarray(Image.open(entrada).convert('RGB').resize((W, H), Image.LANCZOS))
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
mr, br = recta_union(ref)
cero, _ = curva_desvio(ref, mr, br)              # sesgo propio de la medición
curva, tramos = curva_desvio(ia, mr, br)
print('UNION_DESVIO_IA_PX', tramos)
linea = mr * xx + br
dy = -np.polyval(curva - cero, np.maximum(xx, 440))
dy *= 1 - suave(xx, 1490, 1555)                  # matera y planta no se mueven
y_ini = cv2.GaussianBlur(np.interp(xx, [0, 340, 660], [960, 870, 620]).astype(np.float32), (0, 0), 40)  # bajo el alféizar y el espejo
dy *= np.clip((yy - y_ini) / np.maximum(linea - y_ini, 1), 0, 1)
MAMPARA = '--mampara' in sys.argv
SIN_DEFORMAR = '--sin-deformar' in sys.argv
placa = ia if MAMPARA or SOLO or SIN_DEFORMAR else cv2.remap(ia, xx, (yy - dy).astype(np.float32), cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)
final, tramos = curva_desvio(placa, mr, br)
if MAMPARA or SIN_DEFORMAR:  # la unión solo se ve hasta el perfil de la división (x ~ 1409) o la bañera (x ~ 1150, por la toalla y el canto)
    tope_x = 1400 if MAMPARA else 1150
    d0 = dict(curva_desvio(ref, mr, br)[1])
    print('UNION_VISIBLE_PX', [(x, d - d0[x]) for x, d in tramos if x < tope_x])
    desvio = float(max(abs(d - d0[x]) for x, d in tramos if x < tope_x))
else:
    desvio = float(np.abs(np.polyval(final - cero, np.arange(520, 1490))).max())
print('DESVIO_FINAL_PX', round(desvio, 2))
# --tolerancia-union: solo para una placa que reusa la geometría de otra ya aprobada (p. ej. la versión de noche),
# donde el cambio de luz mueve la medición del borde unos px sin mover la unión
TOL = float(sys.argv[sys.argv.index('--tolerancia-union') + 1]) if '--tolerancia-union' in sys.argv else 3
assert desvio <= TOL, f'la unión pared-piso sigue fuera de meta ({TOL:g} px)'
if not SOLO:
    Image.fromarray(placa).save(A / f'placa-{amb}.png')
if EX:
    placa = np.vstack([placa, np.asarray(leer(este['extension']['src'], 'RGB'))])
    H += EX
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    linea = mr * xx + br
abajo = lambda m: np.pad(m, ((0, EX), (0, 0)))


# Decoración nueva (--decoracion-nueva): la sombra del Moderno trae en blanco la silueta de SU planta y SU
# repisa. Se rellena con la sombra vecina y se deja libre solo lo que este fondo tiene delante de la pared.
viejo = nuevo = None
vidrio = None
if MAMPARA:
    mp, mr_ = (np.asarray(Image.open(A / f'mascaras/moderno-{n}.png').convert('RGBA'))[..., 3] > 20 for n in ('planta', 'repisa'))
    viejo = abajo(cv2.dilate((mp | mr_).astype(np.uint8), np.ones((45, 45), np.uint8)))
    vidrio = np.zeros((H, W), np.uint8)
    cv2.fillPoly(vidrio, [np.int32([[1438, 0], [1407, 908], [1407, 920], [1760, 1200], [1980, 1350], [W, H], [W, 0]])], 1)
    nuevo = (vidrio & (placa.max(2) < 95)).astype(np.uint8)            # perfiles negros
    if not SOLO:
        Image.fromarray(nuevo * 255).save(A / f'mascaras/{amb}-mampara.png')
elif SOLO and '--decoracion-nueva' in sys.argv:
    mp, mr_ = (np.asarray(Image.open(A / f'mascaras/moderno-{n}.png').convert('RGBA'))[..., 3] > 20 for n in ('planta', 'repisa'))
    viejo = abajo(cv2.dilate((mp | mr_).astype(np.uint8), np.ones((45, 45), np.uint8)))
    md = A / f'mascaras/{amb}-decoracion.png'
    if md.exists():  # decoración dada (incluye la franja de piso si es más alta)
        d = (np.asarray(Image.open(md).convert('L')) > 127).astype(np.uint8)
        nuevo = d if d.shape[0] == H else abajo(d[:H - EX])
    else:
        nuevo = abajo((np.asarray(Image.open(A / f'mascaras/{amb}-planta.png').convert('L')) > 127).astype(np.uint8))
elif '--decoracion-nueva' in sys.argv and '--mascara-decoracion' in sys.argv:
    mp, mr_ = (np.asarray(Image.open(A / f'mascaras/moderno-{n}.png').convert('RGBA'))[..., 3] > 20 for n in ('planta', 'repisa'))
    viejo = cv2.dilate((mp | mr_).astype(np.uint8), np.ones((45, 45), np.uint8))
    md = Image.open(sys.argv[sys.argv.index('--mascara-decoracion') + 1]).convert('L')
    md.save(A / f'mascaras/{amb}-decoracion.png')
    nuevo = (np.asarray(md) > 127).astype(np.uint8)[:H]
elif '--decoracion-nueva' in sys.argv:
    mp, mr_ = (np.asarray(Image.open(A / f'mascaras/moderno-{n}.png').convert('RGBA'))[..., 3] > 20 for n in ('planta', 'repisa'))
    viejo = cv2.dilate((mp | mr_).astype(np.uint8), np.ones((45, 45), np.uint8))
    bgr = cv2.cvtColor(placa, cv2.COLOR_RGB2BGR)
    p = placa.astype(int)
    gc = np.full((H, W), cv2.GC_BGD, np.uint8)
    gc[90:1070, 1440:] = cv2.GC_PR_BGD
    gc[(p[..., 1] > p[..., 0] + 12) & (xx > 1440) & (yy < 620)] = cv2.GC_FGD                # hojas
    gc[580:740, 1655:1678] = cv2.GC_PR_FGD                                                  # tronco
    cv2.fillPoly(gc, [np.int32([[1563, 775], [1776, 775], [1735, 1035], [1600, 1035]])], int(cv2.GC_PR_FGD))
    cv2.fillPoly(gc, [np.int32([[1580, 790], [1760, 790], [1720, 1025], [1612, 1025]])], int(cv2.GC_FGD))
    cv2.grabCut(bgr, gc, None, np.zeros((1, 65)), np.zeros((1, 65)), 5, cv2.GC_INIT_WITH_MASK)
    nuevo = np.isin(gc, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.uint8)
    nuevo[700:] = cv2.morphologyEx(nuevo[700:], cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))   # boca de la matera
    n_, et, est, _ = cv2.connectedComponentsWithStats(nuevo)
    nuevo = np.isin(et, [i for i in range(1, n_) if est[i, cv2.CC_STAT_AREA] > 800]).astype(np.uint8)
    Image.fromarray(nuevo * 255).save(A / f'mascaras/{amb}-planta.png')


def alfa_base(url):
    a = np.asarray(leer(url))[..., 3]
    if viejo is not None:
        # Relleno a 1/4 de resolución (hueco grande y sombra suave), fundido en el borde del hueco.
        ch = cv2.resize(a, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        hu = cv2.resize(viejo, (W // 4, H // 4), interpolation=cv2.INTER_NEAREST)
        re_ = cv2.resize(cv2.GaussianBlur(cv2.inpaint(ch, hu, 8, cv2.INPAINT_TELEA), (0, 0), 2), (W, H), interpolation=cv2.INTER_CUBIC)
        k = cv2.GaussianBlur(cv2.erode(viejo, np.ones((9, 9), np.uint8)).astype(np.float32), (0, 0), 3)
        a = a * (1 - k) + re_ * k
        a = a * (1 - cv2.GaussianBlur(nuevo.astype(np.float32), (0, 0), 1))
        if vidrio is not None:
            a = a * (1 - .55 * vidrio)
            # En la pared blanca se ven manchas sueltas que el Moderno disimulaba: fuera del producto, nada arriba.
            centro = suave(xx, 700, 780) * (1 - suave(xx, 1000, 1180))
            a = a * (suave(yy, 470, 520) * centro + suave(yy, 520, 690) * (1 - centro))
    return (a / 255).astype(np.float32)


fondo = placa.astype(np.float32) / 255
lum = fondo @ LUM
piso = (yy > linea + 5).astype(np.float32)
matera = nuevo > 0 if nuevo is not None else np.asarray(Image.open(A / 'mascaras/moderno-planta.png').convert('RGBA'))[..., 3] > 20
if vidrio is not None:
    matera = vidrio > 0
piso[cv2.dilate(matera.astype(np.uint8), np.ones((15, 15), np.uint8)) > 0] = 0
# Piso sin sol: promedio local de los píxeles por debajo del percentil 55 (las manchas quedan fuera).
sin_sol = piso * (lum < np.percentile(lum[piso > 0], 55))
peso = cv2.GaussianBlur(sin_sol, (0, 0), 45) + 1e-4
piso_base = cv2.GaussianBlur(fondo * sin_sol[..., None], (0, 0), 45) / peso[..., None]
lum_base = np.maximum(piso_base @ LUM, 1e-3)
tono = piso_base / lum_base[..., None]
piso_suave = cv2.GaussianBlur(piso, (0, 0), 2) * piso


def sombra_ambiente(alfa):
    s = fondo * (1 - alfa[..., None])
    ls = s @ LUM
    techo = lum_base * (1 - .6 * cv2.GaussianBlur(alfa, (0, 0), 6))
    lo = np.where(ls > techo, techo + .3 * (ls - techo), ls)
    w = (suave(alfa, .015, .10) * piso_suave)[..., None]
    meta = np.minimum(s * (1 - w) + lo[..., None] * tono * w, fondo)
    # Capa RGBA mínima que, compuesta de forma normal sobre la placa, da `meta`.
    a = np.where(fondo > 2 / 255, 1 - meta / np.maximum(fondo, 1e-3), 0).max(2) * (w[..., 0] > 0)
    a = np.maximum(a, alfa)
    a8 = np.ceil(a * 255 - 1e-3).clip(0, 255)
    a = a8 / 255
    c = np.where(a[..., None] > 0, (meta - fondo * (1 - a[..., None])) / np.maximum(a[..., None], 1e-3), 0)
    c *= w > 0  # fuera del piso la sombra queda idéntica a la del Moderno
    return Image.fromarray(np.dstack([np.rint(c.clip(0, 1) * 255), a8]).astype(np.uint8), 'RGBA')


# Corrida completa: solo los muebles elevados (sombra del alto del lienzo); los de piso van luego con --solo-sombras.
sombras = {k: sombra_ambiente(alfa_base(u)) for k, u in base['shadows'].items()
           if (k in SOLO if SOLO else leer(u).size[1] == H)}


def componer(mueble, acabado, lavamanos, griferia):
    out = Image.fromarray(placa).convert('RGBA')
    out.alpha_composite(sombras[mueble])
    f = man['product_frame']
    for u in (man['cabinets'][mueble][acabado]['cerrado']['src'], man['basins'][lavamanos]['src'],
              next(v[lavamanos][griferia] for k, v in man['faucets'].items() if k != 'finishes' and lavamanos in v)):
        u = u if isinstance(u, str) else u['src']
        out.alpha_composite(leer(u).resize((round(f['width']), round(f['height'])), Image.LANCZOS),
                            (round(f['x']), round(f['y'])))
    return out.convert('RGB')


for caso in [] if SOLO else [('vitelli', 'soder', 'genova', 'negro'), ('tiziano', 'nola', 'oslo', 'cromo'),
             ('basico-elevado-48x38', 'soder', 'oslo-48x38', 'negro')]:
    componer(*caso).save(A / f'revision/compuesto-{amb}-{"-".join(caso)}.png')

if '--publicar' in sys.argv:
    def publicar(im, n, **k):
        b = io.BytesIO()
        im.save(b, 'WEBP', method=6, **k)
        destino = f'{n}.{hashlib.sha256(b.getvalue()).hexdigest()[:12]}.webp'
        (PUB / destino).write_bytes(b.getvalue())
        return URL + destino

    if SOLO:
        este['shadows'] |= {k: publicar(s, f'v5-sombra-{amb}-{k}', lossless=True) for k, s in sombras.items()}
        MAN.write_text(json.dumps(man, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print('PUBLICADO', amb, SOLO)
        sys.exit(0)
    im = Image.fromarray(placa)
    mini = leer(base['thumb'], 'RGB').size
    lado = 900
    entorno = {'id': amb, 'nombre': nombre, 'descripcion': descripcion,
               'src': publicar(im, f'v5-ambiente-{amb}', quality=94), 'width': W, 'height': H,
               'thumb': publicar(im.crop((260, 0, 260 + round(lado * mini[0] / mini[1]), lado)).resize(mini, Image.LANCZOS),
                                 f'v5-ambiente-{amb}-mini', quality=88),
               'shadows': {k: publicar(s, f'v5-sombra-{amb}-{k}', lossless=True) for k, s in sombras.items()}}
    previo = next((e for e in man['environments'] if e['id'] == amb), {})
    entorno |= {k: previo[k] for k in ('luz', 'capas_suaves', 'causticas_suaves') if k in previo}  # las copias suaves del producto siguen valiendo
    if '--franja' in sys.argv:
        fr = Image.open(sys.argv[sys.argv.index('--franja') + 1]).convert('RGB')
        previo = {**previo, 'extension': {'src': publicar(fr, f'v5-ambiente-{amb}-piso', quality=94), 'height': fr.size[1]}}
    # Sombras de muebles a piso del ambiente anterior: se conservan hasta rehacerlas (extender-piso + --solo-sombras).
    entorno['shadows'] = {**{k: v for k, v in previo.get('shadows', {}).items() if k not in entorno['shadows']},
                          **entorno['shadows']}
    if 'extension' in previo:
        entorno['extension'] = previo['extension']
    ids = [e['id'] for e in man['environments']]
    if amb in ids:  # se reemplaza en su sitio: el orden es el del selector de la web
        man['environments'][ids.index(amb)] = entorno
    else:
        man['environments'].append(entorno)
    crudo = MAN.read_bytes()
    texto = json.dumps(man, ensure_ascii=False, indent=2 if b'\n  "' in crudo else 1)
    if b'\r\n' in crudo:
        texto = texto.replace('\n', '\r\n')
    MAN.write_bytes(texto.encode('utf-8') + (b'\n' if crudo.endswith(b'\n') else b''))
    print('PUBLICADO', json.dumps(entorno, ensure_ascii=False))
