"""Endereza la junta horizontal del enchape en el faldón de la bañera (Mid-century terracota): la IA la dibujó combada.
Sigue la junta (lechada rojiza) desde la esquina con la pared, la lleva a una sola recta (de la esquina al otro
extremo) y mueve en vertical solo una franja alrededor de ella (la unión con el piso y el borde de la bañera no se mueven).
  python scripts/mix-match/enderezar-faldon-v5.py <entrada> <salida> [x_esquina y_esquina]"""
import sys
import cv2
import numpy as np

im = cv2.imread(sys.argv[1]); H, W = im.shape[:2]
x0, y0 = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (1325, 813)
red = cv2.blur(im[..., 2].astype(np.float32) - im[..., 1], (7, 1))
xs, ys, y = [], [], y0
for x in range(x0, W - 4, 3):
    v = red[y - 8:y + 9, x]
    y = y - 8 + int(np.argmax(v)); xs.append(x); ys.append(y)
xs, ys = np.array(xs, float), cv2.GaussianBlur(np.array(ys, np.float32)[None], (0, 0), 1)[0].astype(float)
recta = ys[0] + (ys[-1] - ys[0]) * (xs - xs[0]) / (xs[-1] - xs[0])
d = recta - ys
print('FALDON_DESVIO_MAX_PX', round(float(np.abs(d).max()), 1))
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
dX = np.interp(xx[0], xs, d, left=0, right=d[-1]).astype(np.float32)
tX = np.interp(xx[0], xs, recta, left=y0, right=recta[-1]).astype(np.float32)
w = np.exp(-((yy - tX[None]) / 55) ** 2) * np.clip((xx - x0 + 4) / 10, 0, 1)
cv2.imwrite(sys.argv[2], cv2.remap(im, xx, (yy - dX[None] * w).astype(np.float32), cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE))
print('FALDON', sys.argv[2])
