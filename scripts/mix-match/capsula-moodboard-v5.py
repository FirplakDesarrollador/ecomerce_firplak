"""Mid-century "moodboard azul" (Opción F, 2026-12-22): plaster celeste, enchapado de piezas cápsula con lechada roja,
piso Calacatta y bañera con faldón enchapado.

La IA (generados/midcentury/moodboard-azul/intento7) pone bien el estilo, la luz, el plaster, el espejo, la lámpara y
la repisa con el florero, pero no la retícula del enchapado ni el piso. Aquí se separa su luz y se vuelve a colocar el
material con la cámara v5:
  - enchapado: piezas 5,5 x 30 cm (paso) con puntas redondas y lechada roja, filas desde el piso hasta TOPE
    (3 filas = 0,90 m; bajo el alféizar las piezas van cortadas rectas), columnas desde la esquina derecha, en la pared del fondo, la derecha y el faldón de la bañera;
  - piso: losa de Calacatta en planta (IA, marmol-8.png) con el plano del piso, en el lienzo y en la franja, con la
    luz del piso de la IA (lienzo) y de la franja base (franja);
  - bañera y ducha: render 3D con faldón liso (banera-midcentury-blender-v5.py --faldon-liso).

  python scripts/mix-match/capsula-moodboard-v5.py <ia-1800.png> <render-dir> <franja-base.png> <salida-dir>
         [--kelvin 5500] [--contraste 0.0-1.0]

Escribe placa.png (1800x1200), franja.png (1800x150) y decoracion.png (bañera y ducha, 1800x1350).
--contraste oscurece un poco el fondo detrás del mueble (plaster y enchapado) para que el producto se separe.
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
HT = H + EX
PISO_Z = -0.29
ANCHO, ALTO, JUNTA = 0.055, 0.30, 0.004       # paso de la pieza y lechada, m
FILAS = 3                                      # 0,90 m, la altura del enchapado de la IA
TOPE = FILAS * ALTO                            # m sobre el piso
Z_TOPE = PISO_Z + TOPE
X_DER = 1.60                                   # cara de la pared derecha
X_FALDON = 0.80                                # cara del faldón de la bañera (plano x = 0,80)
BORDE_Z = 0.255
LUMW = np.float32([.114, .587, .299])
ia_p, rdir, franja_p, out = sys.argv[1:5]
rdir, out = Path(rdir), Path(out)
out.mkdir(parents=True, exist_ok=True)
KELVIN = float(sys.argv[sys.argv.index('--kelvin') + 1]) if '--kelvin' in sys.argv else None
SIN_OBJ = sys.argv[sys.argv.index('--sin-objetos') + 1] if '--sin-objetos' in sys.argv else None
CAUSTICAS = float(sys.argv[sys.argv.index('--causticas') + 1]) if '--causticas' in sys.argv else 1.0
DORADO = float(sys.argv[sys.argv.index('--dorado') + 1]) if '--dorado' in sys.argv else 0.0
CONTRASTE = float(sys.argv[sys.argv.index('--contraste') + 1]) if '--contraste' in sys.argv else 0.0

ia = cv2.resize(cv2.imread(ia_p), (W, H), interpolation=cv2.INTER_AREA).astype(np.float32)
base_fr = cv2.resize(cv2.imread(franja_p), (W, EX)).astype(np.float32)
lienzo = np.vstack([ia, base_fr])

# ---------------- geometría ----------------
e = json.loads((A / 'encuadre-v5.json').read_text(encoding='utf-8'))
(rx, _, rz), C = e['camera_rotation'], np.array(e['camera_position'])
f, (sx, sy) = e['environment_lens_mm'] / 36, e['environment_shift']
R = (np.array([[math.cos(rz), -math.sin(rz), 0], [math.sin(rz), math.cos(rz), 0], [0, 0, 1]])
     @ np.array([[1, 0, 0], [0, math.cos(rx), -math.sin(rx)], [0, math.sin(rx), math.cos(rx)]]))


def camara(x, y, z):
    p = R.T @ (np.array([x, y, z]) - C)
    return np.array([W / 2 + (p[0] / -p[2] * f - sx) * W, H / 2 - (p[1] / -p[2] * f - sy) * W])


UNION = ((879 - 1166) / 980, 1166 + 560 * (1166 - 879) / 980)   # recta publicada pared-piso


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
G, _ = cv2.findHomography(np.float32(_s), np.float32(_d))       # cámara Blender -> placa


def placa(x, y, z):
    v = G @ [*camara(x, y, z), 1]
    return v[:2] / v[2]


def plano(puntos3d, uv):
    """Homografía imagen -> (u, v) de un plano, desde puntos 3D y sus coordenadas en el plano."""
    Hp = cv2.findHomography(np.float32(uv), np.float32([placa(*p) for p in puntos3d]))[0]
    q = np.linalg.inv(Hp) @ np.stack([xx.ravel(), yy.ravel(), np.ones(W * HT)])
    return (q[:2] / q[2]).reshape(2, HT, W)


yy, xx = np.mgrid[0:HT, 0:W].astype(np.float32)
_g = [(a, c) for a in np.linspace(-1.5, 1.6, 6) for c in np.linspace(PISO_Z, 1.5, 6)]
XB, ZB = plano([(a, 0, c) for a, c in _g], _g)                                  # pared del fondo
_g = [(a, c) for a in np.linspace(-2, 0, 6) for c in np.linspace(PISO_Z, 1.6, 6)]
YR, ZR = plano([(X_DER, a, c) for a, c in _g], _g)                              # pared derecha
_g = [(a, c) for a in np.linspace(-2, 0, 6) for c in np.linspace(PISO_Z, BORDE_Z, 4)]
YF, ZF = plano([(X_FALDON, a, c) for a, c in _g], _g)                           # faldón
_g = [(a, c) for a in np.linspace(-1.6, 1.6, 6) for c in np.linspace(-3.5, 0, 6)]
XP, YP = plano([(a, c, PISO_Z) for a, c in _g], _g)                             # piso
e0, e1 = placa(X_DER, 0, PISO_Z), placa(X_DER, 0, 1.6)
x_esq = e0[0] + (e1[0] - e0[0]) * (yy - e0[1]) / (e1[1] - e0[1])
derecha = xx > x_esq
p0, p1 = placa(X_DER, 0, PISO_Z), placa(X_DER, -3, PISO_Z)
y_piso_der = p0[1] + (p1[1] - p0[1]) * (xx - p0[0]) / (p1[0] - p0[0])
y_union = UNION[0] * xx + UNION[1]
piso = np.where(derecha, yy > y_piso_der, yy > y_union)

# ---------------- bañera y ducha (render 3D) ----------------


def leer16(n):
    im = cv2.imread(str(rdir / n), cv2.IMREAD_UNCHANGED).astype(np.float32)
    return im / (65535 if im.max() > 255 else 255)


def a_placa(im):
    return cv2.warpPerspective(im, G, (W, HT), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


obj = a_placa(leer16('objeto.png'))
alfa = obj[..., 3]
rgb = obj[..., :3] / np.maximum(alfa, 1e-4)[..., None]
con, sin = a_placa(leer16('sombra-con.png')[..., :3]), a_placa(leer16('sombra-sin.png')[..., :3])
faldon = np.zeros((HT, W), np.uint8)
cv2.fillPoly(faldon, [np.int32([placa(X_FALDON, 0, BORDE_Z - .006), placa(X_FALDON, -3, BORDE_Z - .006),
                                placa(X_FALDON, -3, PISO_Z), placa(X_FALDON, 0, PISO_Z)])], 1)
faldon_w = cv2.GaussianBlur(faldon.astype(np.float32), (0, 0), .8)   # sin escalones en el canto
faldon = (faldon > 0) & (alfa > .5)

# ---------------- objetos de la pared: espejo y repisa fuera ----------------
# La IA puso el espejo demasiado bajo (tocaba los grifos) y la repisa de frente, sin la fuga de la pared.
# Se quitan con una variante de la IA sin ellos (--sin-objetos) y se vuelven a poner más abajo en el script.
ia_orig = ia.copy()
g8 = cv2.cvtColor(ia.astype(np.uint8), cv2.COLOR_BGR2GRAY)
bordes = cv2.dilate(cv2.Canny(g8, 30, 90), np.ones((3, 3), np.uint8))
ff = bordes.copy()
mm = np.zeros((H + 2, W + 2), np.uint8)
mm[1:-1, 1:-1] = bordes > 0
cv2.floodFill(ff, mm, (780, 300), 128, flags=4 | (128 << 8))
espejo_ia = (ff == 128).astype(np.uint8)
hsv = cv2.cvtColor(ia.astype(np.uint8), cv2.COLOR_BGR2HSV)
repisa_ia = (((hsv[..., 0] < 15) | (hsv[..., 0] > 170)) & (hsv[..., 1] > 120) & (hsv[..., 2] > 90))
repisa_ia[:520] = 0
repisa_ia[640:] = 0
repisa_ia[:, :300] = 0
repisa_ia[:, 620:] = 0
tono_rep = np.median(ia[repisa_ia], 0)
florero = np.zeros((H, W), np.uint8)
caja = (slice(415, 584), slice(425, 510))
florero[caja] = ((hsv[caja][..., 1] >= 16) & (hsv[caja][..., 1] <= 125) & (hsv[caja][..., 2] > 95)).astype(np.uint8)
florero = cv2.morphologyEx(florero, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
n_, et_, est_, _ = cv2.connectedComponentsWithStats(florero)
florero = (et_ == 1 + int(np.argmax(est_[1:, cv2.CC_STAT_AREA]))).astype(np.uint8)
# florero entero (cara de sombra incluida): cada fila se llena entre sus bordes, sin huecos
_ys, _xs = np.nonzero(florero)
for y in range(_ys.min(), _ys.max() + 1):
    xs_ = _xs[_ys == y]
    if xs_.size:
        florero[y, xs_.min():xs_.max() + 1] = 1
flor_col = ia.copy()
BASE_FLOR = (int(_ys.max()), float(_xs.mean()))
if SIN_OBJ:
    limpia = cv2.resize(cv2.imread(SIN_OBJ), (W, H), interpolation=cv2.INTER_AREA).astype(np.float32)
    zona = np.zeros((H, W), np.float32)
    zona[:, 330:1010] = 1
    zona *= (ZB[:H] > Z_TOPE + .03)
    zona[120:590, 300:618] = 0                       # ramas, florero y sus sombras: los de la IA
    zona = np.maximum(zona, cv2.dilate(repisa_ia.astype(np.uint8), np.ones((25, 25), np.uint8)).astype(np.float32))
    zona[florero > 0] = 0
    zona = cv2.GaussianBlur(zona, (0, 0), 9)
    ia = ia * (1 - zona[..., None]) + limpia * zona[..., None]
    lienzo[:H] = ia

# ---------------- zonas ----------------
gris = cv2.cvtColor(np.clip(ia, 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY)
osc = (gris < 70).astype(np.uint8)
marco_v = cv2.morphologyEx(cv2.morphologyEx(osc, cv2.MORPH_OPEN, np.ones((1, 7), np.uint8)), cv2.MORPH_OPEN,
                           np.ones((31, 1), np.uint8))
borde_ventana = np.zeros(H, np.float32)
ultimo = 0
for y in range(H):
    b = np.nonzero(marco_v[y, :420])[0]
    ultimo = b.max() + 3 if len(b) and y < 830 else (ultimo if y < 830 else 0)
    borde_ventana[y] = ultimo
alfeizar = np.zeros((HT, W), np.uint8)
cv2.fillPoly(alfeizar, [np.int32([[0, 800], [296, 800], [296, 806], [338, 816], [338, 837], [0, 922]])], 1)   # piedra del alféizar (IA)
fuera_ventana = (xx >= np.pad(borde_ventana, (0, EX))[:, None]) & (alfeizar == 0)
Z = np.where(derecha, ZR, ZB)
pared = ~piso & fuera_ventana
cerca_tope = (Z < Z_TOPE + .05)
zona_enchape = pared & cerca_tope

# toalla y toallero de la IA (quedan encima del enchapado)
lum = ia @ LUMW
gc = np.full((H, W), cv2.GC_BGD, np.uint8)
gc[480:820, 1040:1290] = cv2.GC_PR_BGD
cv2.fillPoly(gc, [np.int32([[1100, 540], [1240, 520], [1245, 760], [1110, 785]])], int(cv2.GC_PR_FGD))
cv2.fillPoly(gc, [np.int32([[1125, 575], [1220, 560], [1222, 730], [1130, 750]])], int(cv2.GC_FGD))
cv2.grabCut(np.clip(ia, 0, 255).astype(np.uint8), gc, None, np.zeros((1, 65)), np.zeros((1, 65)), 6,
            cv2.GC_INIT_WITH_MASK)
toalla = np.isin(gc, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.uint8)
toalla = cv2.morphologyEx(toalla, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
limite = np.zeros((H, W), np.uint8)
cv2.fillPoly(limite, [np.int32([[1088, 530], [1246, 515], [1250, 770], [1095, 795]])], 1)
toalla &= limite                                            # sin las piezas vecinas que GrabCut confunde
herraje = np.zeros((H, W), np.uint8)
herraje[480:600, 1040:1260] = gris[480:600, 1040:1260] < 80
herraje = cv2.morphologyEx(herraje, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
encima = np.zeros((HT, W), np.uint8)
encima[:H] = cv2.dilate(toalla | herraje, np.ones((7, 7), np.uint8))
zona_enchape &= encima == 0
if '--debug' in sys.argv:
    cv2.imwrite(str(out / 'encima.png'), encima * 255)

# ---------------- luz de la IA ----------------
med = cv2.medianBlur(np.clip(ia, 0, 255).astype(np.uint8), 31).astype(np.float32)
lm = med @ LUMW
croma = ia.max(2) - ia.min(2)
rojo = (ia[..., 2] - ia[..., 1] > 35) & (ia[..., 2] > 120)


def conv_normalizada(img, limpio, sigmas):
    luz = np.zeros_like(img)
    cub = np.zeros(img.shape[:2], np.float32)
    for sg in sigmas:
        wv = cv2.GaussianBlur(limpio, (0, 0), sg)
        lv = cv2.GaussianBlur(img * limpio[..., None], (0, 0), sg) / np.maximum(wv, 1e-4)[..., None]
        k = np.clip(wv / .35, 0, 1) * (1 - cub)
        luz += lv * k[..., None]
        cub += k
    return luz + img * (1 - cub)[..., None]


# enchapado: el blanco de las piezas, sin lechada ni brillos de canto
zona_ia = zona_enchape[:H]
azul = (ia[..., 0] > ia[..., 2] + 6) & (croma < 60) & (lum > .80 * lm)
sin_rojo = ~cv2.dilate(rojo.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
pieza_ia = zona_ia & sin_rojo & ~azul & (lum > .80 * lm) & (croma < 22 + .08 * lum)
plaster_ia = zona_ia & azul
# donde nuestro enchapado sube más que el de la IA, la luz sale de su plaster: llevado al blanco de la pieza
banda = (np.abs(Z[:H] - (PISO_Z + .85)) < .15) & (xx[:H] > 380) & (xx[:H] < 1040)
K_PL = float(np.median((ia @ LUMW)[pieza_ia & banda]) / np.median((ia @ LUMW)[plaster_ia & banda]))
tono_pieza = np.median(ia[pieza_ia & banda], 0)
tono_pieza /= tono_pieza @ LUMW
fuente = np.where(plaster_ia[..., None], (ia @ LUMW)[..., None] * K_PL * tono_pieza, ia)
limpio = (pieza_ia | plaster_ia).astype(np.float32)
luz_ench = conv_normalizada(fuente, limpio, (3, 7, 16, 40))
print('K_PLASTER', round(K_PL, 3))
# piso: el blanco del mármol, sin vetas
zp = piso[:H]
limpio_p = (zp & (lum > .84 * lm) & (croma < 18 + .08 * lum)).astype(np.float32)
luz_piso = conv_normalizada(ia, limpio_p, (5, 12, 30, 70))
# franja: la luz del piso de la franja base (terrazo), sin granos, llevada al nivel del piso IA en la costura
fl_b = base_fr
lm_b = cv2.medianBlur(np.clip(fl_b, 0, 255).astype(np.uint8), 31).astype(np.float32) @ LUMW
lum_b = fl_b @ LUMW
lim_b = ((lum_b > .9 * lm_b) & ((fl_b.max(2) - fl_b.min(2)) < 14 + .08 * lum_b)).astype(np.float32)
luz_fr = conv_normalizada(fl_b, lim_b, (5, 12, 30, 70))
# costura: la franja sigue la luz del lienzo en su última fila (piso o pared según la columna)


def coser(luz_lienzo, mascara):
    """Luz de la franja llevada, columna a columna, al nivel de luz_lienzo en la costura (solo columnas de mascara)."""
    m = mascara[H - 12:H].mean(0) > .5
    a = luz_lienzo[H - 12:H].mean(0)
    b = luz_fr[:12].mean(0)
    r = np.where(m[:, None], a / np.maximum(b, 1), np.nan)
    idx = np.arange(W)
    for c in range(3):  # columnas sin dato: el valor más cercano
        ok = ~np.isnan(r[:, c])
        r[:, c] = np.interp(idx, idx[ok], r[ok, c]) if ok.any() else 1
    r = cv2.GaussianBlur(r[None].astype(np.float32), (0, 0), 25)[0]
    return luz_fr * r[None]


luz_p = np.vstack([luz_piso, coser(luz_piso, piso)])
luz_e = np.vstack([luz_ench, coser(luz_ench, ~piso)])

# lechada: su color relativo a la luz, medido en la IA
lech = ia[zona_ia & rojo] / np.maximum(luz_ench[zona_ia & rojo], 1)
LECHADA = np.median(lech, 0).astype(np.float32)
print('LECHADA_BGR_REL', LECHADA.round(3))

# ---------------- enchapado de cápsulas ----------------


def capsulas(u_m, v_m, px_m, tope=None, recto=None):
    """Albedo (BGR) del enchapado. u_m, v_m: m a lo largo y sobre el piso; px_m: tamaño del píxel en m.
    recto: piezas largas sin puntas, cortadas rectas contra el alféizar (sin tiras cortas bajo él)."""
    U, V = u_m / ANCHO, v_m / ALTO
    fu, fv = U - np.floor(U), V - np.floor(V)
    w, h = ANCHO - JUNTA, ALTO - JUNTA
    r = w / 2
    lx = (fu - .5) * ANCHO
    ly = (fv - .5) * ALTO
    py = np.maximum(np.abs(ly) - (h / 2 - r), 0)
    if recto is not None:
        py = np.where(recto, 0, py)
    d = np.sqrt(lx ** 2 + py ** 2) - r                       # < 0 dentro de la pieza
    cob = np.clip(.5 - d / px_m, 0, 1)                       # pieza
    canto = 1 - .10 * np.clip(1 + d / .006, 0, 1) ** 2       # canto redondeado algo más oscuro
    brillo = 1 + .05 * np.exp(-((lx + .25 * w) / (.18 * w)) ** 2) * (np.abs(ly) < h / 2 - r)
    tono = np.random.default_rng(31).normal(1, .012, (256, 256))
    pieza = tono[np.floor(V).astype(int) % 256, np.floor(U).astype(int) % 256]
    blanco = (pieza * canto * brillo)[..., None] * np.float32([1, 1, 1])
    alb = blanco * cob[..., None] + LECHADA * (1 - cob[..., None])
    if tope is not None:  # sobre la última fila: plaster entre las puntas
        sobre = (v_m > TOPE - r) & (cob < 1)
        return alb, cob, sobre
    return alb, cob, None


def px_m(u, v):
    gu = np.hypot(np.gradient(u, axis=1), np.gradient(u, axis=0))
    gv = np.hypot(np.gradient(v, axis=1), np.gradient(v, axis=0))
    return np.maximum(np.minimum(gu, gv), 1e-5)


u_pared = np.where(derecha, -YR, X_DER - XB)                # columnas desde la esquina
v_pared = Z - PISO_Z
# Bajo el alféizar no quedan tiras de 7 cm: la pieza de la 2.ª fila sube entera y se corta recta contra él.
col_p = np.floor(u_pared / ANCHO)
bajo_sill = yy > 922 - 85 / 338 * xx - 3
cols_sill = np.unique(col_p[(xx < 326) & bajo_sill & (np.abs(v_pared - ALTO * 2) < .02)])
bajo_alfeizar = None   # el patrón sigue igual bajo el alféizar; la piedra solo tapa (corte recto en su borde)
alb_p, cob_p, sobre_p = capsulas(u_pared, v_pared, px_m(u_pared, v_pared), tope=True, recto=bajo_alfeizar)
dentro = zona_enchape & (v_pared < TOPE)
# plaster entre las puntas de la última fila y sobre el enchapado de la IA: el plaster limpio de la IA (azulado,
# sin objetos ni enchapado), extendido hacia abajo por convolución normalizada
lim_pl = np.zeros((HT, W), np.float32)
lim_pl[:H] = (azul & ~piso[:H] & fuera_ventana[:H] & (Z[:H] > Z_TOPE + .02) & ~rojo).astype(np.float32)
lim_pl[:H] *= cv2.erode((lim_pl[:H] > 0).astype(np.uint8), np.ones((7, 7), np.uint8)).astype(np.float32)
plaster = conv_normalizada(lienzo, lim_pl, (3, 8, 20, 50, 120))

ench = luz_e * alb_p
ench = np.where(sobre_p[..., None], plaster * (1 - cob_p[..., None]) + luz_e * alb_p * cob_p[..., None], ench)
# lo que queda entre el tope y lo que la IA había enchapado: plaster
resto = zona_enchape & ~dentro
peso = cv2.GaussianBlur(dentro.astype(np.float32), (0, 0), .7)[..., None]
comp = lienzo * (1 - peso) + ench * peso
comp = np.where(resto[..., None], plaster, comp)

# ---------------- espejo, halo y repisa, con la perspectiva de la pared ----------------
Hw = cv2.findHomography(np.float32(_gw := [(a, c) for a in np.linspace(-1.5, 1.6, 6) for c in np.linspace(PISO_Z, 1.5, 6)]),
                        np.float32([placa(a, 0, c) for a, c in _gw]))[0]
ex, ez = XB[:H][espejo_ia > 0], ZB[:H][espejo_ia > 0]
EX0, EX1, EZB, EZT = np.percentile(ex, .2), np.percentile(ex, 99.8), np.percentile(ez, .2), np.percentile(ez, 99.8)
EX0, EX1, EZB, EZT = EX0 + .007, EX1 - .007, EZB + .007, EZT - .007   # adentro del borde dentado del relleno
ER = (EX1 - EX0) / 2
SUBE = .19                                   # el borde de abajo sube 19 cm: queda sobre todos los grifos
EZN = EZB + SUBE
# misma forma: el arco de arriba queda, el de abajo sube entero y el tramo recto se acorta
zs = np.where(ZB >= EZT - ER, ZB, np.where(ZB <= EZN + ER, ZB - SUBE,
              (EZB + ER) + (ZB - (EZN + ER)) * ((EZT - ER) - (EZB + ER)) / ((EZT - ER) - (EZN + ER))))
q = Hw @ np.stack([XB.ravel(), zs.ravel(), np.ones(XB.size)])
mx, my = (q[0] / q[2]).reshape(HT, W).astype(np.float32), (q[1] / q[2]).reshape(HT, W).astype(np.float32)
esp_col = cv2.remap(ia_orig, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
# halo cálido (amarillo naranja) de la luz LED de atrás, sobre el plaster alrededor del espejo
qx = np.abs(XB - (EX0 + EX1) / 2)
qz = np.maximum(np.maximum((EZN + ER) - ZB, ZB - (EZT - ER)), 0)
d_esp = np.where(qz > 0, np.sqrt(qx ** 2 + qz ** 2) - ER, qx - ER)
pxw = np.float32(np.hypot(np.gradient(XB, axis=1), np.gradient(ZB, axis=1)))      # m por píxel
esp_nuevo = np.clip(.5 - d_esp / pxw, 0, 1) * (~piso & ~derecha)
# el espejo de la IA se muestrea un poco hacia adentro para no traer su borde dentado; el canto se dibuja
canto = np.clip(1 - np.abs(d_esp / pxw + 1.2) / 1.2, 0, 1)
esp_col = esp_col * (1 - .55 * canto[..., None]) + np.float32([238, 240, 242]) * .55 * canto[..., None]
halo = np.exp(-np.maximum(d_esp, 0) / .045) * (d_esp > -.01) * (~piso & ~derecha)
halo *= 1 - esp_nuevo
GANA_HALO = np.float32([.12, .42, .75])     # BGR: más rojo y verde que azul, amarillo naranja suave
comp = comp * (1 + GANA_HALO[None, None] * halo[..., None])
esp_col = esp_col * np.float32([.90, 1.0, 1.10])   # reflejo entonado con la luz cálida del cuarto
comp = comp * (1 - esp_nuevo[..., None]) + esp_col * esp_nuevo[..., None]
print('ESPEJO X %.2f..%.2f Z %.2f..%.2f -> abajo %.2f' % (EX0, EX1, EZB, EZT, EZN))


def a_pared_z(px, py, prof):
    """(x, z) de la tapa de la repisa, a 'prof' m de la pared, que cae en el píxel (px, py)."""
    xs, zs_ = np.meshgrid(np.linspace(-.9, -.2, 141), np.linspace(.3, 1.2, 181))
    pts = np.array([placa(a, -prof, c) for a, c in zip(xs.ravel(), zs_.ravel())])
    i = int(np.argmin(np.hypot(pts[:, 0] - px, pts[:, 1] - py)))
    return xs.ravel()[i], zs_.ravel()[i]


# repisa roja de 0,30 x 0,12 x 0,025 m; el florero de la IA se apoya en el centro de la tapa
RX, RZ = a_pared_z(465, 576, .06)
RX0, RX1, RD, RT = RX - .15, RX + .15, .12, .025
caras = [  # (puntos 3D, luz): el sol entra por la ventana de la izquierda
    ([(RX0, 0, RZ), (RX1, 0, RZ), (RX1, -RD, RZ), (RX0, -RD, RZ)], 1.06),            # tapa
    ([(RX0, -RD, RZ), (RX1, -RD, RZ), (RX1, -RD, RZ - RT), (RX0, -RD, RZ - RT)], .80),  # frente
    ([(RX0, 0, RZ), (RX0, -RD, RZ), (RX0, -RD, RZ - RT), (RX0, 0, RZ - RT)], 1.15),     # canto de la ventana
]
somb = np.zeros((HT, W), np.uint8)
cv2.fillPoly(somb, [np.int32([placa(RX0 + .02, 0, RZ - RT), placa(RX1 + .02, 0, RZ - RT),
                              placa(RX1 + .09, 0, RZ - RT - .06), placa(RX0 + .09, 0, RZ - RT - .06)])], 1)
somb = cv2.GaussianBlur(somb.astype(np.float32), (0, 0), 6)
comp = comp * (1 - .30 * somb[..., None])
capa_rep = np.zeros((HT, W, 3), np.float32)
cob_rep = np.zeros((HT, W), np.float32)
for pts, k in caras:
    mk = np.zeros((HT * 4, W * 4), np.uint8)
    cv2.fillPoly(mk, [np.int32([placa(*p) * 4 for p in pts])], 1)
    mk = cv2.resize(mk.astype(np.float32), (W, HT), interpolation=cv2.INTER_AREA)
    capa_rep = capa_rep * (1 - mk[..., None]) + (tono_rep * k)[None, None] * mk[..., None]
    cob_rep = np.maximum(cob_rep, mk)
comp = comp * (1 - cob_rep[..., None]) + capa_rep * cob_rep[..., None]
fw = np.zeros((HT, W), np.float32)
fw[:H] = cv2.GaussianBlur(florero.astype(np.float32), (0, 0), .7)
# sombra de contacto del florero sobre la tapa de la repisa
yb, xb = BASE_FLOR
contacto = np.zeros((HT, W), np.float32)
cv2.ellipse(contacto, (int(xb + 6), int(yb - 2)), (int((np.ptp(np.nonzero(florero[yb - 3])[0]) + 1) / 2 + 10), 9), 0, 0, 360, 1, -1)
contacto = cv2.GaussianBlur(contacto, (0, 0), 5) * cob_rep
comp = comp * (1 - .35 * contacto[..., None])
flor_l = lienzo.copy()
flor_l[:H] = flor_col
comp = comp * (1 - fw[..., None]) + flor_l * fw[..., None]
print('REPISA X %.2f Z %.2f' % (RX, RZ))

# ---------------- piso Calacatta ----------------
# Una losa de Calacatta en planta (IA, moodboard-azul/marmol-8.png, 2,4 m de lado) colocada con el plano del piso en
# el lienzo y en la franja, juntas cada 1,20 m, por la luz del piso de la IA (sol y reflejos sin vetas).
LADO = 2.4
mar = cv2.imread(str(A / 'generados/midcentury/moodboard-azul/marmol-8.png')).astype(np.float32)
mar /= np.percentile(mar @ LUMW, 75)
mpx = LADO / mar.shape[1]
mx = ((XP + 1.0) / mpx).astype(np.float32)
my = ((-YP + 0.15) / mpx).astype(np.float32)
alb_m = cv2.remap(mar, mx, my, cv2.INTER_AREA if False else cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
alb_m = cv2.GaussianBlur(alb_m, (0, 0), .5)
pxp = px_m(XP, YP)
jx = np.abs(((XP + 1.0) / 1.2 + .5) % 1 - .5) * 1.2
jy = np.abs(((-YP + .15) / 1.2 + .5) % 1 - .5) * 1.2
cj = np.clip(.5 + (.0008 - np.minimum(jx, jy)) / pxp, 0, 1)[..., None] * .6
alb_m = alb_m * (1 - cj) + np.float32([.70, .71, .72]) * cj
piso_all = luz_p * alb_m
pz = cv2.GaussianBlur(piso.astype(np.float32), (0, 0), .8)[..., None]
comp = comp * (1 - pz) + piso_all * pz

# ---------------- contraste: fondo un poco más bajo detrás del mueble ----------------
if CONTRASTE > 0:
    detras = np.exp(-(((xx - 900) / 520) ** 2 + ((yy - 560) / 420) ** 2))
    fondo = (~piso)[..., None]
    comp = np.where(fondo, comp * (1 - CONTRASTE * .22 * detras[..., None]), comp)

# ---------------- bañera: sombra, faldón enchapado y composición ----------------
razon = np.clip((con.mean(2) + 1e-3) / (sin.mean(2) + 1e-3), 0, 1)
razon = cv2.GaussianBlur(razon, (0, 0), 1.2)
comp = comp * razon[..., None]
ref = (xx > 1250) & (xx < 1600) & (yy > 560) & (yy < 760) & (alfa < .01) & dentro & (cob_p > .99)
ganancia = np.median(comp[ref], 0) / np.maximum(np.median(sin[ref], 0), 1e-4) * (.72 / .85)
print('GANANCIA', ganancia.round(1), 'REF_PX', int(ref.sum()), 'COMP', np.median(comp[ref], 0).round(1), 'SIN', np.median(sin[ref], 0).round(3))
tub = rgb * ganancia * .82
hombro = 200
tub = np.where(tub > hombro, hombro + 52 * (1 - np.exp(-(tub - hombro) / 52)), tub)
tono_w = np.median(luz_ench[zona_ia & (limpio > 0)], 0)
tono_w /= (tono_w * LUMW).sum() / LUMW.sum()
lum_t = (tub * LUMW).sum(2, keepdims=True) / LUMW.sum()
tub = np.minimum(lum_t * (1 + .45 * np.clip((lum_t - 40) / 80, 0, 1)), 235) * tono_w
# exposición del acrílico: la de la bañera blanca de la IA en el mismo sitio
cuerpo = (alfa > .99) & ~faldon & (yy < H) & (lum_t[..., 0] > 40) & (xx > 1300)
k_t = float(np.median((ia @ LUMW)[cuerpo[:H]]) / np.median((tub @ LUMW)[cuerpo]))
tub = np.minimum(tub * k_t, 245)
print('K_BANERA', round(k_t, 3))
# faldón: cápsulas sobre la luz del render (el faldón liso es blanco 0,80)
u_f, v_f = -YF, ZF - PISO_Z
alb_f, _, _ = capsulas(u_f, v_f, px_m(u_f, v_f))
lpf = cv2.GaussianBlur(lum_t[..., 0], (0, 0), 1.0)[..., None] * tono_w
blanco_f = faldon[:H] & (ia[..., 2] - ia[..., 1] < 20) & (lum > .8 * lm)
k_f = float(np.percentile((ia @ LUMW)[blanco_f], 60) / np.percentile((lpf[:H] @ LUMW / LUMW.sum())[blanco_f], 60))
lpf *= k_f
print('K_FALDON', round(k_f, 3))
moteado = cv2.GaussianBlur(comp @ LUMW, (0, 0), 6) / np.maximum(cv2.GaussianBlur(comp @ LUMW, (0, 0), 60), 1)
tub = tub * (1 - faldon_w[..., None]) + lpf * alb_f * np.clip(moteado, .8, 1.25)[..., None] ** .5 * faldon_w[..., None]
comp = comp * (1 - alfa[..., None]) + tub * alfa[..., None]

# ---------------- cáusticas de la bañera: el rebote de las hojas a ~18 % del sol ----------------
if CAUSTICAS < 1:
    def _caja(x, r):
        return cv2.blur(x, (2 * r + 1, 2 * r + 1))

    def _guiado(I, p, r, eps, w):
        n = _caja(w, r) + 1e-6
        mI, mp = _caja(I * w, r) / n, _caja(p * w, r) / n
        a_ = (_caja(I * p * w, r) / n - mI * mp) / (_caja(I * I * w, r) / n - mI * mI + eps)
        return _caja(a_ * w, r) / n * I + _caja((mp - a_ * mI) * w, r) / n

    wt = (alfa > .5).astype(np.float32)
    Lt = np.log(np.clip(comp, 1, 255) @ np.float32([.0722, .7152, .2126]) / 255)
    fino = _guiado(Lt, Lt, 3, 1e-4, wt)
    banda = np.clip(fino - _guiado(fino, fino, 28, .04, wt), -1.2, 1.2) * wt
    comp = comp * np.exp(-(1 - CAUSTICAS) * banda * 2.2)[..., None] ** (1 / 2.2)

# ---------------- temperatura de color ----------------
if KELVIN:
    def blanco_k(t):
        lam = np.arange(380, 781, 5) * 1e-9
        pl = 1 / (lam ** 5 * (np.exp(1.4388e-2 / (lam * t)) - 1))

        def g(x, mu, s1, s2):
            return np.exp(-.5 * ((x - mu) / np.where(x < mu, s1, s2)) ** 2)
        l = lam * 1e9
        xb = 1.056 * g(l, 599.8, 37.9, 31.0) + .362 * g(l, 442.0, 16.0, 26.7) - .065 * g(l, 501.1, 20.4, 26.2)
        yb = .821 * g(l, 568.8, 46.9, 40.5) + .286 * g(l, 530.9, 16.3, 31.1)
        zb = 1.217 * g(l, 437.0, 11.8, 36.0) + .681 * g(l, 459.0, 26.0, 13.8)
        XYZ = np.array([(pl * xb).sum(), (pl * yb).sum(), (pl * zb).sum()])
        M = np.array([[3.2406, -1.5372, -.4986], [-.9689, 1.8758, .0415], [.0557, -.2040, 1.0570]])
        c = M @ XYZ
        return c / c[1]

    def lin(c):
        c = np.clip(c, 0, None) / 255
        return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)

    def enc(c):
        return 255 * np.where(c <= .0031308, c * 12.92, 1.055 * np.clip(c, 0, None) ** (1 / 2.4) - .055)

    blancos = dentro & (cob_p > .99) & (alfa < .01) & (yy < H)
    medido = np.median(lin(comp[blancos]), 0)[::-1]
    medido = medido / medido[1]
    gan = (blanco_k(KELVIN) / medido)[::-1]
    gan /= (gan * LUMW).sum() / LUMW.sum()
    print('BLANCO_MEDIDO_RGB', medido.round(3), 'GANANCIA_BGR', gan.round(3))
    comp = enc(lin(comp) * gan)

# ---------------- golden hour: las manchas de sol más doradas y el cuarto algo más cálido ----------------
if DORADO > 0:
    Yd = comp @ np.float32([.0722, .7152, .2126])
    sol = np.clip((Yd - cv2.GaussianBlur(Yd, (0, 0), 30)) / 45, 0, 1) * (~derecha | True)
    comp = comp * (1 + DORADO * (np.float32([-.03, .01, .05])[None, None] + sol[..., None] * np.float32([-.10, .03, .16])[None, None]))
comp = np.clip(comp + np.random.default_rng(5).normal(0, .8, comp.shape) + .5, 0, 255).astype(np.uint8)
cv2.imwrite(str(out / 'placa.png'), comp[:H])
cv2.imwrite(str(out / 'franja.png'), comp[H:])
cv2.imwrite(str(out / 'decoracion.png'), (alfa > .5).astype(np.uint8) * 255)
print('LISTO', out)
