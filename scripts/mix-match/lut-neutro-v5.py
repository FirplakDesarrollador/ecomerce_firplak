"""LUT neutro para un fondo de la Opción F: enfría los blancos y neutros (enchapado, bañera, techo reflejado) y conserva lo
saturado y cálido (plaster terracota, madera, halo de los apliques). Peso por croma: w = e^(-(C/CROMA)^2).
  python scripts/mix-match/lut-neutro-v5.py <entrada.png> <salida.png> [--fuerza 0.6] [--frio 2]"""
import sys
import cv2
import numpy as np

src, dst = sys.argv[1:3]
arg = lambda n, d: float(sys.argv[sys.argv.index(n) + 1]) if n in sys.argv else d
FUERZA, FRIO, CROMA = arg('--fuerza', .6), arg('--frio', 2.0), 22.0
im = cv2.imread(src)
lab = cv2.cvtColor(im, cv2.COLOR_BGR2LAB).astype(np.float32)
L, a, b = lab[..., 0], lab[..., 1] - 128, lab[..., 2] - 128
C = np.hypot(a, b)
w = np.exp(-(C / CROMA) ** 2) * np.clip((L - 60) / 80, 0, 1)
lab[..., 1] = 128 + a - w * FUERZA * a
lab[..., 2] = 128 + b - w * (FUERZA * b + FRIO)
cv2.imwrite(dst, cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR))
print('LUT', dst)
