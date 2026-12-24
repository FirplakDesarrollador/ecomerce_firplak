"""Ambiente Industrial (Opción F): lleva el enchape de la IA a la perspectiva real del cuarto.

La IA pinta bien el material y la luz, pero inclina de menos las hiladas. Aquí cada junta horizontal medida en
la imagen se lleva a su recta con la cámara v5 (4 hiladas de 26 cm desde el piso; la última remata bajo el
espejo) con una deformación solo vertical, y la ventana se toma del intento 1, que la dejó en su sitio.

  python scripts/mix-match/enderezar-industrial-v5.py <intento2.png> <intento1.png> <salida.png>

Las rectas JUNTAS_IA están medidas en generados/industrial/intento2-44c0c444.png; otra imagen IA exige
volver a medirlas.
"""
import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np

A = Path(__file__).resolve().parents[2] / 'assets-fuente/generativo-63x48/ambientes-v5'
W, H = 1800, 1200
PISO_Z, HILADA = -0.29, 0.26
# y = m·x + b a 1800x1200: remate, 3 juntas y unión pared-piso
JUNTAS_IA = [(-.2072, 662.3), (-.2210, 829.6), (-.2282, 984.9), (-.2308, 1124.2), (-.2475, 1283.0)]
# la unión de la IA es algo curva: desvío residual medido por tramos (agregar-ambiente-ia-v5.py --mampara)
CURVA_UNION = np.polyfit([1380, 1300, 1220, 1140, 1060, 980, 900, 820, 740, 660, 580], [-4, -1, 2, 4, 5, 5, 4, 2, 4, 2, -1], 2)
UNION = ((879 - 1166) / 980, 1166 + 560 * (1166 - 879) / 980)  # recta publicada (agregar-ambiente-ia-v5)
X_MAMPARA = 1409

ia, ia1 = (cv2.resize(cv2.imread(p), (W, H), interpolation=cv2.INTER_AREA) for p in sys.argv[1:3])
e = json.loads((A / 'encuadre-v5.json').read_text(encoding='utf-8'))
(rx, _, rz), C = e['camera_rotation'], np.array(e['camera_position'])
f, (sx, sy) = e['environment_lens_mm'] / 36, e['environment_shift']
R = (np.array([[math.cos(rz), -math.sin(rz), 0], [math.sin(rz), math.cos(rz), 0], [0, 0, 1]])
     @ np.array([[1, 0, 0], [0, math.cos(rx), -math.sin(rx)], [0, math.sin(rx), math.cos(rx)]]))


def proy(x, z):
    p = R.T @ (np.array([x, 0, z]) - C)
    return np.array([W / 2 + (p[0] / -p[2] * f - sx) * W, H / 2 - (p[1] / -p[2] * f - sy) * W])


def suelo(x):
    px = proy(x, PISO_Z)[0]
    return np.array([px, UNION[0] * px + UNION[1]])


HM = cv2.getPerspectiveTransform(np.float32([[-1, PISO_Z], [1.2, PISO_Z], [-1, 1.3], [1.2, 1.3]]),
                                 np.float32([suelo(-1), suelo(1.2), proy(-1, 1.3), proy(1.2, 1.3)]))


def recta(z):
    (x0, y0), (x1, y1) = ((HM @ np.array([x, z, 1]))[:2] / (HM @ np.array([x, z, 1]))[2] for x in (-1, 1.2))
    m = (y1 - y0) / (x1 - x0)
    return m, y0 - m * x0


reales = [recta(PISO_Z + HILADA * k) for k in (4, 3, 2, 1, 0)]
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)


def origen(x):
    """y de origen para cada píxel, leyendo las juntas de la IA en la abscisa x (normalmente xx)."""
    lam = np.clip((W - xx) / (W - X_MAMPARA), 0, 1)          # dentro de la ducha se desvanece
    real = [m * xx + b for m, b in reales]
    dif = [(mi * x + bi - r) * lam for (mi, bi), r in zip(JUNTAS_IA, real)]
    dif[4] = dif[4] + np.polyval(CURVA_UNION, np.clip(x, 440, X_MAMPARA)) * lam
    d = dif[0] * np.clip(yy / np.maximum(real[0], 1), 0, 1)  # sobre el remate: hasta 0 arriba
    for k in range(4):
        t = (yy - real[k]) / (real[k + 1] - real[k])
        d = np.where((t >= 0) & (t < 1), dif[k] * (1 - t) + dif[k + 1] * t, d)
    bajo = yy - real[4]
    return yy + np.where(bajo >= 0, dif[4] * np.clip(1 - bajo / 260, 0, 1), d)


# ---- la ventana de la IA quedó 7 px a la derecha y 26 px abajo: la pared vecina se estira para cubrirla ----
jamba = np.interp(yy, [0, 806], [243, 299])                  # borde derecho del marco publicado
pared = np.clip(1 - (xx - jamba) / 60, 0, 1) * (xx >= jamba) * np.clip((812 - yy) / 6, 0, 1)
mx = xx + 13 * pared
my = origen(mx)
s_out = 931 - .2908 * xx                                     # borde inferior del alféizar: Moderno
s_src = 965 - .277 * xx                                      # y en la imagen de la IA (con su sombra)
fin = reales[2][0] * xx + reales[2][1] - 8                   # el estiramiento acaba antes de la junta
y_fin = cv2.remap(my.astype(np.float32), xx, fin.astype(np.float32), cv2.INTER_LINEAR)
t = (yy - s_out) / (fin - s_out)
entra = np.where(xx > 338, np.clip((yy - s_out) / 60, 0, 1), 1)   # a la derecha del alféizar entra suave
peso = np.clip((430 - xx) / 80, 0, 1) * entra * ((yy >= s_out - 25) & (t < 1) & (y_fin > s_src))
my = my * (1 - peso) + (s_src + (y_fin - s_src) * np.maximum(t, 0)) * peso
out = cv2.remap(ia, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)

canto = np.zeros((H, W), np.uint8)                          # resto del canto del alféizar de la IA
canto[804:874, 335:350] = 1
out = cv2.inpaint(np.clip(out, 0, 255).astype(np.uint8), canto, 3, cv2.INPAINT_TELEA).astype(np.float32)
m = np.zeros((H, W), np.uint8)
cv2.fillPoly(m, [np.int32([[0, 0], [244, 0], [300, 806], [337, 811], [337, 833], [0, 931]])], 255)
k = cv2.GaussianBlur(m.astype(np.float32) / 255, (0, 0), .8)[..., None]
out = ia1 * k + out * (1 - k)

# ---- toallero y toalla: en la IA quedaron ~10 px abajo; se reponen los del intento 1 (a 0 px del Moderno) ----
TOALLA = [(1098, 585), (1103, 561), (1109, 558), (1213, 530), (1229, 530), (1238, 546), (1240, 700), (1240, 752),
          (1180, 766), (1131, 780), (1115, 780), (1113, 773), (1096, 773), (1094, 762), (1097, 660)]


def toallero(img, dx, dy, crece):
    z = np.zeros((H, W), np.uint8)
    z[500:640, 1055:1265] = cv2.cvtColor(np.clip(img, 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY)[500:640, 1055:1265] < 120
    cv2.fillPoly(z, [np.int32(TOALLA) + np.int32([dx, dy])], 1)
    return cv2.dilate(z, np.ones((crece, crece), np.uint8))


tm = toallero(ia1, 0, 0, 3)
viejo = np.maximum(toallero(out, -3, 10, 11), toallero(out, -3, 18, 5))
resto = ((viejo > 0) & (tm == 0)).astype(np.uint8)
limpio = cv2.inpaint(np.clip(out, 0, 255).astype(np.uint8), np.maximum(viejo, tm), 4, cv2.INPAINT_TELEA).astype(np.float32)
clon = np.roll(out, -38, 0)                                   # bajo la toalla: el mismo azulejo, 38 px más abajo
bajo = cv2.dilate(viejo, np.ones((13, 13), np.uint8)) * ((yy > 738) & ((xx > 1098) | (yy > 754)))
luz = cv2.GaussianBlur(tm.astype(np.float32), (0, 0), 9)[..., None]   # sombra de contacto suave de la toalla
limpio = np.where(bajo[..., None] > 0, clon * (1 - .10 * luz), limpio)
kr = np.maximum(cv2.GaussianBlur(resto.astype(np.float32), (0, 0), 1),
                cv2.GaussianBlur(cv2.erode(bajo.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(np.float32), (0, 0), 3))[..., None]
out = out * (1 - kr) + limpio * kr
kt = cv2.GaussianBlur(tm.astype(np.float32), (0, 0), .8)[..., None]
out = out * (1 - kt) + ia1 * kt
cv2.imwrite(sys.argv[3], np.clip(out + .5, 0, 255).astype(np.uint8))
