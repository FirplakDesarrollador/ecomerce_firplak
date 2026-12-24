"""Deja a plomo la ventana de la izquierda (marco, canto y derrame): la IA la dibuja inclinada (el canto se corre a la
derecha al bajar) y el usuario la quiere vertical. El marco y el canto se corren en horizontal
para que el canto quede vertical en la x que tiene abajo (y_base, el alféizar no se mueve); a la derecha del canto
la corrección se funde en `ancho` px sobre la pared.
  python scripts/mix-match/aplomar-ventana-v5.py <entrada> <salida> <x_arriba> <y_arriba> <x_abajo> <y_abajo> [ancho]"""
import sys
import cv2
import numpy as np

im = cv2.imread(sys.argv[1]); H, W = im.shape[:2]
xa, ya, xb, yb = map(float, sys.argv[3:7])
A = float(sys.argv[7]) if len(sys.argv) > 7 else 110
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
pend = (xb - xa) / (yb - ya)
s = np.clip(pend * (yb - yy), 0, None)            # cuánto le falta al canto en cada fila para llegar a xb
s = cv2.GaussianBlur(s, (0, 0), 2)
borde = xb + 4
k = np.clip(1 - (xx - borde) / (A - 4), 0, 1)        # 1 a la izquierda del canto, 0 a `ancho` px a la derecha
mx = xx - s * k
# El vidrio (más de 60 px a la izquierda del canto) se estira en vez de correrse: el borde de la placa no se mueve y
# no hay que inventar jardín; el marco y el canto se corren enteros y conservan su grosor.
v = borde - 60
mx = np.where(xx < v, xx * (v - s) / v, mx)
cv2.imwrite(sys.argv[2], cv2.remap(im, mx.astype(np.float32), yy, cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE))
print('APLOMADO', sys.argv[2], 'max', round(float(s.max()), 1))
