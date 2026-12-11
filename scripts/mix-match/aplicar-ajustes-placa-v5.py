"""Rama "ajustes de ambiente" (flujo 87890707): compone decoración agregada en 3D sobre la placa
APROBADA, sin regenerarla con IA (0 créditos). Para cambios chicos y de geometría simple (toallero,
toalla, jabonera, un cuadro...). Cambios grandes (quitar objetos, otra textura de pared) van por la
edición IA de la placa con el greybox ajustado como referencia de posición.

  blender -b -P scripts/modelos-3d/escena-v5.py -- capa-ajustes moderno
  python scripts/mix-match/aplicar-ajustes-placa-v5.py moderno

Entrada: placa-<amb>-base.png (la placa IA aprobada, intacta) + ajustes/<amb>-color.png y las dos
pasadas de sombra. Salida: placa-<amb>.png (la que publica publicar-capas-v5.py).
Ajuste de luz: la ganancia por canal placa/greybox medida en un anillo de pared alrededor del objeto
(la placa IA no tiene la misma exposición que el greybox) y el grano de la placa en ese anillo.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / 'assets-fuente/generativo-63x48/ambientes-v5'
amb = sys.argv[1] if len(sys.argv) > 1 else 'moderno'
FUERZA_SOMBRA = 0.85  # la placa IA tiene sombras algo más claras que el greybox (medido con B1)
OCLUSION = {'sigma': 11, 'dx': 6, 'dy': 8, 'fuerza': 0.6}


def leer(p, modo='RGBA'):
    return np.asarray(Image.open(p).convert(modo), dtype=np.float32) / 255


def lineal(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - 0.055)


base = leer(A / f'placa-{amb}-base.png', 'RGB')
color = leer(A / 'ajustes' / f'{amb}-color.png')
con = leer(A / 'ajustes' / f'{amb}-sombra-con.png')[..., 3]
sin = leer(A / 'ajustes' / f'{amb}-sombra-sin.png')[..., 3]
grey = leer(A / f'greybox-{amb}-vacio.png', 'RGB')
H, W = base.shape[:2]
for im in (color, con, sin, grey):
    assert im.shape[:2] == (H, W), 'las capas de ajuste deben tener el tamaño de la placa'

alfa = color[..., 3]
obj = (alfa > 0.02).astype(np.uint8)
anillo = (cv2.dilate(obj, np.ones((61, 61), np.uint8)) > 0) & ~(cv2.dilate(obj, np.ones((21, 21), np.uint8)) > 0)
inc = np.clip((con - sin) / np.maximum(1 - sin, 0.005), 0, 1)
inc[inc < 2 / 255] = 0
inc = cv2.GaussianBlur(inc, (0, 0), 1.2)
anillo &= inc < 0.02  # pared sin la sombra nueva
ganancia = np.median(lineal(base)[anillo], axis=0) / np.maximum(np.median(lineal(grey)[anillo], axis=0), 1e-4)

# Oclusión de contacto: el render de sombra solo trae luz directa (max_bounces 0); un objeto pegado a la
# pared oscurece suavemente su entorno inmediato (desplazada hacia abajo, lejos de la ventana).
M = np.float32([[1, 0, OCLUSION['dx']], [0, 1, OCLUSION['dy']]])
oclusion = cv2.warpAffine(cv2.GaussianBlur(alfa, (0, 0), OCLUSION['sigma']), M, (W, H)) * OCLUSION['fuerza']
inc = 1 - (1 - inc) * (1 - oclusion)
lin = lineal(base) * (1 - FUERZA_SOMBRA * inc[..., None])
obj_lin = lineal(color[..., :3]) * ganancia
gris = cv2.cvtColor((base * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32) / 255
grano = float(np.std((gris - cv2.GaussianBlur(gris, (0, 0), 1.5))[anillo]))
rng = np.random.default_rng(7)
obj_srgb = srgb(obj_lin) + rng.normal(0, grano, obj_lin.shape[:2])[..., None]
out = srgb(lin) * (1 - alfa[..., None]) + obj_srgb * alfa[..., None]
Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)).save(A / f'placa-{amb}.png')
info = {'ambiente': amb, 'ganancia_rgb': [round(float(g), 3) for g in ganancia], 'grano': round(grano, 4),
        'px_objeto': int(obj.sum()), 'px_sombra': int((inc > 0.03).sum()), 'fuerza_sombra': FUERZA_SOMBRA}
print('AJUSTES_PLACA_V5', json.dumps(info))
