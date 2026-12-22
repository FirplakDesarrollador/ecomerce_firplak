"""Monta el Mid-century con bañera (Opción F, 2026-12-22): pared re-enchapada + bañera y ducha 3D + ficus por la ventana.

  python scripts/mix-match/banera-midcentury-v5.py <pared.png> <ventana-ia.png> <render-dir> <franja-piso.png> <salida-dir>
         [--kelvin 5500]

  pared.png       terrazo-midcentury-v5.py --banera (1800x1200)
  ventana-ia.png  imagen IA con el ficus afuera (solo se toma el vidrio de la ventana)
  render-dir      salidas de banera-midcentury-blender-v5.py (1800x1350, cámara Blender)
  franja-piso.png franja de 150 px bajo el lienzo (extender-piso-v5.py) del Mid-century

Escribe en <salida-dir>: placa.png (1800x1200), franja.png (1800x150) y decoracion.png (bañera y ducha, para que las
sombras de los muebles no caigan encima). --kelvin lleva el blanco de la pared a esa temperatura (fondo y franja).
"""
import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / 'assets-fuente/generativo-63x48/ambientes-v5'
W, H, EX = 1800, 1200, 150
pared_p, ventana_p, rdir, franja_p, out = sys.argv[1:6]
rdir, out = Path(rdir), Path(out)
out.mkdir(parents=True, exist_ok=True)
KELVIN = float(sys.argv[sys.argv.index('--kelvin') + 1]) if '--kelvin' in sys.argv else None
LUMW = np.float32([.114, .587, .299])  # BGR

pared = cv2.imread(pared_p).astype(np.float32)
franja = cv2.resize(cv2.imread(franja_p), (W, EX)).astype(np.float32)
lienzo = np.vstack([pared, franja])                      # 1800x1350, como el render
HT = H + EX

# ---- cámara Blender -> placa (misma G que terrazo-midcentury-v5.py) ----
e = json.loads((A / 'encuadre-v5.json').read_text(encoding='utf-8'))
(rx, _, rz), C = e['camera_rotation'], np.array(e['camera_position'])
f, (sx, sy) = e['environment_lens_mm'] / 36, e['environment_shift']
R = (np.array([[math.cos(rz), -math.sin(rz), 0], [math.sin(rz), math.cos(rz), 0], [0, 0, 1]])
     @ np.array([[1, 0, 0], [0, math.cos(rx), -math.sin(rx)], [0, math.sin(rx), math.cos(rx)]]))
PISO_Z = -0.29


def camara(x, y, z):
    p = R.T @ (np.array([x, y, z]) - C)
    return np.array([W / 2 + (p[0] / -p[2] * f - sx) * W, H / 2 - (p[1] / -p[2] * f - sy) * W])


UNION = ((879 - 1166) / 980, 1166 + 560 * (1166 - 879) / 980)


def suelo(x):
    px = camara(x, 0, PISO_Z)[0]
    return np.array([px, UNION[0] * px + UNION[1]])


HM = cv2.getPerspectiveTransform(np.float32([[-1, PISO_Z], [1.2, PISO_Z], [-1, 1.3], [1.2, 1.3]]),
                                 np.float32([suelo(-1), suelo(1.2), camara(-1, 0, 1.3), camara(1.2, 0, 1.3)]))
_s, _d = [], []
for _x in np.linspace(-1.2, 1.6, 12):
    for _z in np.linspace(PISO_Z, 1.5, 8):
        _s.append(camara(_x, 0, _z))
        _v = HM @ [_x, _z, 1]
        _d.append(_v[:2] / _v[2])
G, _ = cv2.findHomography(np.float32(_s), np.float32(_d))


def a_placa(im, interp=cv2.INTER_LINEAR):
    return cv2.warpPerspective(im, G, (W, HT), flags=interp, borderMode=cv2.BORDER_REPLICATE)


def leer16(n):
    im = cv2.imread(str(rdir / n), cv2.IMREAD_UNCHANGED).astype(np.float32)
    return im / (65535 if im.max() > 255 else 255)


obj = a_placa(leer16('objeto.png'))
alfa = obj[..., 3:4]
rgb = obj[..., :3] / np.maximum(alfa, 1e-4)              # sin premultiplicar
con, sin = a_placa(leer16('sombra-con.png')[..., :3]), a_placa(leer16('sombra-sin.png')[..., :3])

# ---- exposición y color del render: su pared (arcilla 0,72) contra la luz de la placa (azulejo ~0,85) ----
yy, xx = np.mgrid[0:HT, 0:W]
ref = (xx > 1260) & (xx < 1600) & (yy > 230) & (yy < 520) & (alfa[..., 0] < .01)
ganancia = np.median(lienzo[ref], 0) / np.maximum(np.median(sin[ref], 0), 1e-4) * (.72 / .85)
print('GANANCIA_BGR', ganancia.round(1))
tub = rgb * ganancia * .82
hombro = 200
tub = np.where(tub > hombro, hombro + 52 * (1 - np.exp(-(tub - hombro) / 52)), tub)   # sin blancos quemados

# Moteado del sol (como el resto del cuarto): el de la luz de la pared en esa zona, suave, sobre el faldón.
lp = cv2.cvtColor(np.clip(lienzo, 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32)
moteado = cv2.GaussianBlur(lp, (0, 0), 6) / np.maximum(cv2.GaussianBlur(lp, (0, 0), 60), 1)
moteado = np.clip(moteado, .75, 1.3) ** .6


def a_img(x, y, z):
    v = G @ [*camara(x, y, z), 1]
    return v[:2] / v[2]


faldon = np.zeros((HT, W), np.uint8)               # cara de terrazo de la bañera (plano x = 0,80)
cv2.fillPoly(faldon, [np.int32([a_img(.80, 0, .255), a_img(.80, -3, .255), a_img(.80, -3, PISO_Z), a_img(.80, 0, PISO_Z)])], 1)
fk = cv2.GaussianBlur(faldon.astype(np.float32), (0, 0), 1.5)[..., None]
# Acrílico y negro: luz neutra de la pared (el cielo del greybox los deja azulados) y el blanco un poco más claro.
tono_w = np.median(lienzo[ref], 0)
tono_w /= (tono_w * LUMW).sum() / LUMW.sum()
lum_t = (tub * LUMW).sum(2, keepdims=True) / LUMW.sum()
neutro = np.minimum(lum_t * (1 + .45 * np.clip((lum_t - 40) / 80, 0, 1)), 235) * tono_w
tub = neutro * (1 - fk) + tub * moteado[..., None] * fk

# ---- sombra de la bañera y la ducha en paredes y piso ----
razon = np.clip((con.mean(2) + 1e-3) / (sin.mean(2) + 1e-3), 0, 1)
razon = cv2.GaussianBlur(razon, (0, 0), 1.2)
lienzo = lienzo * razon[..., None]

comp = lienzo * (1 - alfa) + tub * alfa

# ---- ventana: el vidrio de la imagen IA (ficus afuera) ----
vi = cv2.resize(cv2.imread(ventana_p), (W, H), interpolation=cv2.INTER_AREA).astype(np.float32)
gris = cv2.cvtColor(np.clip(pared, 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY)
osc = (gris < 70).astype(np.uint8)
marco_v = cv2.morphologyEx(cv2.morphologyEx(osc, cv2.MORPH_OPEN, np.ones((1, 7), np.uint8)), cv2.MORPH_OPEN, np.ones((31, 1), np.uint8))
marco_h = cv2.morphologyEx(cv2.morphologyEx(osc, cv2.MORPH_OPEN, np.ones((7, 1), np.uint8)), cv2.MORPH_OPEN, np.ones((1, 31), np.uint8))
marco = (marco_v | marco_h) & (np.arange(W)[None, :] < 380)
vidrio = np.zeros((H, W), np.uint8)
ultimo = None
for y in range(0, 880):  # en la esquina inferior el marco es horizontal: se sigue el último borde vertical
    borde = np.nonzero(marco_v[y, :380])[0]
    ultimo = borde.max() if len(borde) else ultimo
    if ultimo is not None:
        vidrio[y, :ultimo] = 1
inferior = cv2.dilate(marco_h, np.ones((3, 3), np.uint8))
inferior[:700] = 0                                                              # solo el marco de abajo
vidrio[inferior.cumsum(0) > 0] = 0                                              # nada bajo el marco inferior
vidrio[cv2.dilate(marco, np.ones((3, 3), np.uint8)) > 0] = 0
vidrio[880:] = 0
vidrio = cv2.morphologyEx(vidrio, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
k = cv2.GaussianBlur(vidrio.astype(np.float32), (0, 0), 1)[..., None]
comp[:H] = comp[:H] * (1 - k) + vi * k

# ---- temperatura de color: el blanco de la pared a KELVIN ----
if KELVIN:
    def blanco_k(t):
        """sRGB lineal relativo (D65 = 1) del cuerpo negro a t K, normalizado a G = 1 (aprox. de Planck)."""
        lam = np.arange(380, 781, 5) * 1e-9
        pl = 1 / (lam ** 5 * (np.exp(1.4388e-2 / (lam * t)) - 1))
        # CIE 1931 2° aproximado (Wyman et al. 2013)
        def g(x, mu, s1, s2):
            return np.exp(-.5 * ((x - mu) / np.where(x < mu, s1, s2)) ** 2)
        l = lam * 1e9
        xb = 1.056 * g(l, 599.8, 37.9, 31.0) + .362 * g(l, 442.0, 16.0, 26.7) - .065 * g(l, 501.1, 20.4, 26.2)
        yb = .821 * g(l, 568.8, 46.9, 40.5) + .286 * g(l, 530.9, 16.3, 31.1)
        zb = 1.217 * g(l, 437.0, 11.8, 36.0) + .681 * g(l, 459.0, 26.0, 13.8)
        XYZ = np.array([(pl * xb).sum(), (pl * yb).sum(), (pl * zb).sum()])
        M = np.array([[3.2406, -1.5372, -.4986], [-.9689, 1.8758, .0415], [.0557, -.2040, 1.0570]])
        rgb_ = M @ XYZ
        return rgb_ / rgb_[1]

    def lin(c):
        c = c / 255
        return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)

    def enc(c):
        return 255 * np.where(c <= .0031308, c * 12.92, 1.055 * np.clip(c, 0, None) ** (1 / 2.4) - .055)

    zona_blanca = (xx[:H] > 700) & (xx[:H] < 1200) & (yy[:H] > 420) & (yy[:H] < 620)
    medido = np.median(lin(comp[:H][zona_blanca]), 0)[::-1]       # RGB lineal
    medido = medido / medido[1]
    meta = blanco_k(KELVIN)
    gan = (meta / medido)[::-1]                                     # BGR
    gan /= (gan * LUMW).sum() / LUMW.sum()                         # misma luminancia
    print('BLANCO_MEDIDO_RGB', medido.round(3), 'META', meta.round(3), 'GANANCIA_BGR', gan.round(3))
    comp = enc(lin(comp) * gan)

comp = np.clip(comp + .5, 0, 255).astype(np.uint8)
cv2.imwrite(str(out / 'placa.png'), comp[:H])
cv2.imwrite(str(out / 'franja.png'), comp[H:])
deco = (alfa[..., 0] > .5).astype(np.uint8) * 255          # 1350 de alto: lienzo + franja
cv2.imwrite(str(out / 'decoracion.png'), deco)
print('LISTO', out)
