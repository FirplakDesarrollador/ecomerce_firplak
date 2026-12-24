"""Capas v5 del Mix & Match (PROPUESTA PARALELA ISO, flujo VIBEWORKFLOW dffb6324).

Ejecuta render-capas-v4.py SIN editarlo, con sustituciones verificadas (cada una debe aparecer
exactamente una vez en el código v4; si v4 cambia, este script falla en vez de renderizar mal):
  1. Catálogo: el mismo registro, con `escena` apuntando a ambientes-v5 / encuadre-v5.json y solo los
     ambientes que ya tienen placa v5 aprobada (hoy: moderno).
  2. Escena: funciones de cámara de escena-v5.py (isométrica ortográfica) en lugar de las de v4.
  3. RENDER_VERSION propia (las huellas v5 viven en ambientes-v5/capas/huellas.json).
  4. Sombras (2026-12-09): la decoración (matera, toallero, repisa...) queda en la escena como receptora
     de la sombra del producto. En v4 se ocultaba y la sombra se pintaba sobre la pared de detrás,
     cruzando la matera de la placa con un corte duro (bitácora #043).
  5. Luz de producto (2026-12-09): luz clave desde el lado de la ventana y un reflector solo especular
     donde rebota la vista sobre la cubierta: da volumen, brillo de esmalte y veta al mueble.
     Calibrada con el indicador B2 de validar-sombras-brillos-v5.py.
  6. Grifería en capa propia (2026-12-14): fases `lavamanos-sin-griferia` (grifo y tapón invisibles a
     cámara, su sombra se conserva) y `griferia` (grifo + tapón por acabado de `griferia_acabados` del
     catálogo, con lavamanos y mueble como holdout). Las encajan y publican
     scripts/mix-match/separar-griferia-v5.py y agregar-griferia-v5.py.
     Un acabado con `modelo` (2026-12-22: Vivaldi y Voga) cambia también la geometría del grifo: se modela con
     griferias/modelar-griferias-gricol.py y se asienta donde iba el genérico. Como la sombra del genérico va
     en la capa del lavamanos, `griferia` deja además griferia/lavamanos-<id>-sombra-<acabado>.png.

Mismos argumentos que v4, p. ej. el piloto Vitelli Soder + Oslo en Moderno:
  blender -b -P scripts/modelos-3d/render-capas-v5.py -- muebles --solo vitelli --acabado soder
  blender -b -P scripts/modelos-3d/render-capas-v5.py -- lavamanos --solo oslo
  blender -b -P scripts/modelos-3d/render-capas-v5.py -- sombras --solo moderno:vitelli
  blender -b -P scripts/modelos-3d/render-capas-v5.py -- sombras --solo moderno:vacio
  blender -b -P scripts/modelos-3d/render-capas-v5.py -- escena --solo vitelli-oslo
  blender -b -P scripts/modelos-3d/render-capas-v5.py -- lavamanos-sin-griferia --solo oslo
  blender -b -P scripts/modelos-3d/render-capas-v5.py -- griferia --solo oslo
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
# Tapón (2026-12-10; material corregido 2026-12-11): en v5 cada lavamanos va con su tapón instalado
# (ensambles "<lavamanos> ens" de Fusion). `lavamanos-con-tapon/<slug>-tapon.stl` (mismo marco que el STL
# del catálogo) se importa APARTE con el material de la grifería (flujo 87890707: el tapón es parte de la
# grifería); `<slug>-placa.stl` (Génova) con el esmalte del lavamanos. Antes se usaba `-con-tapon.stl`,
# una sola malla, y el tapón salía blanco. El catálogo de la Opción D no cambia.
for _l in CATALOGO_V5['lavamanos']:
    _a = Path(_l['fuente']['archivo'])
    for _clave in ('tapon', 'placa'):
        _p = _a.parent.parent / 'lavamanos-con-tapon' / f'{_a.stem}-{_clave}.stl'
        if (ROOT / _p).exists():
            _l['fuente'][_clave] = _p.as_posix()
# Tapón a la vista (2026-12-14, pedido del usuario): desde la cámara v5 el desagüe real de algunos lavamanos
# queda oculto tras el borde frontal (Oslo 48x38: su punto más alto, 2 cm bajo lo visible). El usuario pidió
# que el tapón MODELADO se vea: se corre hacia atrás hasta el fondo visible y se asienta sobre él con
# `desague_visible` (no se pinta). Desplazamiento elegido con rayos de cámara: tapa 100 % visible, 90 % de
# lo que asoma, sin cruces con la poceta (Oslo 48x38: 68 mm; inclinación del fondo 11,3°). Ojo: deja el
# tapón 68 mm detrás de su posición real en el producto.
#
# Oslo 63x48 (2026-12-14): su tapón no se había exportado de Fusion; `lavamanos-con-tapon/oslo-63x48-tapon.stl`
# sale de scripts/modelos-3d/colocar-tapon-lavamanos.py (misma pieza y regla de asiento, validada con Bari a
# 0,01 mm). En su sitio real la mitad del tapón queda tras el borde frontal del fondo: se corre 70 mm (60 mm
# toca la pendiente frontal, residuo del plano 3,4 mm; 70 mm: 0,15 mm). A diferencia del 48x38, el agujero real
# asoma desde la cámara: `<slug>-parche-desague.stl` (disco de cerámica que continúa el embudo del fondo) lo
# tapa y entra como la placa de Génova, con el esmalte del lavamanos. No es una pieza del producto.
# Revisión del usuario (2026-12-14, mismo día): "no importa que no se vea entero... ponlo donde debería ir".
# El Oslo 63x48 vuelve a su posición real (fuera de este diccionario): sin corrimiento ni parche; el tapón
# real tapa el desagüe. El parche y `DESAGUE_DY_PRUEBA` quedan para calibrar si se vuelve a pedir.
# El usuario pidió lo mismo para el Oslo 48x38: en su sitio real el tapón queda oculto del todo tras el
# borde frontal del fondo (no se ve desde la cámara v5) y así se deja. Ningún lavamanos se corre.
DESAGUE_VISIBLE_DY_M = {}
import os as _os
if _os.environ.get('DESAGUE_DY_PRUEBA'):  # calibración, solo con --prueba: DESAGUE_DY_PRUEBA='{"oslo": 0.07}'
    assert '--prueba' in __import__('sys').argv, 'DESAGUE_DY_PRUEBA solo con --prueba'
    DESAGUE_VISIBLE_DY_M.update(json.loads(_os.environ['DESAGUE_DY_PRUEBA']))
for _l in CATALOGO_V5['lavamanos']:
    if _l['id'] in DESAGUE_VISIBLE_DY_M and _l['fuente'].get('tapon'):
        _l['fuente']['tapon_visible_dy_m'] = DESAGUE_VISIBLE_DY_M[_l['id']]
        _p = Path(_l['fuente']['tapon']).with_name(Path(_l['fuente']['archivo']).stem + '-parche-desague.stl')
        if (ROOT / _p).exists():
            assert not _l['fuente'].get('placa'), (_l['id'], 'placa y parche a la vez')
            _l['fuente']['placa'] = _p.as_posix()


def desague_visible(pieza, lavamanos, dy, radio=0.0314, holgura=0.0002):
    """Corre el tapón `dy` m hacia atrás (+y) hasta la zona del fondo que ve la cámara y lo asienta sobre el
    fondo de la poceta: plano ajustado con rayos verticales al centro y a un anillo de radio `radio`
    (asiento de la pestaña), eje alineado con su normal y base de la pestaña `holgura` m sobre él."""
    import bpy
    from mathutils import Vector, Matrix
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    vs = [o.matrix_world @ v.co for o in pieza for v in o.data.vertices]
    cx = (min(v.x for v in vs) + max(v.x for v in vs)) / 2
    cy = (min(v.y for v in vs) + max(v.y for v in vs)) / 2
    r = lambda v: ((v.x - cx) ** 2 + (v.y - cy) ** 2) ** .5
    rmax = max(r(v) for v in vs)
    base_z = min(v.z for v in vs if r(v) > rmax - 0.0008)          # cara inferior de la pestaña
    origen = Vector((cx, cy, base_z))
    c = Vector((cx, cy + dy))
    def bajar(x, y):
        mejor = None
        for o in lavamanos:
            inv = o.matrix_world.inverted()
            a = inv @ Vector((x, y, 1.0)); b = inv @ Vector((x, y, 0.0))
            ok, loc, n, _i = o.ray_cast(a, (b - a).normalized())
            if ok:
                p = o.matrix_world @ loc
                mejor = p if mejor is None or p.z > mejor.z else mejor
        assert mejor is not None, ('sin fondo bajo', x, y)
        return mejor
    import math
    muestras = [bajar(c.x, c.y)] + [bajar(c.x + radio * math.cos(2 * math.pi * i / 16), c.y + radio * math.sin(2 * math.pi * i / 16)) for i in range(16)]
    # plano z = a x + b y + d por mínimos cuadrados
    import numpy as np
    A = np.array([[p.x, p.y, 1.0] for p in muestras]); z = np.array([p.z for p in muestras])
    (pa, pb, pd), *_ = np.linalg.lstsq(A, z, rcond=None)
    resid = float(np.abs(A @ np.array([pa, pb, pd]) - z).max())
    n = Vector((-pa, -pb, 1.0)).normalized()
    destino = Vector((c.x, c.y, pa * c.x + pb * c.y + pd)) + n * holgura
    T = Matrix.Translation(destino) @ Vector((0, 0, 1)).rotation_difference(n).to_matrix().to_4x4() @ Matrix.Translation(-origen)
    for o in pieza:
        o.matrix_world = T @ o.matrix_world
    bpy.context.view_layer.update()
    return {'dy_mm': round(dy * 1000, 1), 'centro_m': [round(c.x, 4), round(c.y, 4), round(destino.z, 4)],
            'inclinacion_grados': round(math.degrees(n.angle(Vector((0, 0, 1)))), 2),
            'residuo_plano_mm': round(resid * 1000, 2), 'base_pestana_original_m': round(base_z, 4)}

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

# ---- Luz de producto v5 -----------------------------------------------------------------------------
from mathutils import Vector  # noqa: E402

LUZ_PRODUCTO = {
    # Calibrado 2026-12-09 (2.ª ronda, variante Z de 30 probadas) con los indicadores B2 y B3:
    # lavamanos 2,85x la pared, p99,5 0,94, 0 % quemado; contraste entre caras internas 0,04 -> 0,10.
    # Lección: el reflector grande (0,8 x 0,25 m) cubría de brillo todas las caras de la poceta y la
    # aplanaba; ahora es una franja estrecha que solo pinta la cubierta del frente.
    'acentos': False,                    # apliques/LED: casi no aportan al producto y ensucian el blanco
    'clave_w': 42.5,                     # 50 W -15 % (pedido del usuario 2026-12-09: "nos pasamos un poco")
    # (W del disco de luz clave)
    'clave_tam': 0.2,                    # m: pequeña para que las caras de la poceta se separen
    'clave_desde': (-1.0, 0.2, 0.65),    # m desde el centro del producto: lado ventana, rasante y hacia
                                         # la pared, así la pared del fondo de la poceta queda en sombra
    'clave_color': (1.0, 0.95, 0.88),
    'relleno': 1.0,                      # factor sobre la emisión del cuarto proyectado (luz de relleno)
    'mundo': 1.0,                        # factor sobre el cielo (luz ambiente uniforme)
    'sol': 1.0,                          # factor sobre el sol de la ventana
    # Reflector de catálogo: franja emisora SOLO especular (difuso 0, invisible a cámara) puesta donde
    # rebota la vista sobre la cubierta del frente; da el brillo del esmalte sin aclarar el difuso.
    'reflejo_w': 3.4,                    # 4 W -15 %
    'reflejo_tam': (0.7, 0.05),          # m (ancho, alto)
    'reflejo_y': -0.25,                  # m: plano donde se pone
}


import os  # noqa: E402
if os.environ.get('LUZ_V5'):  # calibración: LUZ_V5='{"clave_w": 40}' (solo pruebas; lo aprobado vive arriba)
    LUZ_PRODUCTO.update(json.loads(os.environ['LUZ_V5']))


def luz_producto_v5(s):
    import bpy
    if LUZ_PRODUCTO['acentos']:
        v5['v4']['acentos'](True)
    fondo = bpy.data.materials.get('FondoProyectado')
    if fondo and LUZ_PRODUCTO['relleno'] != 1.0:
        em = next(n for n in fondo.node_tree.nodes if n.type == 'EMISSION')
        em.inputs['Strength'].default_value *= LUZ_PRODUCTO['relleno']
    if LUZ_PRODUCTO['mundo'] != 1.0 and s.world and s.world.node_tree:
        for n in s.world.node_tree.nodes:
            if n.type == 'BACKGROUND':
                n.inputs['Strength'].default_value *= LUZ_PRODUCTO['mundo']
    if LUZ_PRODUCTO['sol'] != 1.0:
        for ob in bpy.data.objects:
            if ob.type == 'LIGHT' and ob.data.type == 'SUN':
                ob.data.energy *= LUZ_PRODUCTO['sol']
    centro = Vector((0.0, -0.24, 0.35))
    luz = bpy.data.lights.new('ClaveProductoV5', 'AREA')
    luz.shape, luz.size = 'DISK', LUZ_PRODUCTO['clave_tam']
    luz.energy, luz.color = LUZ_PRODUCTO['clave_w'], LUZ_PRODUCTO['clave_color']
    o = bpy.data.objects.new('ClaveProductoV5', luz)
    s.collection.objects.link(o)
    o.location = centro + Vector(LUZ_PRODUCTO['clave_desde'])
    o.rotation_euler = (centro - o.location).to_track_quat('-Z', 'Y').to_euler()
    o.visible_camera = False
    if LUZ_PRODUCTO['reflejo_w'] > 0:
        cubierta = Vector((0.0, -0.24, 0.70))
        v = (cubierta - s.camera.matrix_world.translation).normalized()
        r = Vector((v.x, v.y, -v.z))                       # vista reflejada por la cubierta horizontal
        d = (LUZ_PRODUCTO['reflejo_y'] - cubierta.y) / r.y if r.y > 1e-3 else 0.6
        ref = bpy.data.lights.new('ReflectorProductoV5', 'AREA')
        ref.shape = 'RECTANGLE'
        ref.size, ref.size_y = LUZ_PRODUCTO['reflejo_tam']
        ref.energy, ref.color = LUZ_PRODUCTO['reflejo_w'], (1.0, 0.98, 0.95)
        ref.diffuse_factor = 0.0
        o2 = bpy.data.objects.new('ReflectorProductoV5', ref)
        s.collection.objects.link(o2)
        o2.location = cubierta + r * d
        o2.rotation_euler = (-r).to_track_quat('-Z', 'Y').to_euler()
        o2.visible_camera = False


# ---- Geometría auxiliar del lavamanos (indicador B3: volumen interno) -------------------------------
def geometria_aux(s, lid):
    """Normales y posición (mundo) del lavamanos con la cámara de producto, en PNG de 16 bits, para
    separar las caras internas (fondo y paredes de la poceta) en validar-sombras-brillos-v5.py."""
    import bpy
    dst = Path(V4_CARPETA) / 'capas' / 'geometria'
    dst.mkdir(parents=True, exist_ok=True)
    vista, filtro, muestras = s.view_settings.view_transform, s.cycles.filter_width, s.cycles.samples
    formato = (s.render.image_settings.file_format, s.render.image_settings.color_mode, s.render.image_settings.color_depth)
    s.view_settings.view_transform = 'Raw'
    s.cycles.filter_width, s.cycles.samples = 0.01, 1
    s.render.image_settings.file_format, s.render.image_settings.color_mode = 'PNG', 'RGBA'
    s.render.image_settings.color_depth = '16'
    camino = s.render.filepath
    for pasada in ('normal', 'posicion'):
        m = bpy.data.materials.new(f'AuxGeo-{pasada}')
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        geo = nt.nodes.new('ShaderNodeNewGeometry')
        mapa = nt.nodes.new('ShaderNodeVectorMath')
        mapa.operation = 'MULTIPLY_ADD'
        if pasada == 'normal':
            mapa.inputs[1].default_value, mapa.inputs[2].default_value = (.5, .5, .5), (.5, .5, .5)
            nt.links.new(geo.outputs['Normal'], mapa.inputs[0])
        else:  # 1 m de rango centrado en (0, -0.24, 0.5)
            mapa.inputs[1].default_value, mapa.inputs[2].default_value = (1, 1, 1), (.5, .74, 0.0)
            nt.links.new(geo.outputs['Position'], mapa.inputs[0])
        em, out = nt.nodes.new('ShaderNodeEmission'), nt.nodes.new('ShaderNodeOutputMaterial')
        nt.links.new(mapa.outputs['Vector'], em.inputs['Color'])
        nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
        s.view_layers[0].material_override = m
        s.render.filepath = str(dst / f'lavamanos-{lid}-{pasada}.png')
        bpy.ops.render.render(write_still=True)
    s.view_layers[0].material_override = None
    s.view_settings.view_transform, s.cycles.filter_width, s.cycles.samples = vista, filtro, muestras
    (s.render.image_settings.file_format, s.render.image_settings.color_mode,
     s.render.image_settings.color_depth) = formato
    s.render.filepath = camino


# ---- Sombra por cociente de luz (bitácora #045) -------------------------------------------------------
def sombra_luz_v5(s, nombre, producto):
    """Render de luz completa (GI, materiales reales, decoración visible) del cuarto con el estado actual:
    `producto` = objetos del mueble (holdout: proyectan sombra y bloquean luz, pero no se ven). El
    publicador divide con/sin mueble y obtiene el oscurecimiento real, también donde se suman sombras
    (la toalla y su propia sombra) y sobre la decoración, donde el shadow catcher fallaba."""
    import bpy
    import sys
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.get('decoracion') and not o.get('acento'):
            o.hide_render = False
            o.visible_camera = True
    for o in producto:
        o.is_holdout = True
    previo = (s.render.filepath, s.view_settings.view_transform, s.view_settings.exposure, s.cycles.samples,
              s.render.film_transparent, s.render.image_settings.color_depth, s.render.image_settings.color_mode)
    s.view_settings.view_transform, s.view_settings.exposure = 'Raw', -2.0  # lineal; /4 para no saturar
    s.cycles.samples = 16 if '--prueba' in sys.argv else 512
    s.cycles.use_denoising = True
    s.render.film_transparent = True
    s.render.image_settings.color_mode, s.render.image_settings.color_depth = 'RGBA', '16'
    s.render.filepath = str(Path(V4_CARPETA) / 'capas' / ('prueba' if '--prueba' in sys.argv else '') / nombre.replace('.png', '-luz.png'))
    # La decoración opaca va en mate gris: el cociente mide solo la luz que llega (sin texturas, relieve ni
    # reflejos del metal, que con dos renders de ruido independiente salían en motas). Vidrio y emisores
    # no se tocan (taparían el sol).
    mate = bpy.data.materials.get('MateCocienteV5') or bpy.data.materials.new('MateCocienteV5')
    mate.use_nodes = True
    mate.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 1.0
    mate.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.8, .8, .8, 1)

    def opaco(m):
        b = m and m.use_nodes and m.node_tree.nodes.get('Principled BSDF')
        return bool(b) and b.inputs['Transmission Weight'].default_value == 0 and             b.inputs['Emission Strength'].default_value == 0 and b.inputs['Alpha'].default_value == 1
    cambiados = []
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.get('decoracion') and not o.hide_render and o not in producto:
            for sl in o.material_slots:
                if opaco(sl.material):
                    cambiados.append((sl, sl.material))
                    sl.material = mate
    bpy.ops.render.render(write_still=True)
    for sl, m in cambiados:
        sl.material = m
    (s.render.filepath, s.view_settings.view_transform, s.view_settings.exposure, s.cycles.samples,
     s.render.film_transparent, s.render.image_settings.color_depth, s.render.image_settings.color_mode) = previo
    for o in producto:
        o.is_holdout = False
    print('CAPA', nombre.replace('.png', '-luz.png'), flush=True)


# ---- Muebles a piso (`a_piso_mm` en el catálogo, 2026-12-18) ------------------------------------------
# Se apoyan en el piso con su altura real (la tapa queda por encima de los 80 cm de los elevados), así que no
# caben en el lienzo de 1200 px. El lienzo y el recorte de producto crecen SOLO hacia abajo: misma cámara y
# mismo origen, y las capas de los demás muebles no cambian. La web sube el lavamanos y la grifería
# `elevacion_px` (agregar-mueble-ia-v5.py).
PISO_EXTRA_AMBIENTE, PISO_EXTRA_PRODUCTO = 150, 340  # px: 1800x1350 y 1600x1940


def alargar_abajo(s, extra):
    c, ancho = s.camera.data, s.render.resolution_x
    c.sensor_fit = 'HORIZONTAL'
    s.render.resolution_y += extra
    c.shift_y -= extra / 2 / ancho


def alargar_arriba(s, extra):
    """Suma `extra` px arriba del lienzo de producto sin mover ni escalar lo demás (griferías más altas)."""
    alargar_abajo(s, extra)
    s.camera.data.shift_y += extra / s.render.resolution_x


def apoyar_en_piso(mueble, objs):
    import bpy
    for o in objs:
        o.location.z += mueble['a_piso_mm'] / 1000 - v5['ALTURA_TAPA_PISO']
    bpy.context.view_layer.update()


V4_CARPETA = str(ROOT / CARPETA_V5)
AUX_GEOMETRIA = os.environ.get('AUX_GEOMETRIA') == '1'


# ---- 3. Código v4 con las sustituciones --------------------------------------------------------------
_src4 = ROOT / 'scripts/modelos-3d/render-capas-v4.py'
codigo = _src4.read_text(encoding='utf-8-sig')
SUSTITUCIONES = [
    # 0. Altura del mueble (2026-12-11): el OBJ (Tiziano) trae su altura fija del registro (tapa en z 0,48);
    #    en v5 se lleva al mismo tope que el GLB subido en escena-v5.py: PISO_Z + ALTURA_TAPA_PISO (80 cm).
    ('''    if tipo == 'obj':
        return importar_obj(m, textura, acabado)''', '''    if tipo == 'obj':
        objs = importar_obj(m, textura, acabado)
        dz = TAPA_Z_V5 - marco_contacto(objs)['tope']
        for o in objs:
            o.location.z += dz
        bpy.context.view_layer.update()
        return objs'''),
    # 0b. Tapón a la vista (ver DESAGUE_VISIBLE_DY_M).
    ('''            o.name = f'Desague_{clave}_{lid}'
        stl += pieza''', '''            o.name = f'Desague_{clave}_{lid}'
        if clave == 'tapon' and LAVAMANOS[lid]['fuente'].get('tapon_visible_dy_m'):
            print('DESAGUE_VISIBLE', lid, desague_visible(pieza, stl, LAVAMANOS[lid]['fuente']['tapon_visible_dy_m']), flush=True)
        stl += pieza'''),
    ("RENDER_VERSION = 'v4.2-registro'", "RENDER_VERSION = 'v5.5-tapa-80cm'"),
    ("CATALOGO = json.loads((ROOT / 'scripts/mix-match/catalogo-mix-match.json').read_text(encoding='utf-8'))",
     "CATALOGO = CATALOGO_V5"),
    ("exec(compile(_src.read_text(encoding='utf-8-sig'), str(_src), 'exec'), esc)", "esc = ESC_V5"),
    ("ruta_info = V4 / 'capas' / 'fuente-lavamanos-v4.json'", "ruta_info = V4 / 'capas' / 'fuente-lavamanos-v5.json'"),
    ("print('CAPAS_V4_OK', fase, flush=True)", "print('CAPAS_V5_OK', fase, flush=True)"),
    # 4. Decoración receptora de sombra (no oculta): ver docstring.
    ("""            receptor = lib['principled']('ReceptorSombraV4', (.8, .8, .8), .9)
            for o in bpy.data.objects:
                if esc['es_cuarto'](o):""",
     """            receptor = lib['principled']('ReceptorSombraV4', (.8, .8, .8), .9)
            for o in bpy.data.objects:
                if o.type == 'MESH' and o.get('decoracion') and not o.get('acento'):
                    o.hide_render = False
            for o in bpy.data.objects:
                if esc['es_cuarto'](o) or (o.type == 'MESH' and o.get('decoracion') and not o.hide_render):"""),
    # 7. Sombra por cociente de luz: antes de convertir el cuarto en shadow catcher, render de luz completa.
    ("""            s = abrir(amb)
            esc['camara_ambiente'](s)
            if mid != 'vacio':""",
     """            s = abrir(amb)
            esc['camara_ambiente'](s)
            _antes_v5 = set(bpy.data.objects)
            if mid != 'vacio':"""),
    ("""            receptor = lib['principled']('ReceptorSombraV4', (.8, .8, .8), .9)
            for o in bpy.data.objects:
                if o.type == 'MESH' and o.get('decoracion') and not o.get('acento'):""",
     """            sombra_luz_v5(s, nombre, [o for o in bpy.data.objects if o not in _antes_v5 and o.type == 'MESH' and not o.hide_render])
            receptor = lib['principled']('ReceptorSombraV4', (.8, .8, .8), .9)
            for o in bpy.data.objects:
                if o.type == 'MESH' and o.get('decoracion') and not o.get('acento'):"""),
    # 6. Geometría auxiliar del lavamanos (AUX_GEOMETRIA=1).
    ("""        _, info[lid] = lavamanos_stl(objs, lid)
        render(s, *todo[lid])""", """        _, info[lid] = lavamanos_stl(objs, lid)
        if AUX_GEOMETRIA:
            geometria_aux(s, lid)
        render(s, *todo[lid])"""),
    # 5. Luz de producto.
    ("""    esc['camara_producto'](s, ENC)
    return s""", """    esc['camara_producto'](s, ENC)
    luz_producto_v5(s)
    return s"""),
    # 8. Grifería en capa propia (flujo 87890707, rama "Grifería en capa propia", 2026-12-14). Dos fases nuevas
    #    por lavamanos, con la misma escena, anclaje y asiento del grifo que la fase lavamanos:
    #    lavamanos-sin-griferia  griferia/lavamanos-<id>-sin-griferia.png: grifo y tapón invisibles a cámara
    #                            (siguen proyectando sombra y reflejándose), para la migración y altas nuevas.
    #    griferia                griferia/griferia-<id>-<acabado>.png: solo grifo + tapón, con el lavamanos y el
    #                            mueble de corte como holdout (alfa con la oclusión correcta). --acabado <id> de
    #                            `griferia_acabados` del catálogo (por defecto, todos los que ofrece el lavamanos).
    ("""FASES = {'muebles': fase_muebles, 'lavamanos': fase_lavamanos, 'sombras': fase_sombras, 'escena': fase_escena}""",
     """def _poner_modelo(modelo, info):
    # Cambia el grifo genérico por un modelo de griferias/*.py (mm, eje de la perforación en el origen).
    from mathutils import Matrix
    mg = {}
    exec(compile((ROOT / modelo['script']).read_text(encoding='utf-8'), modelo['script'], 'exec'), mg)
    x, y = info['grifo_xy_mm']
    T = Matrix.Translation((x / 1000, y / 1000, info['grifo_deck_z_mm'] / 1000)) @ Matrix.Scale(.001, 4)
    for o in [o for o in bpy.data.objects if o.name.startswith('Grifo_') and not o.hide_render]:
        o.hide_render = True
    cromo, oscuras, indices = mg['MODELOS'][modelo['id']]()
    bpy.context.view_layer.update()
    prin = lib['principled']
    for i, o in enumerate(cromo + oscuras + indices):
        mg['aplicar'](o)
        o.data.transform(T @ o.matrix_world)
        o.matrix_world = Matrix.Identity(4)
        rojo = 'rojo' in o.name
        o.data.materials.clear()
        if o in cromo:
            o.data.materials.append(prin('GriferiaMetal', (.9, .9, .9), .05, metal=1.0))
        elif o in oscuras:
            o.data.materials.append(prin('GriferiaOscuro', (.02, .02, .02), .5))
        else:
            o.data.materials.append(prin('GriferiaRojo' if rojo else 'GriferiaAzul', (.6, .01, .01) if rojo else (.01, .03, .3), .2))
        bpy.ops.object.select_all(action='DESELECT')
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        bpy.ops.object.shade_smooth_by_angle(angle=0.5236)
        o['griferia_fija'] = o not in cromo
        o.name = f'Grifo_modelo_{i}'


def _escena_lavamanos_v5(lid, modelo=None):
    s = preparar_producto()
    objs = cargar_glb()
    for o in objs:
        if kind(o) == 'mueble':
            o.is_holdout = True
    corte = GRUPOS[grupo_de(lid)]['mueble_corte']
    if MUEBLES[corte]['fuente']['tipo'] != 'glb_vitelli':
        for o in importar_mueble(corte, MUEBLES[corte]['acabados'][0], objs):
            o.is_holdout = True
        for o in objs:
            if kind(o) == 'mueble':
                o.hide_render = True
    stl, info = lavamanos_stl(objs, lid)
    if modelo:
        _poner_modelo(modelo, info)
    grif = [o for o in bpy.data.objects if not o.hide_render and o.type == 'MESH'
            and (o.name.startswith('Grifo_') or o.name.startswith('Desague_tapon'))]
    assert any(o.name.startswith('Grifo_') for o in grif), lid
    lav = [o for o in stl if o not in grif]
    return s, lav, grif


def fase_lavamanos_sin_griferia():
    (OUT / 'griferia').mkdir(parents=True, exist_ok=True)
    for lid in [l for l in LAVAMANOS if aplica(l)]:
        nombre = f'griferia/lavamanos-{lid}-sin-griferia.png'
        h = huella(capa='lavamanos-sin-griferia', producto=entradas_producto(), **entradas_lavamanos(lid))
        if not pendiente(nombre, h):
            continue
        s, lav, grif = _escena_lavamanos_v5(lid)
        for o in grif:
            o.visible_camera = False
        render(s, nombre, h)


def _material_griferia(acabado):
    m = GRIFERIA_ACABADOS[acabado]['material']
    if m == 'GLB':
        return None
    return lib['principled'](f'Griferia-{acabado}', tuple(m['base']), m['rugosidad'], metal=m['metalico'])


def fase_griferia():
    (OUT / 'griferia').mkdir(parents=True, exist_ok=True)
    for lid in [l for l in LAVAMANOS if aplica(l)]:
        for acabado, ga in GRIFERIA_ACABADOS.items():
            if lid not in ga['lavamanos'] or (solo_acabado and acabado != solo_acabado):
                continue
            nombre = f'griferia/griferia-{lid}-{acabado}.png'
            modelo = ga.get('modelo')
            extra = {'modelo': {'id': modelo['id'], 'script': modelo['script']}, 'modelo_sha': sha_archivo(modelo['script'])} if modelo else {}
            partes = dict(acabado_griferia=ga['material'], producto=entradas_producto(), **entradas_lavamanos(lid), **extra)
            if modelo:
                sombra = f'griferia/lavamanos-{lid}-sombra-{acabado}.png'
                hs = huella(capa='lavamanos-sombra-griferia', **partes)
                if pendiente(sombra, hs):
                    s, lav, grif = _escena_lavamanos_v5(lid, modelo)
                    for o in grif:
                        o.visible_camera = False
                        if o.name.startswith('Desague_tapon'):  # el tapón refleja igual que en la capa base
                            continue
                        for ms in o.material_slots:
                            if not o.get('griferia_fija'):
                                ms.material = _material_griferia(acabado)
                    render(s, sombra, hs)
            arriba = {'lienzo_arriba_px': modelo['lienzo_arriba_px']} if modelo else {}
            h = huella(capa='griferia', **partes, **arriba)
            if not pendiente(nombre, h):
                continue
            s, lav, grif = _escena_lavamanos_v5(lid, modelo)
            if modelo:
                alargar_arriba(s, modelo['lienzo_arriba_px'])
            for o in lav:
                o.is_holdout = True
            mat = _material_griferia(acabado)
            if mat:
                for o in grif:
                    if o.get('griferia_fija'):
                        continue
                    for ms in o.material_slots:
                        ms.material = mat
            render(s, nombre, h)


FASES = {'muebles': fase_muebles, 'lavamanos': fase_lavamanos, 'sombras': fase_sombras, 'escena': fase_escena,
         'lavamanos-sin-griferia': fase_lavamanos_sin_griferia, 'griferia': fase_griferia}"""),
]
for viejo, nuevo in SUSTITUCIONES:
    assert codigo.count(viejo) == 1, f'render-capas-v4.py cambió; revisar la sustitución: {viejo[:60]}'
    codigo = codigo.replace(viejo, nuevo)

# Materiales por grupo (2026-12-24, revisión del usuario: la pata niveladora es de plástico gris y su base, que
# regula, negra): `fuente.materiales_grupo.<grupo> = {nombre, rgb, rugosidad[, metal]}`; esos grupos no llevan veta.
for viejo, nuevo in [
    ("""        for o, g in zip(objs, grupos_):
            o.location += delta
            o.data.materials.clear()
            o.data.materials.append(manija if g == 'manija' else material)""",
     """        extra = {k: lib['principled'](k + v['nombre'], tuple(v['rgb']), v['rugosidad'], metal=v.get('metal', 0.0))
                 for k, v in (f.get('materiales_grupo') or {}).items()}
        for o, g in zip(objs, grupos_):
            o.location += delta
            o.data.materials.clear()
            o.data.materials.append(extra[g] if g in extra else manija if g == 'manija' else material)"""),
    ("            uv_veta_hdr([o for o, g in zip(objs, grupos_) if g != 'manija'])",
     "            uv_veta_hdr([o for o, g in zip(objs, grupos_) if g != 'manija' and g not in extra])"),
]:
    assert codigo.count(viejo) == 1, f'render-capas-v4.py cambió; revisar la sustitución de materiales por grupo: {viejo[:60]}'
    codigo = codigo.replace(viejo, nuevo)

# Muebles a piso: después de las demás sustituciones porque tocan el mismo texto.
for viejo, nuevo in [
    ("""                        o.hide_render = True
                render(s, nombre, h)""", """                        o.hide_render = True
                if m.get('a_piso_mm'):
                    apoyar_en_piso(m, visibles)
                    alargar_abajo(s, PISO_EXTRA_PRODUCTO)
                render(s, nombre, h)"""),
    ("for mid in list(MUEBLES) + ['vacio']:", "for mid in list(MUEBLES) + ['vacio', 'vacio-piso']:"),
    ("partes = {} if mid == 'vacio' else entradas_mueble(mid)", "partes = {} if mid == 'vacio' else {'lienzo': 'piso'} if mid == 'vacio-piso' else entradas_mueble(mid)"),
    ("            _antes_v5 = set(bpy.data.objects)\n            if mid != 'vacio':", """            if mid == 'vacio-piso' or MUEBLES.get(mid, {}).get('a_piso_mm'):
                alargar_abajo(s, PISO_EXTRA_AMBIENTE)
            _antes_v5 = set(bpy.data.objects)
            if not mid.startswith('vacio'):"""),
    ("""                visibles = importar_mueble(mid, MUEBLES[mid]['acabados'][0], glb)
                for o in glb or []:""", """                visibles = importar_mueble(mid, MUEBLES[mid]['acabados'][0], glb)
                if MUEBLES[mid].get('a_piso_mm'):
                    apoyar_en_piso(MUEBLES[mid], visibles)
                for o in glb or []:"""),
]:
    assert codigo.count(viejo) == 1, f'render-capas-v4.py cambió; revisar la sustitución de muebles a piso: {viejo[:60]}'
    codigo = codigo.replace(viejo, nuevo)

g = {'__file__': str(_src4), '__name__': '__main__', 'alargar_abajo': alargar_abajo, 'alargar_arriba': alargar_arriba, 'apoyar_en_piso': apoyar_en_piso,
     'PISO_EXTRA_AMBIENTE': PISO_EXTRA_AMBIENTE, 'PISO_EXTRA_PRODUCTO': PISO_EXTRA_PRODUCTO, 'CATALOGO_V5': CATALOGO_V5, 'ESC_V5': ESC_V5,
     'TAPA_Z_V5': v5['v4']['PISO_Z'] + v5['ALTURA_TAPA_PISO'], 'luz_producto_v5': luz_producto_v5, 'geometria_aux': geometria_aux, 'sombra_luz_v5': sombra_luz_v5, 'desague_visible': desague_visible, 'AUX_GEOMETRIA': AUX_GEOMETRIA,
     'GRIFERIA_ACABADOS': {k: v for k, v in CATALOGO_V5['griferia_acabados'].items() if k != 'nota'}}
exec(compile(codigo, str(_src4), 'exec'), g)
