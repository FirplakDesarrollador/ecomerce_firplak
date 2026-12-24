"""Endereza la arista de la jamba de la ventana del Mid-century terracota: la IA la dejó quebrada donde el plaster pasa a
enchapado (y 558). Se lleva a una sola recta, del tope (x 140) al alféizar (x 205 en y 850), con un desplazamiento
horizontal local (±30 px alrededor de la arista); como mucho mueve 6 px.
  python scripts/mix-match/enderezar-jamba-v5.py <entrada.png> <salida.png>"""
import sys
import cv2
import numpy as np

im = cv2.imread(sys.argv[1]); H, W = im.shape[:2]
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
actual = np.where(yy < 558, 140 + .0875 * yy, 190 + (yy - 580) * 15 / 270)
recta = 140 + (205 - 140) / 850 * yy
dx = (recta - actual) * np.clip(1 - np.abs(xx - actual) / 30, 0, 1) * (yy < 872)
dx = cv2.GaussianBlur(dx, (0, 0), 1.5)
cv2.imwrite(sys.argv[2], cv2.remap(im, (xx - dx).astype(np.float32), yy, cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE))
print('JAMBA', sys.argv[2], 'max', round(float(np.abs(dx).max()), 1))
