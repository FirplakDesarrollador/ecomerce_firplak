"""Re-ancla una imagen IA ya aprobada (maestra o ia.png de una pieza) a una nueva posición 3D del producto
(flujo 87890707, 2026-12-11: tapa del mueble de 77 a 80 cm del piso).

La IA solo aporta LUZ en este pipeline (re-iluminación de capas PBR y sombra por cociente contra el fondo).
Ese aporte es el cociente IA / composición 3D con la que se generó. Si el producto sube en 3D, se traslada
el cociente con él y se aplica a la composición nueva:

    IA' = B_nueva · T_d(IA / B_vieja)       (en luz lineal, por canal)

con B = la composición de entrada de la pieza (fondo publicado + sombra + mueble + lavamanos) y d el
desplazamiento del producto en el lienzo, medido entre el alfa de las capas 3D vieja y nueva. Luego se corre
el `procesar` de siempre con `--ia <salida>`: no se pide otra generación ni se gastan créditos.

  python scripts/mix-match/reanclar-ia-v5.py --ia A --base-vieja B --base-nueva C --capa-vieja D --capa-nueva E --salida F
"""
import json, sys
from pathlib import Path
import numpy as np, cv2
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
MAN = json.loads((ROOT / 'public/images/muebles/capas-63x48-v5/manifest.json').read_text(encoding='utf-8'))
f = MAN['product_frame']; FX, FY, FS, RES = f['x'], f['y'], f['width'], f['resolution']
W, H = 1800, 1200


def arg(n): return sys.argv[sys.argv.index(n) + 1]
def rgb(p): return np.asarray(Image.open(p).convert('RGB').resize((W, H), Image.Resampling.LANCZOS), np.float32) / 255
def lin(x): return np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)
def srgb(x): x = np.clip(x, 0, 1); return np.where(x <= .0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - .055)
def gris(x): return cv2.cvtColor((np.clip(x, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
def alfa_lienzo(p):
    a = np.asarray(Image.open(p).convert('RGBA'), np.float32)[..., 3] / 255
    s = FS / RES
    return cv2.warpAffine(a, np.float32([[s, 0, FX], [0, s, FY]]), (W, H), flags=cv2.INTER_AREA)


def desplazamiento(vieja, nueva):
    """d (px de lienzo) del producto: correlación de fase del alfa, comprobada con el centroide."""
    av, an = alfa_lienzo(vieja), alfa_lienzo(nueva)
    (dx, dy), _ = cv2.phaseCorrelate(av, an)
    cv, cn = [np.array(np.nonzero(a > .5)).mean(1)[::-1] for a in (av, an)]
    assert np.allclose([dx, dy], cn - cv, atol=1.5), ((dx, dy), cn - cv)
    return float(dx), float(dy)


if __name__ == '__main__':
    ia, bv, bn = rgb(arg('--ia')), rgb(arg('--base-vieja')), rgb(arg('--base-nueva'))
    x0, y0, x1, y1 = int(FX), int(FY), int(FX + FS), int(FY + FS)
    (rx, ry), _ = cv2.phaseCorrelate(gris(bv)[y0:y1, x0:x1], gris(ia)[y0:y1, x0:x1])
    ia = cv2.warpAffine(ia, np.float32([[1, 0, -rx], [0, 1, -ry]]), (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    dx, dy = desplazamiento(arg('--capa-vieja'), arg('--capa-nueva'))
    r = np.clip((lin(ia) + 1e-4) / (lin(bv) + 1e-4), .2, 5).astype(np.float32)
    M = np.float32([[1, 0, dx], [0, 1, dy]])
    rt = cv2.warpAffine(r, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    # Franja del borde que el traslado deja sin dato (abajo, si el producto sube): cociente sin trasladar,
    # con transición suave; repetir la última fila dejaba una banda de luz falsa (IA-5 la detectó).
    ok = cv2.warpAffine(np.ones((H, W), np.float32), M, (W, H), flags=cv2.INTER_LINEAR, borderValue=0)
    # En el PISO la sombra no sube con el mueble (se corre en planta, poco): ahí el cociente se queda donde
    # estaba. Se traslada en la pared y sobre el producto nuevo. Piso = bajo las uniones pared-piso
    # proyectadas (rasgos-v5.json); trasladarlo todo subía IA-5 de Vitelli de 0,10 a 0,21.
    ras = json.loads((ROOT / 'assets-fuente/generativo-63x48/ambientes-v5/rasgos-v5.json').read_text(encoding='utf-8'))['moderno']
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    def bajo(linea):
        (x0_, y0_), (x1_, y1_) = linea
        return yy > y0_ + (xx - x0_) * (y1_ - y0_) / (x1_ - x0_)
    esq = ras['union_fondo']['valor'][1][0]
    piso = np.where(xx < esq, bajo(ras['union_fondo']['valor']), bajo(ras['union_derecha']['valor']))
    prod = cv2.dilate((alfa_lienzo(arg('--capa-nueva')) > .02).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    mover = cv2.GaussianBlur(((~piso) | prod).astype(np.float32), (0, 0), 3)
    w = (cv2.GaussianBlur((ok > .999).astype(np.float32), (0, 0), 3) * mover)[..., None]
    r = rt * w + r * (1 - w)
    # Piso que el mueble deja a la vista al subir: en la IA estaba tapado por el mueble (su cociente es el de
    # la madera). Se rellena con el cociente del piso vecino (convolución normalizada, σ 8) sin el producto.
    viejo = cv2.dilate((alfa_lienzo(arg('--capa-vieja')) > .02).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    hueco = viejo & ~prod & piso
    if hueco.any():
        conocido = (~viejo & ~prod).astype(np.float32)[..., None]
        relleno = cv2.GaussianBlur(r * conocido, (0, 0), 8) / (cv2.GaussianBlur(conocido, (0, 0), 8)[..., None] + 1e-6)
        h = cv2.GaussianBlur(hueco.astype(np.float32), (0, 0), 1.5)[..., None]
        r = relleno * h + r * (1 - h)
    out = srgb(lin(bn) * r)
    Image.fromarray((out * 255 + .5).astype(np.uint8)).save(arg('--salida'))
    print(json.dumps({'registro_ia_px': [round(rx, 2), round(ry, 2)], 'd_producto_px': [round(dx, 2), round(dy, 2)],
                      'salida': arg('--salida')}))
