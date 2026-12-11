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
    ("render PBR (render-capas-v4.py)", "render PBR (render-capas-v5.py, cámara en perspectiva T2)", 1),
    # Encuadre ISO más cerrado: el halo tenue de cielo que el mueble tapa (<= 23/255) llega a los bordes
    # del lienzo. Se funde a 0 en los últimos BORDE_FUNDIDO px de arriba/izquierda/derecha para que no
    # haya corte recto; la sombra junto al mueble (lejos del borde) no cambia.
    ("        inc[inc < 2 / 255] = 0  # ruido de muestreo lejos del mueble\n",
     "        inc[inc < 2 / 255] = 0  # ruido de muestreo lejos del mueble\n"
     "        inc *= FUNDIDO_BORDES\n", 1),
    # Decoración receptora (render-capas-v5, 2026-12-09): sobre la decoración el "vacío" ya vale ~0,9
    # (autosombra) y dividir por (1 - vacío) multiplicaba x10-20 la cuantización (1/255) en motas. Se
    # exige una diferencia absoluta real y se limita la amplificación (bitácora #043).
    ("        inc = np.where(vacio < .995, np.clip((a - vacio) / np.maximum(1 - vacio, .005), 0, 1), 0)\n",
     "        inc = np.where((vacio < .995) & (a - vacio > DIF_MIN_SOMBRA),\n"
     "                       np.clip((a - vacio) / np.maximum(1 - vacio, DIVISOR_MIN_SOMBRA), 0, 1), 0)\n"
     "        inc, _luz = sombra_por_luz(amb['id'], mid, inc)\n", 1),
    # Sombra por cociente de luz (bitácora #045): ya es el oscurecimiento real con GI; no lleva SOMBRA_K.
    ("        inc *= SOMBRA_K\n", "        inc *= 1.0 if _luz else SOMBRA_K\n", 1),
]
DIF_MIN_SOMBRA = 2.5 / 255
# Por debajo de este oscurecimiento no es sombra del mueble sino la luz rebotada que el mueble le quita a
# todo el cuarto; junto al mueble llega a 8-12 % (sombra suave en la pared de la toalla) y se conserva. Solo se
# resta 1 % de ruido. La matera y demás decoración de la placa se tratan aparte (sombra_por_luz).
PISO_SOMBRA_LUZ = 0.01
AJUSTES_3D = {'toallero'}  # objetos agregados a la placa por ajuste 3D (escena-v5.AJUSTES_AMBIENTE)


def sombra_por_luz(amb, mid, inc_catcher):
    """Oscurecimiento real = 1 - luz(con mueble) / luz(sin mueble), de las pasadas `-luz.png` (16 bits,
    lineal, GI y decoración visibles). Corrige dos fallas del shadow catcher: la toalla (decoración) no
    recibía la sombra del mueble y, donde la toalla ya hacía sombra, el cociente salía en escalones."""
    import cv2
    carpeta = ROOT / CARPETA_V5 / 'capas'
    rc, rv = carpeta / f'sombra-{amb}-{mid}-luz.png', carpeta / f'sombra-{amb}-vacio-luz.png'
    if not (rc.exists() and rv.exists()):
        return inc_catcher, False

    def leer(r):
        x = cv2.imread(str(r), cv2.IMREAD_UNCHANGED).astype(np.float32) / 65535
        rgb, al = x[..., 2::-1], x[..., 3]
        return (rgb @ np.array([.2126, .7152, .0722], np.float32)) / np.maximum(al, 1e-4), al

    con, a_con = leer(rc)
    sin, _ = leer(rv)
    r = np.clip(con / np.maximum(sin, 1e-5), 0, 1)
    inc = np.clip((1 - r - PISO_SOMBRA_LUZ) / (1 - PISO_SOMBRA_LUZ), 0, 1)
    # Bajo el mueble (holdout) no hay dato: se rellena con el valor vecino para que el borde no aclare.
    hueco = a_con < .5
    if hueco.any():
        inc[hueco] = 0
        for _ in range(12):
            inc = np.where(hueco, np.maximum(inc, cv2.dilate(inc, np.ones((5, 5), np.uint8))), inc)
    inc[sin < 1e-4] = 0
    # Decoración que viene de la placa (matera, espejo, repisa...): su contorno en la placa no coincide al
    # pixel con el del greybox, y el oscurecimiento por luz rebotada dibujaba una franja en el borde de la
    # matera. Ahí manda la sombra proyectada del catcher (ya validada), con transición suave de ~8 px.
    # Los objetos agregados por ajuste 3D (toallero) sí coinciden con la placa: conservan el cociente.
    k = CATALOGO_V5['publicacion']['sombra_k']
    peso = np.zeros_like(inc)
    for r in sorted((ROOT / CARPETA_V5 / 'mascaras').glob(f'{amb}-*.png')):
        if r.stem.split('-', 1)[1] in AJUSTES_3D:
            continue
        m = (cv2.imread(str(r), cv2.IMREAD_UNCHANGED)[..., 3] > 127).astype(np.uint8)  # máscara en el alfa
        m = cv2.dilate(m, np.ones((9, 9), np.uint8)).astype(np.float32)
        peso = np.maximum(peso, cv2.GaussianBlur(m, (0, 0), 4))
    inc = inc * (1 - peso) + np.minimum(inc, inc_catcher * k) * peso
    return inc.astype(np.float32), True


DIVISOR_MIN_SOMBRA = 0.15
_yy, _xx = np.mgrid[0:1200, 0:1800]
BORDE_FUNDIDO = 48
FUNDIDO_BORDES = np.clip(np.minimum.reduce([_yy, _xx, 1799 - _xx]) / BORDE_FUNDIDO, 0, 1).astype(np.float32)
for viejo, nuevo, minimo in SUSTITUCIONES:
    n = codigo.count(viejo)
    assert n >= minimo, f'publicar-capas-v4.py cambió ({n} apariciones): {viejo[:70]}'
    codigo = codigo.replace(viejo, nuevo)
assert 'capas-63x48/' not in codigo.split('"""', 2)[2].replace('capas-63x48-v5', ''), 'quedó una ruta de la v4 publicada (fuera del docstring)'

g = {'__file__': str(_src), '__name__': '__main__', 'CATALOGO_V5': CATALOGO_V5, 'FUNDIDO_BORDES': FUNDIDO_BORDES,
     'DIF_MIN_SOMBRA': DIF_MIN_SOMBRA, 'DIVISOR_MIN_SOMBRA': DIVISOR_MIN_SOMBRA, 'sombra_por_luz': sombra_por_luz}
exec(compile(codigo, str(_src), 'exec'), g)
