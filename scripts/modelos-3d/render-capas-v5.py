"""Capas v5 del Mix & Match (PROPUESTA PARALELA ISO, flujo VIBEWORKFLOW dffb6324).

Ejecuta render-capas-v4.py SIN editarlo, con tres sustituciones verificadas (cada una debe aparecer
exactamente una vez en el código v4; si v4 cambia, este script falla en vez de renderizar mal):
  1. Catálogo: el mismo registro, con `escena` apuntando a ambientes-v5 / encuadre-v5.json y solo los
     ambientes que ya tienen placa v5 aprobada (hoy: moderno).
  2. Escena: funciones de cámara de escena-v5.py (isométrica ortográfica) en lugar de las de v4.
  3. RENDER_VERSION propia (las huellas v5 viven en ambientes-v5/capas/huellas.json).

Mismos argumentos que v4, p. ej. el piloto Vitelli Soder + Oslo en Moderno:
  blender -b -P scripts/modelos-3d/render-capas-v5.py -- muebles --solo vitelli --acabado soder
  blender -b -P scripts/modelos-3d/render-capas-v5.py -- lavamanos --solo oslo
  blender -b -P scripts/modelos-3d/render-capas-v5.py -- sombras --solo moderno:vitelli
  blender -b -P scripts/modelos-3d/render-capas-v5.py -- sombras --solo moderno:vacio
  blender -b -P scripts/modelos-3d/render-capas-v5.py -- escena --solo vitelli-oslo
Salida: assets-fuente/generativo-63x48/ambientes-v5/capas/. No toca ambientes-v4.
"""
import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CARPETA_V5 = 'assets-fuente/generativo-63x48/ambientes-v5'

# ---- 1. Catálogo con la escena v5 ------------------------------------------------------------------
_cat = json.loads((ROOT / 'scripts/mix-match/catalogo-mix-match.json').read_text(encoding='utf-8'))
CATALOGO_V5 = copy.deepcopy(_cat)
CATALOGO_V5['escena'] = {'id': 'v5', 'carpeta': CARPETA_V5, 'encuadre': 'encuadre-v5.json',
                         'ambiente_reflejos': 'moderno',
                         'nota': 'Propuesta paralela ISO; no reemplaza a v4.'}
CATALOGO_V5['ambientes'] = [a for a in _cat['ambientes'] if (ROOT / CARPETA_V5 / a['placa']).exists()]
assert any(a['id'] == 'moderno' for a in CATALOGO_V5['ambientes']), 'falta la placa v5 de moderno'

# ---- 2. Escena v5 con la interfaz que espera el render v4 ------------------------------------------
_src5 = ROOT / 'scripts/modelos-3d/escena-v5.py'
v5 = {'__file__': str(_src5), '__name__': 'escena_v5'}
exec(compile(_src5.read_text(encoding='utf-8'), str(_src5), 'exec'), v5)
ENC_V5 = v5['leer_encuadre']()
_es_cuarto_v4 = v5['v4']['es_cuarto']


def _es_cuarto_v5(o):
    """Cuarto que recibe sombras y reflejos, sin el techo ni la pared izquierda: con la vista ISO se
    cruzan con el volumen de cámara y como shadow catcher taparían el cuarto."""
    if not _es_cuarto_v4(o):
        return False
    return o.name != 'Techo' and v5['_bbox_x_min'](o) >= -1.5


ESC_V5 = {
    'lib': v5['lib'],
    'acentos': v5['v4']['acentos'],
    'es_cuarto': _es_cuarto_v5,
    'leer_encuadre': v5['leer_encuadre'],
    'camara_ambiente': lambda s: v5['camara_ambiente'](s, ENC_V5),
    'camara_producto': v5['camara_producto'],
}

# ---- 3. Código v4 con las sustituciones --------------------------------------------------------------
_src4 = ROOT / 'scripts/modelos-3d/render-capas-v4.py'
codigo = _src4.read_text(encoding='utf-8-sig')
SUSTITUCIONES = [
    ("RENDER_VERSION = 'v4.2-registro'", "RENDER_VERSION = 'v5.0-iso-orto'"),
    ("CATALOGO = json.loads((ROOT / 'scripts/mix-match/catalogo-mix-match.json').read_text(encoding='utf-8'))",
     "CATALOGO = CATALOGO_V5"),
    ("exec(compile(_src.read_text(encoding='utf-8-sig'), str(_src), 'exec'), esc)", "esc = ESC_V5"),
    ("ruta_info = V4 / 'capas' / 'fuente-lavamanos-v4.json'", "ruta_info = V4 / 'capas' / 'fuente-lavamanos-v5.json'"),
    ("print('CAPAS_V4_OK', fase, flush=True)", "print('CAPAS_V5_OK', fase, flush=True)"),
]
for viejo, nuevo in SUSTITUCIONES:
    assert codigo.count(viejo) == 1, f'render-capas-v4.py cambió; revisar la sustitución: {viejo[:60]}'
    codigo = codigo.replace(viejo, nuevo)

g = {'__file__': str(_src4), '__name__': '__main__', 'CATALOGO_V5': CATALOGO_V5, 'ESC_V5': ESC_V5}
exec(compile(codigo, str(_src4), 'exec'), g)
