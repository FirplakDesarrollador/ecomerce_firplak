"""Azulejo 20x20 ordenado del ambiente Mid-century (Opción F): repone la pared con la retícula real del cuarto.

La IA pinta bien el material y la luz, pero no respeta la retícula (filas con otra fuga que el piso). Aquí se
toma SU azulejo (mediana de 6, rectificado y simetrizado) y SU luz (la pared sin motivo ni juntas: cáusticas,
halo del espejo y sombras intactas) y se vuelve a colocar el azulejo con la cámara v5: 20 cm, juntas paralelas
al piso, primera fila entera desde el piso y primera columna entera desde el borde de los paneles.

  python scripts/mix-match/azulejo-20x20-midcentury-v5.py <imagen-ia.png> <salida.png> [--mascara]

Las esquinas de los azulejos y la zona están leídas en generados/midcentury/intento3-9194820c.png; otra
imagen IA exige volver a leerlas.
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
L = 0.20          # lado del azulejo, m
PISO_Z = -0.29
im = cv2.resize(cv2.imread(sys.argv[1]), (W, H), interpolation=cv2.INTER_AREA)

# ---- retícula: pared y=0 con la cámara v5; abajo se apoya en la unión pared-piso publicada ----
e = json.loads((A / 'encuadre-v5.json').read_text(encoding='utf-8'))
(rx, _, rz), C = e['camera_rotation'], np.array(e['camera_position'])
f, (sx, sy) = e['environment_lens_mm'] / 36, e['environment_shift']
R = (np.array([[math.cos(rz), -math.sin(rz), 0], [math.sin(rz), math.cos(rz), 0], [0, 0, 1]])
     @ np.array([[1, 0, 0], [0, math.cos(rx), -math.sin(rx)], [0, math.sin(rx), math.cos(rx)]]))


def proy(x, z):
    p = R.T @ (np.array([x, 0, z]) - C)
    return np.array([W / 2 + (p[0] / -p[2] * f - sx) * W, H / 2 - (p[1] / -p[2] * f - sy) * W])


UNION = ((879 - 1166) / 980, 1166 + 560 * (1166 - 879) / 980)  # recta publicada (agregar-ambiente-ia-v5)
BORDE_PANEL_X = 1222                                           # px, a la altura del piso


def suelo(x):
    px = proy(x, PISO_Z)[0]
    return np.array([px, UNION[0] * px + UNION[1]])


HM = cv2.getPerspectiveTransform(np.float32([[-1, PISO_Z], [1.2, PISO_Z], [-1, 1.3], [1.2, 1.3]]),
                                 np.float32([suelo(-1), suelo(1.2), proy(-1, 1.3), proy(1.2, 1.3)]))
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
q = np.linalg.inv(HM) @ np.stack([xx.ravel(), yy.ravel(), np.ones(W * H)])
X, Z = (q[:2] / q[2]).reshape(2, H, W)
fila = int(UNION[0] * BORDE_PANEL_X + UNION[1])
U, V = (X - X[fila, BORDE_PANEL_X]) / L, -(Z - PISO_Z) / L

# ---- azulejo de la IA: esquinas leídas en la imagen a 1800x1200 ----
esq = np.float32([[(82, 170), (521, 120), (947, 67), (1354, 17)],
                  [(92, 651), (528, 590), (951, 527), (1356, 466)],
                  [(101, 1128), (533, 1054), (955, 984), (1357, 915)]]) / 3.5 + np.float32([630, 590])
T = 256
fl = im.astype(np.float32)
piezas = []
for j in range(2):
    for i in range(3):
        M = cv2.getPerspectiveTransform(np.float32([esq[j, i], esq[j, i + 1], esq[j + 1, i], esq[j + 1, i + 1]]),
                                        np.float32([[0, 0], [T, 0], [0, T], [T, T]]))
        t = cv2.warpPerspective(fl, M, (T, T), flags=cv2.INTER_CUBIC)
        gy, gx = np.mgrid[0:T, 0:T] / T - .5
        B = np.stack([np.ones(T * T), gx.ravel(), gy.ravel()], 1)  # quita el degradado de luz de la pieza
        piezas.append(t / (B @ np.linalg.lstsq(B, t.reshape(-1, 3), rcond=None)[0]).reshape(T, T, 3))
az = np.median(piezas, 0)
az = (az + az[:, ::-1] + az[::-1] + az[::-1, ::-1]) / 4
az /= az[12:-12, 12:-12].mean((0, 1))
MOTIVO = 1.35      # la mediana y la simetría suavizan el dibujo: se le devuelve el contraste
az = 1 + (az - 1) * MOTIVO

# ---- muestreo con antialias 3x ----
tex = np.zeros((H, W, 3), np.float32)
dU, dV = np.gradient(U), np.gradient(V)
for a in (-1 / 3, 0, 1 / 3):
    for b in (-1 / 3, 0, 1 / 3):
        u, v = U + a * dU[1] + b * dU[0], V + a * dV[1] + b * dV[0]
        tex += cv2.remap(az.astype(np.float32), ((u % 1) * T - .5).astype(np.float32),
                         ((v % 1) * T - .5).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP) / 9
tono = np.random.default_rng(20).normal(1, .010, (64, 64))     # leve variación de horneado entre piezas
tex *= tono[np.floor(V).astype(int) % 64, np.floor(U).astype(int) % 64][..., None]

# ---- luz: pared sin motivo ni juntas ----
luz = im
for _ in range(3):
    luz = cv2.bilateralFilter(luz, 45, 30, 16)
luz = cv2.GaussianBlur(luz.astype(np.float32), (0, 0), 2)

# ---- zona: pared con baldosa, menos lo que tiene delante ----
gris = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
zona = np.zeros((H, W), np.uint8)


def y_union(x, d):
    return UNION[0] * x + UNION[1] - d


cv2.fillPoly(zona, [np.int32([[251, 0], [1219, 0], [1219, y_union(1219, 6)], [440, y_union(440, 6)], [0, H + 90],
                              [0, 930], [338, 838], [338, 806], [306, 806]])], 1)
zona[cv2.dilate((gris < 110).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0] = 0  # espejo, toallero, marco
espejo = np.zeros((H, W), np.uint8)
espejo[:500, 560:1040] = gris[:500, 560:1040] < 130
zona[cv2.dilate(espejo, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (19, 19))) > 0] = 0  # halo LED pegado al borde
for c, r in (((457, 182), 80), ((1136, 140), 72)):  # lámparas y sus cordones
    cv2.circle(zona, c, r, 0, -1)
zona[:110, 449:461] = 0
zona[:75, 1132:1145] = 0
gc = np.full((H, W), cv2.GC_BGD, np.uint8)
gc[515:795, 1075:1255] = cv2.GC_PR_BGD
cv2.fillPoly(gc, [np.int32([[1100, 560], [1237, 528], [1242, 752], [1115, 784], [1092, 772]])], int(cv2.GC_PR_FGD))
cv2.fillPoly(gc, [np.int32([[1120, 575], [1225, 550], [1228, 740], [1125, 765]])], int(cv2.GC_FGD))
cv2.grabCut(im, gc, None, np.zeros((1, 65)), np.zeros((1, 65)), 6, cv2.GC_INIT_WITH_MASK)
toalla = np.isin(gc, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.uint8)
toalla = cv2.morphologyEx(toalla, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
zona[cv2.dilate(toalla, np.ones((5, 5), np.uint8)) > 0] = 0
peso = cv2.GaussianBlur(zona.astype(np.float32), (0, 0), 1.0)[..., None]

grano = np.random.default_rng(7).normal(0, 1.2, (H, W, 1))
pared = luz * tex + grano
cv2.imwrite(sys.argv[2], np.clip(im * (1 - peso) + pared * peso + .5, 0, 255).astype(np.uint8))
if '--mascara' in sys.argv:
    cv2.imwrite(sys.argv[2] + '-zona.png', zona * 255)
