"""ΔE76 del acabado de un mueble (capa v4) contra su referencia, por máscara interna del frente.

python scripts/mix-match/medir-delta-e-acabado.py <capa.png> <mueble> (--ref-lab L a b | --ref-img ref.jpg)
                                                   [--salida informe.json] [--mascara mascara.png]

- Máscara: rectángulos internos de puerta y cajones del frente (sin bordes, manijas, juntas ni lateral),
  en coordenadas de la capa de producto de 1600 px, intersectados con alfa = 255.
- Color: sRGB 8 bits -> Lab D65 (CIE 1976), media de Lab por píxel dentro de la máscara.
- Referencia: Lab dado, o la media Lab de una imagen de referencia completa (textura o foto aplicada).
- Además reporta la desviación estándar de L (contraste de veta) de capa y referencia para detectar
  un acabado plano que la media ocultaría.
Meta del flujo (VIBEWORKFLOW 87890707, KPI 12d40f85): ΔE76 ≤ 2 por material.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

# [x0, y0, x1, y1] en la capa de producto 1600 × 1600 (escena v4). Frente: puerta y dos cajones.
FRENTES = {
    'vitelli': [[554, 839, 1004, 1299], [1054, 739, 1354, 949], [1054, 1039, 1354, 1309]],
    'tiziano': [[570, 880, 990, 1380], [1040, 760, 1320, 960], [1040, 1070, 1320, 1290]],
}
# Escena v5 (Opción F, cámara isométrica): el frente es un paralelogramo; polígonos [x, y] internos de puerta
# y cajón inferior en la capa de 1600 px (sin bordes, juntas ni manijas). `--escena v5`.
FRENTES_V5 = {
    'vitelli': [[[580, 1000], [1010, 870], [1010, 1270], [580, 1410]],
                [[1080, 1060], [1390, 984], [1390, 1190], [1080, 1300]]],
    'tiziano': [[[600, 1000], [1000, 890], [1000, 1280], [600, 1410]],
                [[1070, 1070], [1370, 1000], [1370, 1180], [1070, 1280]]],
    'basico-elevado-48x38': [[[760, 720], [1200, 600], [1200, 1130], [760, 1260]]],
}


def a_lab(rgb8):
    c = rgb8.astype(np.float64) / 255.0
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    m = np.array([[0.4124564, 0.3575761, 0.1804375],
                  [0.2126729, 0.7151522, 0.0721750],
                  [0.0193339, 0.1191920, 0.9503041]])
    xyz = lin.reshape(-1, 3) @ m.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 216 / 24389, np.cbrt(xyz), (24389 / 27 * xyz + 16) / 116)
    return np.stack([116 * f[:, 1] - 16, 500 * (f[:, 0] - f[:, 1]), 200 * (f[:, 1] - f[:, 2])], 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('capa')
    ap.add_argument('mueble')
    ap.add_argument('--escena', choices=['v4', 'v5'], default='v4')
    ap.add_argument('--ref-lab', nargs=3, type=float)
    ap.add_argument('--ref-img')
    ap.add_argument('--salida')
    ap.add_argument('--mascara')
    a = ap.parse_args()
    assert a.ref_lab or a.ref_img, 'Falta la referencia (--ref-lab o --ref-img)'

    im = np.asarray(Image.open(a.capa).convert('RGBA'))
    assert im.shape[:2] == (1600, 1600), f'Capa de producto esperada 1600×1600, llegó {im.shape[:2]}'
    mascara = np.zeros(im.shape[:2], bool)
    if a.escena == 'v5':
        from PIL import ImageDraw
        m = Image.new('L', (1600, 1600), 0)
        for poli in FRENTES_V5[a.mueble]:
            ImageDraw.Draw(m).polygon([tuple(p) for p in poli], fill=255)
        mascara = np.asarray(m) > 0
    else:
        for x0, y0, x1, y1 in FRENTES[a.mueble]:
            mascara[y0:y1, x0:x1] = True
    mascara &= im[..., 3] == 255
    lab = a_lab(im[..., :3][mascara])

    if a.ref_img:
        ref = a_lab(np.asarray(Image.open(a.ref_img).convert('RGB')).reshape(-1, 3))
        ref_media, ref_sd_l = ref.mean(0), float(ref[:, 0].std())
    else:
        ref_media, ref_sd_l = np.array(a.ref_lab), None
    media = lab.mean(0)
    de = float(np.linalg.norm(media - ref_media))
    informe = {
        'capa': a.capa, 'mueble': a.mueble, 'pixeles_mascara': int(mascara.sum()),
        'espacio': 'sRGB 8 bits -> Lab D65 (CIE 1976)',
        'lab_capa': [round(float(v), 2) for v in media],
        'lab_referencia': [round(float(v), 2) for v in ref_media],
        'referencia': a.ref_img or 'lab dado',
        'delta_e76': round(de, 2),
        'sd_L_capa': round(float(lab[:, 0].std()), 2),
        'sd_L_referencia': None if ref_sd_l is None else round(ref_sd_l, 2),
        'estado': 'APROBADO' if de <= 2 else 'FALLÓ',
    }
    print(json.dumps(informe, ensure_ascii=False, indent=2))
    if a.salida:
        Path(a.salida).write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding='utf-8')
    if a.mascara:
        vis = im.copy()
        vis[~mascara, 3] = (vis[~mascara, 3] * 0.25).astype(np.uint8)
        Image.fromarray(vis).save(a.mascara)


if __name__ == '__main__':
    main()
