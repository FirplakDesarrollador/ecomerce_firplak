"""Pared del Mid-century (Opción F, 2026-12-22): azulejo blanco vertical 7,5x30 con junta oscura y zócalo de terrazo.

La IA pinta bien los materiales y la luz, pero no la retícula: sus juntas y el borde del zócalo fugan distinto que el
piso. Aquí se separa SU luz (cáusticas, halo del espejo, sombras) de SU material y se vuelve a colocar con la cámara
v5: juntas horizontales paralelas a la unión pared-piso, verticales a plomo, primera columna entera desde el borde de
los paneles y zócalo de terrazo hasta ALTO_ZOCALO. Los granos del terrazo son los de la IA, llevados a la franja real.

  python scripts/mix-match/terrazo-midcentury-v5.py <placa-ia-normalizada.png> <salida.png> [--mascara] [--banera]

--banera (2026-12-22): sin paneles ni ficus; la pared del fondo sigue enchapada hasta la esquina real (x = 1,60 m) y
se enchapa la pared derecha. La luz de esa zona sale de los paneles terracota de la IA (sin listones ni planta), llevada
al blanco de la pared. Bañera y ducha van encima (banera-midcentury-v5.py).

La entrada es la placa que deja agregar-ambiente-ia-v5.py (unión pared-piso ya corregida). Zona y borde del zócalo
de la IA están leídos en generados/midcentury/intento4-af49b604.png; otra imagen exige volver a leerlos.
"""
import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / 'assets-fuente/generativo-63x48/ambientes-v5'
W, H = 1800, 1200
PISO_Z = -0.29
ALTO_ZOCALO = 0.70               # m sobre el piso: el borde del zócalo pasa justo bajo el alféizar (0,68-0,70 m)
ANCHO, ALTO = 0.075, 0.30        # pieza vertical, m
JUNTA = 0.003                    # m
im = cv2.resize(cv2.imread(sys.argv[1]), (W, H), interpolation=cv2.INTER_AREA)
fl = im.astype(np.float32)

# ---- retícula: pared y=0 con la cámara v5, apoyada en la unión pared-piso publicada ----
e = json.loads((A / 'encuadre-v5.json').read_text(encoding='utf-8'))
(rx, _, rz), C = e['camera_rotation'], np.array(e['camera_position'])
f, (sx, sy) = e['environment_lens_mm'] / 36, e['environment_shift']
R = (np.array([[math.cos(rz), -math.sin(rz), 0], [math.sin(rz), math.cos(rz), 0], [0, 0, 1]])
     @ np.array([[1, 0, 0], [0, math.cos(rx), -math.sin(rx)], [0, math.sin(rx), math.cos(rx)]]))


def proy(x, z):
    p = R.T @ (np.array([x, 0, z]) - C)
    return np.array([W / 2 + (p[0] / -p[2] * f - sx) * W, H / 2 - (p[1] / -p[2] * f - sy) * W])


UNION = ((879 - 1166) / 980, 1166 + 560 * (1166 - 879) / 980)  # recta publicada (agregar-ambiente-ia-v5)
BORDE_PANEL_X = 1222


def suelo(x):
    px = proy(x, PISO_Z)[0]
    return np.array([px, UNION[0] * px + UNION[1]])


HM = cv2.getPerspectiveTransform(np.float32([[-1, PISO_Z], [1.2, PISO_Z], [-1, 1.3], [1.2, 1.3]]),
                                 np.float32([suelo(-1), suelo(1.2), proy(-1, 1.3), proy(1.2, 1.3)]))
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
q = np.linalg.inv(HM) @ np.stack([xx.ravel(), yy.ravel(), np.ones(W * H)])
X, Z = (q[:2] / q[2]).reshape(2, H, W)
fila = int(UNION[0] * BORDE_PANEL_X + UNION[1])
Z_TOPE = PISO_Z + ALTO_ZOCALO
X_PANEL = X[fila, BORDE_PANEL_X]
U, V = (X - X_PANEL) / ANCHO, (Z - Z_TOPE) / ALTO
BANERA = '--banera' in sys.argv
X_DER = 1.60                     # cara de la pared derecha (greybox)


def camara(x, y, z):
    p = R.T @ (np.array([x, y, z]) - C)
    return np.array([W / 2 + (p[0] / -p[2] * f - sx) * W, H / 2 - (p[1] / -p[2] * f - sy) * W])


# G: cámara Blender -> placa (la placa sigue la unión publicada; difiere de la cámara pura en pocos px)
_s, _d = [], []
for _x in np.linspace(-1.2, 1.6, 12):
    for _z in np.linspace(PISO_Z, 1.5, 8):
        _s.append(camara(_x, 0, _z))
        _v = HM @ [_x, _z, 1]
        _d.append(_v[:2] / _v[2])
G, _ = cv2.findHomography(np.float32(_s), np.float32(_d))


def placa_xyz(x, y, z):
    v = G @ [*camara(x, y, z), 1]
    return v[:2] / v[2]


if BANERA:
    # pared derecha x = X_DER: (y, z) <-> imagen
    _s = [[yv, zv] for yv in np.linspace(-2, 0, 6) for zv in np.linspace(PISO_Z, 1.6, 6)]
    HR = cv2.findHomography(np.float32(_s), np.float32([placa_xyz(X_DER, a, c) for a, c in _s]))[0]
    q2 = np.linalg.inv(HR) @ np.stack([xx.ravel(), yy.ravel(), np.ones(W * H)])
    YR, ZR = (q2[:2] / q2[2]).reshape(2, H, W)
    # esquina: recta imagen de (X_DER, 0, z)
    e0, e1 = placa_xyz(X_DER, 0, PISO_Z), placa_xyz(X_DER, 0, 1.6)
    x_esq = e0[0] + (e1[0] - e0[0]) * (yy - e0[1]) / (e1[1] - e0[1])
    derecha = xx > x_esq
    U = np.where(derecha, -YR / ANCHO, U)
    Z = np.where(derecha, ZR, Z)
    V = (Z - Z_TOPE) / ALTO


def tope_nuestro(x):
    """y del borde real del zócalo en la columna x."""
    xs = np.atleast_1d(x).astype(np.float64)
    out = []
    for px in xs:
        # recta Z = Z_TOPE: dos puntos de la pared y la columna px
        a, b = HM @ [-1.5, Z_TOPE, 1], HM @ [1.5, Z_TOPE, 1]
        a, b = a[:2] / a[2], b[:2] / b[2]
        out.append(a[1] + (b[1] - a[1]) * (px - a[0]) / (b[0] - a[0]))
    return np.array(out)


# ---- zona: pared enchapada, menos lo que tiene delante ----
gris = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
zona = np.zeros((H, W), np.uint8)


def y_union(x, d):
    return UNION[0] * x + UNION[1] - d


if BANERA:
    pd = [placa_xyz(X_DER, yv, PISO_Z) for yv in (0, -3)]
    cv2.fillPoly(zona, [np.int32([[251, 0], [W, 0], [W, H], *[p - [0, 6] for p in pd[::-1]], [440, y_union(440, 6)],
                                  [0, H + 90], [0, 930], [338, 838], [338, 806], [306, 806]])], 1)
    cv2.fillPoly(zona, [np.int32([*pd, [W + 400, H + 400], [W + 400, -10]])], 1)
else:
    cv2.fillPoly(zona, [np.int32([[251, 0], [1219, 0], [1219, y_union(1219, 6)], [440, y_union(440, 6)], [0, H + 90],
                                  [0, 930], [338, 838], [338, 806], [306, 806]])], 1)
# hasta el marco de la ventana (la IA deja un derrame blanco sin enchapar junto al marco)
marco_v = cv2.morphologyEx((gris < 70).astype(np.uint8), cv2.MORPH_OPEN, np.ones((1, 7), np.uint8))  # sin juntas finas
marco_v = cv2.morphologyEx(marco_v, cv2.MORPH_OPEN, np.ones((31, 1), np.uint8))
for yv in range(0, 805):  # hasta el canto del alféizar
    oscuro = np.nonzero(marco_v[yv, 200:380])[0]
    if len(oscuro):
        zona[yv, 200:200 + oscuro.max() + 2] = 0
        zona[yv, 200 + oscuro.max() + 2:400] = 1
zona[:, :200] = 0
espejo = np.zeros((H, W), np.uint8)
espejo[:500, 540:1060] = gris[:500, 540:1060] < 120
espejo = cv2.morphologyEx(espejo, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
_, et, est, _ = cv2.connectedComponentsWithStats(espejo)
espejo = (et == 1 + int(np.argmax(est[1:, cv2.CC_STAT_AREA]))).astype(np.uint8)  # solo el disco, no las juntas
espejo = cv2.morphologyEx(espejo, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31)))
zona[cv2.dilate(espejo, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))) > 0] = 0
for c, r in (((457, 182), 80), ((1136, 140), 72)):  # lámparas y sus cordones
    cv2.circle(zona, c, r, 0, -1)
zona[:110, 449:461] = 0
zona[:75, 1132:1145] = 0
toallero = np.zeros((H, W), np.uint8)
toallero[500:560, 1060:1240] = gris[500:560, 1060:1240] < 90
toallero = cv2.morphologyEx(toallero, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))  # sin juntas
zona[cv2.dilate(toallero, np.ones((9, 9), np.uint8)) > 0] = 0
gc = np.full((H, W), cv2.GC_BGD, np.uint8)
gc[515:795, 1075:1255] = cv2.GC_PR_BGD
cv2.fillPoly(gc, [np.int32([[1100, 560], [1237, 528], [1242, 752], [1115, 784], [1092, 772]])], int(cv2.GC_PR_FGD))
cv2.fillPoly(gc, [np.int32([[1120, 575], [1225, 550], [1228, 740], [1125, 765]])], int(cv2.GC_FGD))
cv2.grabCut(im, gc, None, np.zeros((1, 65)), np.zeros((1, 65)), 6, cv2.GC_INIT_WITH_MASK)
toalla = np.isin(gc, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.uint8)
toalla = cv2.morphologyEx(toalla, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
zona[cv2.dilate(toalla, np.ones((5, 5), np.uint8)) > 0] = 0

# ---- borde del zócalo en la IA: la junta oscura entre azulejo y terrazo, por tramos ----
lum = fl @ np.float32([.114, .587, .299])
cs, ys = [], []
for x0 in range(300, 1200, 40):
    if x0 > 1040 and x0 < 1240:   # la toalla tapa
        continue
    perfil = lum[700:900, x0:x0 + 40].mean(1)
    cs.append(x0 + 20)
    ys.append(700 + int(np.argmin(np.convolve(perfil, np.ones(3) / 3, 'same')[2:-2])) + 2)
cs, ys = np.array(cs), np.array(ys)
for _ in range(3):  # recta robusta
    m, b = np.polyfit(cs, ys, 1)
    r = np.abs(ys - (m * cs + b))
    ok = r < max(4, np.percentile(r, 80))
    cs, ys = cs[ok], ys[ok]
m, b = np.polyfit(cs, ys, 1)
print('ZOCALO_IA y = %.4f x + %.1f (residuo %.1f px)' % (m, b, np.abs(ys - (m * cs + b)).max()))

# ---- luz: fondo sin juntas ni granos (mediana local + inpaint) ----
med = cv2.medianBlur(im, 31).astype(np.float32)
lm = med @ np.float32([.114, .587, .299])
croma = fl.max(2) - fl.min(2)
linea = cv2.morphologyEx(lum, cv2.MORPH_BLACKHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))  # juntas finas
base = (lum > .86 * lm) & (croma < 10 + .10 * lum) & (linea < np.where(xx < 420, 2.5, 6))
banda_ia = yy > m * xx + b - 6                       # donde la IA puso terrazo: más estricto (granos pequeños)
base &= ~banda_ia | ((lum > .93 * lm) & (croma < 8 + .08 * lum))
granos = cv2.dilate((~base).astype(np.uint8), np.ones((3, 3), np.uint8))
granos = np.where(banda_ia, cv2.dilate(granos, np.ones((5, 5), np.uint8)), granos)
granos[zona == 0] = 0
# Convolución normalizada (solo fondo limpio): no arrastra el color de los granos como el inpaint.
limpio = ((granos == 0) & (zona > 0)).astype(np.float32)
luz = np.zeros_like(fl)
cubierto = np.zeros((H, W), np.float32)
for sig in (2, 5, 12, 30):
    wv = cv2.GaussianBlur(limpio, (0, 0), sig)
    lv = cv2.GaussianBlur(fl * limpio[..., None], (0, 0), sig) / np.maximum(wv, 1e-4)[..., None]
    k = np.clip(wv / .35, 0, 1) * (1 - cubierto)
    luz += lv * k[..., None]
    cubierto += k
luz = np.where(cubierto[..., None] > .99, luz, luz + fl * (1 - cubierto)[..., None])
luz = np.where(zona[..., None] > 0, luz, fl)
if BANERA:
    # Zona de los paneles terracota: su luminancia sin listones ni planta, llevada al blanco de la pared.
    panel = (xx > BORDE_PANEL_X + 3) & (yy < UNION[0] * xx + UNION[1] - 4)
    lp = lum.copy()
    lp = cv2.morphologyEx(lp, cv2.MORPH_CLOSE, np.ones((1, 17), np.uint8))
    lp = cv2.morphologyEx(lp, cv2.MORPH_OPEN, np.ones((1, 17), np.uint8))
    planta = cv2.imread(str(A / 'generados/midcentury/banera/planta-intento4.png'), 0) > 127
    hueco = cv2.dilate((planta | ~panel).astype(np.uint8), np.ones((15, 15), np.uint8))
    p2 = cv2.resize(lp, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
    h2 = cv2.resize(hueco, (W // 2, H // 2), interpolation=cv2.INTER_NEAREST)
    lp = cv2.resize(cv2.inpaint(np.clip(p2, 0, 255).astype(np.uint8), h2, 12, cv2.INPAINT_TELEA), (W, H),
                    interpolation=cv2.INTER_CUBIC).astype(np.float32)
    lp = cv2.GaussianBlur(lp, (0, 0), 1.5)
    ref_b = (zona > 0) & (xx > 1100) & (xx < 1210) & (yy > 150) & (yy < 480) & base
    ref_p = panel & ~planta & (xx > 1240) & (xx < 1350) & (yy > 150) & (yy < 480)
    k = np.median(luz[ref_b] @ np.float32([.114, .587, .299])) / np.median(lp[ref_p])
    tono_b = np.median(luz[ref_b], 0)
    tono_b /= tono_b @ np.float32([.114, .587, .299])
    luz_p = (lp * k)[..., None] * tono_b
    luz_p = np.where(derecha[..., None], luz_p * 1.06, luz_p)           # la pared derecha mira a la ventana
    sombra_esq = 1 - .10 * np.exp(-np.abs(xx - x_esq) / 18)            # oclusión suave en la esquina
    luz_p *= sombra_esq[..., None]
    fundido = np.clip((xx - BORDE_PANEL_X) / 6, 0, 1)[..., None] * panel[..., None]
    luz = luz * (1 - fundido) + luz_p * fundido
    print('LUZ_PANELES k', round(float(k), 3))
razon_ia = fl / np.maximum(luz, 1)

# ---- material: azulejo blanco vertical ----
dUx, dVy = np.abs(np.gradient(U, axis=1)) + 1e-6, np.abs(np.gradient(V, axis=0)) + 1e-6


def junta(t, d_px, ancho_u):
    """Cobertura 0..1 de la junta y distancia (en m) al borde, en la dirección t (unidades de pieza)."""
    d = np.minimum(t % 1, 1 - t % 1)
    return np.clip(.5 + (ancho_u / 2 - d) / d_px, 0, 1), d


cu, du = junta(U, dUx, JUNTA / ANCHO)
cv_, dv = junta(V, dVy, JUNTA / ALTO)
cob = np.maximum(cu, cv_)
bisel = 1 - .07 * np.clip(1 - np.minimum(du * ANCHO, dv * ALTO) / .005, 0, 1) ** 2
tono = np.random.default_rng(22).normal(1, .010, (128, 128))
pieza = tono[np.floor(V).astype(int) % 128, np.floor(U).astype(int) % 128]
GRANO_JUNTA = np.float32([.29, .30, .31])           # BGR, junta grafito
az = ((pieza * bisel)[..., None] * (1 - cob[..., None]) + GRANO_JUNTA * cob[..., None])

# ---- material: terrazo, con los granos de la IA llevados a la franja real ----
yu = UNION[0] * xx + UNION[1]
y_ia = m * xx + b + 4                                # justo bajo la junta de la IA
y_no = tope_nuestro(np.arange(W))[None, :].repeat(H, 0).astype(np.float32)
if BANERA:  # en la pared derecha el borde es la recta z = Z_TOPE de ese plano
    _a, _b = placa_xyz(X_DER, 0, Z_TOPE), placa_xyz(X_DER, -2, Z_TOPE)
    y_der = _a[1] + (_b[1] - _a[1]) * (xx - _a[0]) / (_b[0] - _a[0])
    y_no = np.where(derecha, y_der, y_no).astype(np.float32)
t = np.clip((yy - y_no) / np.maximum(yu - y_no, 1), 0, 1)
src_y = (y_ia + t * (yu - y_ia)).astype(np.float32)
terr = cv2.remap(razon_ia, xx, src_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
terr /= np.median(terr[(zona > 0) & (yy > y_no + 10) & base], 0)  # fondo del terrazo = 1
if BANERA:
    # A la derecha del antiguo borde de los paneles: muestra rectificada (2 mm/px) en coordenadas de cada pared.
    mu = cv2.imread(str(A / 'generados/midcentury/banera/terrazo-muestra.png')).astype(np.float32)
    mu /= np.median(mu.reshape(-1, 3), 0)
    hor = np.where(derecha, -YR + 0.37, X - X_PANEL + 0.11)        # m a lo largo de la pared
    ver = (Z_TOPE - Z)                                              # m bajo el borde del zócalo
    mx = (hor / .002).astype(np.float32)
    my = (ver / .002).astype(np.float32)
    terr_m = cv2.remap(mu, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    junta_losa = np.clip(1.2 - np.abs(X - X_PANEL) / np.abs(np.gradient(X, axis=1)), 0, 1)[..., None]
    terr_m = terr_m * (1 - junta_losa) + GRANO_JUNTA * 1.6 * junta_losa
    der_panel = ((xx > BORDE_PANEL_X) | derecha)[..., None]
    terr = np.where(der_panel, terr_m, terr)
# junta del borde del zócalo
gz = np.abs(np.gradient(Z, axis=0)) + 1e-9
dz = np.abs(Z - Z_TOPE) / gz
cz = np.clip(.5 + (JUNTA / 2 / gz - dz), 0, 1)[..., None]
abajo = suave = np.clip((yy - y_no) + .5, 0, 1)[..., None]
mat = az * (1 - abajo) + terr * abajo
mat = mat * (1 - cz) + GRANO_JUNTA * cz

blanco = np.median(luz[(zona > 0) & (yy < y_no - 20) & base], 0)
print('BLANCO_LUZ_BGR', blanco.round(1))
peso = cv2.GaussianBlur(zona.astype(np.float32), (0, 0), 1.0)[..., None]
grano = np.random.default_rng(7).normal(0, 1.0, (H, W, 1))
pared = luz * mat + grano
cv2.imwrite(sys.argv[2], np.clip(fl * (1 - peso) + pared * peso + .5, 0, 255).astype(np.uint8))
if '--mascara' in sys.argv:
    cv2.imwrite(sys.argv[2] + '-zona.png', zona * 255)
    cv2.imwrite(sys.argv[2] + '-luz.png', np.clip(luz, 0, 255).astype(np.uint8))
