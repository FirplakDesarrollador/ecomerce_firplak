"""Publica la escena v5 (PROPUESTA PARALELA ISO, flujo VIBEWORKFLOW dffb6324) sin tocar la v4.

python scripts/mix-match/publicar-capas-v5.py [--todo]

Ejecuta publicar-capas-v4.py SIN editarlo, con sustituciones verificadas (cada una debe aparecer en el
código v4; si v4 cambia, este script falla en vez de publicar mal):
  - catálogo con `escena` = ambientes-v5 y solo ambientes con placa v5 aprobada;
  - salida en public/images/muebles/capas-63x48-v5/ (manifest.json propio, prefijo v5-);
  - cámara isométrica ortográfica en el manifiesto (sin lentes);
  - registros fuente-lavamanos-v5.json y revision/validacion-capas-v5.json.
La vista publicada v4 (capas-63x48/manifest.json y sus WebP) no se lee ni se escribe.

Por defecto publica solo el PILOTO (cruces de PILOTO); --todo publica todos los cruces del catálogo
cuyas capas v5 ya estén renderizadas (render-capas-v5.py).
"""
import copy
import numpy as np
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CARPETA_V5 = 'assets-fuente/generativo-63x48/ambientes-v5'
PILOTO = [('vitelli', 'oslo', 'soder')]  # mueble, lavamanos, acabado (2026-12-09: primer fondo, mueble y lavamanos)

_cat = json.loads((ROOT / 'scripts/mix-match/catalogo-mix-match.json').read_text(encoding='utf-8'))
C = copy.deepcopy(_cat)
C['escena'] = {'id': 'v5', 'carpeta': CARPETA_V5, 'encuadre': 'encuadre-v5.json', 'ambiente_reflejos': 'moderno'}
C['ambientes'] = [a for a in _cat['ambientes'] if (ROOT / CARPETA_V5 / a['placa']).exists()]
if C['ambiente_por_defecto'] not in {a['id'] for a in C['ambientes']}:
    C['ambiente_por_defecto'] = C['ambientes'][0]['id']
if '--todo' not in sys.argv:
    piloto = set(PILOTO)
    C['cruces'] = [c for c in _cat['cruces'] if (c['mueble'], c['lavamanos'], c['acabado']) in piloto and c['estado'] == 'cerrado']
    assert len(C['cruces']) == len(piloto), 'algún cruce piloto no está en el catálogo'
    muebles = {m for m, _, _ in PILOTO}
    C['muebles'] = [dict(m, acabados=[a for a in m['acabados'] if any((m['id'], a) == (pm, pa) for pm, _, pa in PILOTO)])
                    for m in _cat['muebles'] if m['id'] in muebles]
    C['lavamanos'] = [l for l in _cat['lavamanos'] if l['id'] in {l_ for _, l_, _ in PILOTO}]
    C['publicacion'] = dict(_cat['publicacion'], casos_contorno=[[m, l] for m, l, _ in PILOTO])
CATALOGO_V5 = C

_src = ROOT / 'scripts/mix-match/publicar-capas-v4.py'
codigo = _src.read_text(encoding='utf-8-sig')
SUSTITUCIONES = [  # (viejo, nuevo, veces mínimas)
    ("CATALOGO = json.loads(RUTA_CATALOGO.read_text(encoding='utf-8'))", "CATALOGO = CATALOGO_V5", 1),
    ("PUBLIC = ROOT / 'public/images/muebles/capas-63x48'",
     "PUBLIC = ROOT / 'public/images/muebles/capas-63x48-v5'\nPUBLIC.mkdir(parents=True, exist_ok=True)", 1),
    ("URL = '/images/muebles/capas-63x48/'", "URL = '/images/muebles/capas-63x48-v5/'", 1),
    ("['camera_position', 'camera_rotation', 'environment_lens_mm', 'environment_shift',\n"
     "                                   'product_lens_mm', 'product_shift', 'product_crop_in_background']",
     # Perspectiva (lentes) u ortográfica (ortho_scale): se publican las claves que traiga el encuadre.
     "[k for k in ['camera_type', 'camera_position', 'camera_rotation', 'environment_lens_mm',\n"
     "                                   'environment_ortho_scale', 'environment_shift', 'product_lens_mm',\n"
     "                                   'product_ortho_scale', 'product_shift', 'product_crop_in_background'] if k in enc]", 1),
    ("f'v4-", "f'v5-", 2),
    ('f"v4-', 'f"v5-', 3),
    ("glob('v4-*.webp')", "glob('v5-*.webp')", 1),
    ("'fuente-lavamanos-v4.json'", "'fuente-lavamanos-v5.json'", 1),
    ("'validacion-capas-v4.json'", "'validacion-capas-v5.json'", 1),
    ("render PBR (render-capas-v4.py)", "render PBR (render-capas-v5.py, cámara ISO ortográfica)", 1),
    # Encuadre ISO más cerrado: el halo tenue de cielo que el mueble tapa (<= 23/255) llega a los bordes
    # del lienzo. Se funde a 0 en los últimos BORDE_FUNDIDO px de arriba/izquierda/derecha para que no
    # haya corte recto; la sombra junto al mueble (lejos del borde) no cambia.
    ("        inc[inc < 2 / 255] = 0  # ruido de muestreo lejos del mueble\n",
     "        inc[inc < 2 / 255] = 0  # ruido de muestreo lejos del mueble\n"
     "        inc *= FUNDIDO_BORDES\n", 1),
]
_yy, _xx = np.mgrid[0:1200, 0:1800]
BORDE_FUNDIDO = 48
FUNDIDO_BORDES = np.clip(np.minimum.reduce([_yy, _xx, 1799 - _xx]) / BORDE_FUNDIDO, 0, 1).astype(np.float32)
for viejo, nuevo, minimo in SUSTITUCIONES:
    n = codigo.count(viejo)
    assert n >= minimo, f'publicar-capas-v4.py cambió ({n} apariciones): {viejo[:70]}'
    codigo = codigo.replace(viejo, nuevo)
assert 'capas-63x48/' not in codigo.split('"""', 2)[2].replace('capas-63x48-v5', ''), 'quedó una ruta de la v4 publicada (fuera del docstring)'

g = {'__file__': str(_src), '__name__': '__main__', 'CATALOGO_V5': CATALOGO_V5, 'FUNDIDO_BORDES': FUNDIDO_BORDES}
exec(compile(codigo, str(_src), 'exec'), g)
