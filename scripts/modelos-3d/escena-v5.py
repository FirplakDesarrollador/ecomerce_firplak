"""Escena v5 del Mix & Match: PROPUESTA PARALELA con vista ISO elevada (flujo VIBEWORKFLOW dffb6324,
modo "propuesta paralela"). No reemplaza a la escena v4 publicada ni toca sus archivos.

Reutiliza escena-v4.py como biblioteca (cuarto, ventana, sol, cielo y constructores de ambientes) sin
editarlo, y cambia solo:
  - la cámara: vista elevada desde la izquierda en la que se vea el desagüe del lavamanos;
  - la carpeta de salida: assets-fuente/generativo-63x48/ambientes-v5.

Criterio de aceptación de la vista (pedido del usuario, 2026-12-09): el desagüe del lavamanos debe
verse. Se mide con rayos desde la cámara hacia el desagüe y un anillo de 2,5 cm a su alrededor: un
punto es visible si ningún objeto se interpone antes de llegar a él.

CLI:
  blender -b -P scripts/modelos-3d/escena-v5.py -- variantes [--muestras 32] [--pct 50] [--ambiente moderno]
      -> ambientes-v5/variantes/<id>.png y ambientes-v5/variantes/variantes.json
  blender -b -P scripts/modelos-3d/escena-v5.py -- encuadre
      -> ambientes-v5/encuadre-v5.json (cámara aprobada A + recorte del producto), congelado
  blender -b -P scripts/modelos-3d/escena-v5.py -- revision-ambiente <id> [--muestras 128] [--pct 100]
      -> ambientes-v5/greybox-<id>.blend, -vacio.png, -sin-juntas.png, -con-producto.png, rasgos-v5.json
No llama servicios de IA (0 créditos).
"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Vector

ROOT = Path(__file__).resolve().parents[2]
_V4 = ROOT / 'scripts/modelos-3d/escena-v4.py'
v4 = {'__file__': str(_V4), '__name__': 'escena_v4_base'}
exec(compile(_V4.read_text(encoding='utf-8'), str(_V4), 'exec'), v4)

OUT = ROOT / 'assets-fuente/generativo-63x48/ambientes-v5'
v4['OUT'] = OUT  # cualquier salida de la biblioteca v4 cae en la carpeta v5, nunca en ambientes-v4
AMB_RES = v4['AMB_RES']  # mismo lienzo 1800 x 1200 (decisión del usuario)
lib = v4['lib']

# Altura del mueble (regla del usuario 2026-12-11, flujo 87890707): la parte superior del mueble queda a
# 80 cm del piso. El GLB del Vitelli trae la tapa en z 0,48 (77 cm sobre el piso v4 en z −0,29); al cargarlo
# se sube entero hasta `PISO_Z + 0,80`. Todos los muebles y lavamanos se anclan a esa carcasa
# (`marco_contacto` en render-capas-v4.py), así que greybox, capas y sombras quedan a la misma altura.
ALTURA_TAPA_PISO = 0.80
_cargar_producto_glb = lib['cargar_producto']


def tope_carcasa(objs):
    bpy.context.view_layer.update()
    zs = [(o.matrix_world @ v.co).z for o in objs if o.type == 'MESH' and o.name.startswith('Carcasa_')
          for v in o.data.vertices]
    assert zs, 'el GLB no trae Carcasa_'
    return max(zs)


def cargar_producto_80(*a, **k):
    objs = _cargar_producto_glb(*a, **k)
    dz = v4['PISO_Z'] + ALTURA_TAPA_PISO - tope_carcasa(objs)
    raices = set()
    for o in objs:  # la lista no trae los vacíos raíz del GLB: se suben sus ancestros sin padre
        while o.parent is not None:
            o = o.parent
        raices.add(o)
    for o in raices:
        o.location.z += dz
    altura = tope_carcasa(objs) - v4['PISO_Z']
    assert abs(altura - ALTURA_TAPA_PISO) < 1e-4, f'tapa a {altura:.4f} m del piso'
    print(f'ALTURA_TAPA_PISO_MM {altura * 1000:.1f}', flush=True)
    return objs


lib['cargar_producto'] = cargar_producto_80

# Encuadre "producto protagonista": alto del producto en el lienzo y posición de su centro.
ALTO_PRODUCTO = 0.52  # 2026-12-09 reencuadre (0,46 y 0,50 veían más allá del extremo de la pared izquierda): el escenario web (~2,5:1 en escritorio) muestra solo el 55-60 % inferior del lienzo
CENTRO_PRODUCTO = (0.50, 0.71)  # y en móvil solo la franja central x 0,32-0,68 (mismo hueco que v4). Encuadre 1 archivado en encuadre-1-protagonista/

# Variantes a comparar. elev = grados por debajo del horizonte; yaw negativo = cámara a la izquierda.
# Ronda 1 (ISO, 2026-12-09): el usuario eligió A; luego la reemplazó por la cámara de su foto de
# referencia (ronda 2). Se conservan para la trazabilidad de variantes/iso-archivado.
VARIANTES_ISO = [
    {'id': 'A-orto-iso', 'tipo': 'ORTHO', 'yaw': -45.0, 'elev': 35.264,
     'nota': 'Isométrica real (ortográfica, 45°/35,26°): sin puntos de fuga, verticales siempre rectas.'},
    {'id': 'B-orto-suave', 'tipo': 'ORTHO', 'yaw': -30.0, 'elev': 38.0,
     'nota': 'Ortográfica más cercana al lado de la vista actual (yaw −30°, 38° hacia abajo).'},
    {'id': 'C-persp-elevada', 'tipo': 'PERSP', 'yaw': -30.0, 'elev': 38.0, 'dist': 1.9,
     'nota': 'Perspectiva con cámara nivelada (verticales rectas) alta y cercana, encuadre por shift.'},
]
# Ronda 2 (2026-12-09): cámara de la foto de referencia del usuario (perspectiva, frente-izquierda,
# el frente se ve más que el costado, ~35-38° hacia abajo, verticales rectas). Cámara nivelada con
# shift; solo cambia la distancia (fuerza de la perspectiva). El encuadre sigue el hueco del escenario.
VARIANTES_D = [
    {'id': 'D1-persp-cerca', 'tipo': 'PERSP', 'yaw': -30.0, 'elev': 38.0, 'dist': 1.9,
     'nota': 'Como la referencia, cámara cerca (~1,9 m): perspectiva marcada.'},
    {'id': 'D2-persp-media', 'tipo': 'PERSP', 'yaw': -30.0, 'elev': 38.0, 'dist': 2.7,
     'nota': 'Como la referencia, distancia media (~2,7 m).'},
    {'id': 'D3-persp-lejos', 'tipo': 'PERSP', 'yaw': -30.0, 'elev': 38.0, 'dist': 3.5,
     'nota': 'Como la referencia, cámara lejos (~3,5 m): perspectiva suave, casi ISO.'},
]
# Ronda 3 (2026-12-09): D1 deformaba el mueble (lente 19 mm + cámara nivelada mirando 38° abajo
# estira la vertical). Las referencias de catálogo del usuario son cámara INCLINADA hacia el producto
# con teleobjetivo lejano: verticales con leve fuga y proporciones intactas. La cámara apunta al
# centro del producto (su perspectiva es la de una foto de catálogo) y el shift solo lo baja al hueco
# del escenario. El usuario acepta tapar parte del desagüe del Oslo.
VARIANTES = [
    {'id': 'T1-tele-3m', 'tipo': 'PERSP_TILT', 'yaw': -30.0, 'elev': 30.0, 'dist': 3.0,
     'nota': 'Inclinada, 30° abajo, frente-izquierda, cámara a ~3 m.'},
    {'id': 'T2-tele-5m', 'tipo': 'PERSP_TILT', 'yaw': -30.0, 'elev': 30.0, 'dist': 5.0,
     'nota': 'Inclinada, 30° abajo, frente-izquierda, teleobjetivo a ~5 m (como las referencias).'},
    {'id': 'T3-tele-frontal', 'tipo': 'PERSP_TILT', 'yaw': -20.0, 'elev': 28.0, 'dist': 5.0,
     'nota': 'Más frontal (yaw −20°), 28° abajo, teleobjetivo a ~5 m.'},
    {'id': 'T4-tele-alta', 'tipo': 'PERSP_TILT', 'yaw': -30.0, 'elev': 35.0, 'dist': 5.0,
     'nota': 'Inclinada, 35° abajo (más desagüe), teleobjetivo a ~5 m.'},
]
# Barrido 2026-12-09 (Oslo, desagüe = tapa del sifón): visible al 100 % con yaw −45° desde 35° de
# elevación y con yaw −30° desde 38°. Por debajo, el borde frontal de la poceta lo tapa.


def lavamanos_visible():
    """Mallas del lavamanos cargado (esmalte), sin grifería."""
    return [o for o in bpy.data.objects if o.type == 'MESH' and not o.hide_render
            and any(s.material and s.material.name.startswith('LavamanosEsmalte') for s in o.material_slots)]


def punto_desague(objs):
    """Centro del desagüe: la cara más baja de la poceta QUE MIRA HACIA ARRIBA (fondo interior de la
    poceta) dentro de la zona central. La cara exterior inferior mira hacia abajo y queda descartada."""
    caras = []
    for o in objs:
        M, N = o.matrix_world, o.matrix_world.to_3x3().inverted().transposed()
        for p in o.data.polygons:
            if (N @ p.normal).normalized().z > 0.6:
                caras.append(M @ p.center)
    xs, ys = [v.x for v in caras], [v.y for v in caras]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    dentro = [v for v in caras if x0 + 0.25 * (x1 - x0) < v.x < x1 - 0.25 * (x1 - x0)
              and y0 + 0.25 * (y1 - y0) < v.y < y1 - 0.25 * (y1 - y0)]
    zmin = min(v.z for v in dentro)
    fondo = [v for v in dentro if v.z < zmin + 0.006]
    c = sum(fondo, Vector()) / len(fondo)
    return Vector((c.x, c.y, zmin))


def visibilidad_desague(s, centro, radio=0.025, n=12):
    """Fracción de puntos (centro + anillo) que la cámara ve sin obstáculos."""
    cam = s.camera
    dg = bpy.context.evaluated_depsgraph_get()
    fwd = cam.matrix_world.to_3x3() @ Vector((0, 0, -1))
    pts = [centro] + [centro + Vector((radio * math.cos(2 * math.pi * i / n), radio * math.sin(2 * math.pi * i / n), 0))
                      for i in range(n)]
    vistos = 0
    for p in pts:
        # Objetivo = la superficie visible desde arriba en ese punto (tapa/rejilla del sifón o fondo).
        p = _superficie_arriba(s, dg, p) + Vector((0, 0, 0.001))
        if cam.data.type == 'ORTHO':
            origen = p - fwd * 2.0  # dentro del cuarto: no choca con techo ni paredes
        else:
            origen = cam.matrix_world.translation
        d = p - origen
        if not _obstruido(s, dg, origen, p):
            vistos += 1
    return vistos / len(pts)


def _superficie_arriba(s, dg, p, alto=0.12):
    """Primer punto visible en render bajando en vertical desde `alto` m sobre p."""
    o = p + Vector((0, 0, alto))
    for _ in range(32):
        hit, loc, _n, _i, obj, _m = s.ray_cast(dg, o, Vector((0, 0, -1)), distance=alto + 0.05)
        if not hit:
            return p
        if not obj.hide_render and obj.visible_camera:
            return loc
        o = loc + Vector((0, 0, -1e-4))
    return p


def _obstruido(s, dg, origen, destino):
    """True si un objeto VISIBLE en render se interpone. ray_cast también choca con objetos ocultos
    (el GLB trae todos los lavamanos superpuestos y solo oculta los demás): se saltan."""
    o = origen.copy()
    for _ in range(32):
        d = destino - o
        if d.length < 0.01:
            return False
        hit, loc, _n, _i, obj, _m = s.ray_cast(dg, o, d.normalized(), distance=d.length)
        if not hit:
            return False
        if (loc - o).length >= d.length - 0.01:
            return False
        if not obj.hide_render and obj.visible_camera:
            return True
        o = loc + d.normalized() * 1e-4
    return True


def centro_producto(objs):
    """Centro de la caja en mundo del producto visible (eje óptico de la cámara inclinada)."""
    pts = [o.matrix_world @ Vector(v) for o in objs for v in o.bound_box]
    return Vector([(min(p[i] for p in pts) + max(p[i] for p in pts)) / 2 for i in range(3)])


def bbox_norm(s, objs):
    """Caja del producto en píxeles del lienzo."""
    return v4['bbox_px'](s, objs)


def encuadrar(s, objs):
    """Escala (lente u ortho_scale) y shift para que el producto ocupe ALTO_PRODUCTO del alto, centrado."""
    c = s.camera.data
    W, H = AMB_RES
    M = max(W, H)
    c.shift_x = c.shift_y = 0.0
    for _ in range(3):
        bpy.context.view_layer.update()
        x0, y0, x1, y1 = bbox_norm(s, objs)
        factor = (ALTO_PRODUCTO * H) / (y1 - y0)
        if c.type == 'ORTHO':
            c.ortho_scale /= factor
        else:
            c.lens *= factor
    bpy.context.view_layer.update()
    x0, y0, x1, y1 = bbox_norm(s, objs)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    c.shift_x = (cx - CENTRO_PRODUCTO[0] * W) / M
    c.shift_y = (CENTRO_PRODUCTO[1] * H - cy) / M
    bpy.context.view_layer.update()
    return bbox_norm(s, objs)


def colocar_camara(s, var, objetivo):
    c = s.camera
    yaw, elev = math.radians(var['yaw']), math.radians(var['elev'])
    if var['tipo'] == 'ORTHO':
        c.data.type = 'ORTHO'
        c.data.ortho_scale = 2.0
        c.rotation_euler = Euler((math.radians(90) - elev, 0.0, yaw))
        fwd = c.rotation_euler.to_matrix() @ Vector((0, 0, -1))
        c.location = objetivo - fwd * 2.6
    else:
        c.data.type = 'PERSP'
        c.data.lens = 35.0
        c.data.sensor_fit, c.data.sensor_width = 'AUTO', 36.0  # igual que camara_ambiente()
        # PERSP: nivelada (verticales rectas). PERSP_TILT: inclinada hacia el objetivo (leve fuga).
        c.rotation_euler = Euler((math.radians(90) - (elev if var['tipo'] == 'PERSP_TILT' else 0.0), 0.0, yaw))
        d = var['dist']
        c.location = Vector((objetivo.x + math.sin(yaw) * d, objetivo.y - math.cos(yaw) * d,
                             objetivo.z + d * math.tan(elev)))
    c.data.clip_start = 0.05
    c.data.clip_end = 30.0
    s.render.resolution_x, s.render.resolution_y = AMB_RES
    ocultar_set_a_camara()


def ocultar_set_a_camara():
    """Vista desde arriba: el techo y la pared lateral izquierda (junto a la cámara) se cruzan con el
    volumen de visión. Son set: invisibles a cámara, pero siguen dando rebote de luz y sombra."""
    for o in bpy.data.objects:
        if o.type == 'MESH' and (o.name == 'Techo' or o.name.startswith('Lateral')):
            if o.name == 'Techo' or _bbox_x_min(o) < -1.5:  # Lateral-1a..1d = pared izquierda
                o.visible_camera = False


def _bbox_x_min(o):
    return min((o.matrix_world @ Vector(v)).x for v in o.bound_box)


def verticalidad_px(s):
    """Desvío en X (px) de la esquina derecha del cuarto proyectada del piso al techo."""
    p0 = v4['proyectar'](s, 1.6, 0, v4['PISO_Z'])
    p1 = v4['proyectar'](s, 1.6, 0, 2.16)
    return abs(p1[0] - p0[0])


def variantes(muestras, pct, ambiente):
    dst = OUT / 'variantes'
    dst.mkdir(parents=True, exist_ok=True)
    resultados = []
    for var in VARIANTES:
        s = v4['abrir'](ambiente)
        ampliar_cuarto()
        s.cycles.samples = muestras
        s.render.film_transparent = False
        v4['acentos'](True)
        prod = lib['cargar_producto']('oslo', str(ROOT / 'public/images/muebles/vitelli-63/acabados/soder.webp'))
        visibles = [o for o in prod if not o.hide_render]
        cuenca = lavamanos_visible()
        des = punto_desague(cuenca)
        colocar_camara(s, var, centro_producto(visibles) if var['tipo'] == 'PERSP_TILT' else des)
        caja = encuadrar(s, visibles)
        vis = visibilidad_desague(s, des)
        cam = s.camera
        r = {**var,
             'camera_type': cam.data.type,
             'camera_position': [round(v, 5) for v in cam.location],
             'camera_rotation': [round(v, 7) for v in cam.rotation_euler],
             'lens_mm': round(cam.data.lens, 3) if cam.data.type == 'PERSP' else None,
             'ortho_scale': round(cam.data.ortho_scale, 4) if cam.data.type == 'ORTHO' else None,
             'shift': [round(cam.data.shift_x, 5), round(cam.data.shift_y, 5)],
             'product_bbox_px': [round(v, 1) for v in caja],
             'desague_mundo': [round(v, 4) for v in des],
             'desague_px': [round(v, 1) for v in v4['proyectar'](s, *des)],
             'desague_visible_fraccion': round(vis, 3),
             'verticalidad_esquina_px': round(verticalidad_px(s), 2),
             'producto_dentro_del_lienzo': caja[0] >= 0 and caja[1] >= 0 and caja[2] <= AMB_RES[0]
                                           and caja[3] <= AMB_RES[1]}
        s.render.resolution_percentage = pct
        s.render.filepath = str(dst / f"{var['id']}.png")
        bpy.ops.render.render(write_still=True)
        resultados.append(r)
        print('VARIANTE_V5', json.dumps(r, ensure_ascii=False), flush=True)
    (dst / 'variantes.json').write_text(json.dumps({'ambiente': ambiente, 'lienzo': list(AMB_RES),
                                                    'variantes': resultados}, indent=2, ensure_ascii=False),
                                        encoding='utf-8')


# ---- Cámara aprobada v5 (variante A, elegida por el usuario el 2026-12-09) ----------------------
CAMARA_APROBADA = 'T2-tele-5m'  # aprobada por el usuario 2026-12-09 (ronda 3; D1 deformaba el mueble, archivada en d1-archivado/; antes 'A-orto-iso')
PROD_RES = 1600
MARGEN_PRODUCTO = 0.05  # encuadre 2: con 0,08 el recorte salía del lienzo por abajo; holgura por lado del recorte de producto (≥3 % exigido por el flujo)


def variante(id_):
    return next(v for v in VARIANTES if v['id'] == id_)


def leer_encuadre():
    return json.loads((OUT / 'encuadre-v5.json').read_text(encoding='utf-8'))


def camara_ambiente(s, enc):
    """Cámara del lienzo del ambiente desde encuadre-v5.json (congelada: no se recalcula)."""
    c = s.camera
    c.data.type = enc['camera_type']
    c.location = enc['camera_position']
    c.rotation_euler = Euler(enc['camera_rotation'])
    if c.data.type == 'ORTHO':
        c.data.ortho_scale = enc['environment_ortho_scale']
    else:
        c.data.sensor_fit = 'AUTO'
        c.data.sensor_width = 36.0
        c.data.lens = enc['environment_lens_mm']
    c.data.shift_x, c.data.shift_y = enc['environment_shift']
    c.data.clip_start, c.data.clip_end = 0.05, 30.0
    s.render.resolution_x, s.render.resolution_y = AMB_RES
    ocultar_set_a_camara()
    bpy.context.view_layer.update()  # matrix_world al día: proyectar() la usa antes de cualquier render


def camara_producto(s, enc):
    """Misma posición y rotación; escala (ortho_scale o lente) y shift del recorte cuadrado."""
    camara_ambiente(s, enc)
    c = s.camera
    if c.data.type == 'ORTHO':
        c.data.ortho_scale = enc['product_ortho_scale']
    else:
        c.data.lens = enc['product_lens_mm']
    c.data.shift_x, c.data.shift_y = enc['product_shift']
    s.render.resolution_x = s.render.resolution_y = PROD_RES
    bpy.context.view_layer.update()


# Encuadre 2 (producto al 50 % del alto): la vista abierta ve por encima del cuarto v4 (2,45 m de
# alto, techo oculto a cámara). Solo en v5 suben 1 m todas las superficies del cuarto (paredes, dintel
# de la ventana y techo). La pared izquierda NO se mueve: su ventana da el sol del ambiente aprobado
# (probado 2026-12-09: correrla 1,4 m apagaba la mancha de sol). Planta, esquina derecha y unión que
# mide el validador no cambian.
AMPLIAR_ALTO = 1.0  # m que suben paredes y techo


def ampliar_cuarto():
    for o in bpy.data.objects:
        if not v4['es_cuarto'](o):
            continue
        if o.data.users > 1:
            o.data = o.data.copy()
        mw = o.matrix_world
        inv = mw.inverted()
        for v in o.data.vertices:
            w = mw @ v.co
            if w.z > 2.1:
                w.z += AMPLIAR_ALTO
                v.co = inv @ w
    bpy.context.view_layer.update()


# ---- Ajustes de ambiente (rama "ajustes" del flujo 87890707) -----------------------------------
# Decoración que se agrega o quita por ambiente sobre la base v4. Todo objeto agregado lleva
# decoracion=True (se oculta en capas de producto, recibe la sombra del producto) y ajuste=<id>.
# 2026-12-09: toallero negro mate con toalla avena al nivel del lavamanos, en la pared del fondo
# A LA DERECHA del mueble (x 0,315), antes de la planta (x 1,13). Pedido del usuario sobre la Opción F
# (primero quedó a la izquierda, entre la ventana y el mueble; el usuario lo pidió a la derecha).
AJUSTES_AMBIENTE = {'moderno': {'agregar': ['toallero'], 'quitar': []}}
TOALLERO = {'x0': 0.44, 'x1': 0.72, 'y': -0.065, 'z': 0.55,  # +3 cm con la tapa a 80 cm (2026-12-11)
             'caida_frente': 0.32, 'caida_atras': 0.25}


def _girar(o, rot):
    o.rotation_euler = rot
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(rotation=True)
    return o


def toallero():
    t = TOALLERO
    metal = v4['mat']('ToalleroNegroMate', (0.02, 0.02, 0.02), 0.45, 1.0)
    tela = _material_rizo()
    cx, largo, y, z = (t['x0'] + t['x1']) / 2, t['x1'] - t['x0'], t['y'], t['z']
    props = {'decoracion': True, 'ajuste': 'toallero'}
    barra = _girar(v4['cilindro']('Toallero-barra', cx, y, z, 0.009, largo, metal, **props), (0, math.pi / 2, 0))
    for i, x in enumerate((t['x0'] + 0.012, t['x1'] - 0.012)):
        _girar(v4['cilindro'](f'Toallero-soporte-{i}', x, y / 2, z, 0.007, abs(y), metal, **props), (math.pi / 2, 0, 0))
        _girar(v4['cilindro'](f'Toallero-roseta-{i}', x, -0.004, z, 0.018, 0.008, metal, **props), (math.pi / 2, 0, 0))
    _toalla_tela('Toalla-tela', cx, y, z, largo - 0.05, t['caida_frente'], t['caida_atras'], tela, barra, props)


TOALLA = {'espesor': 0.0055, 'paso': 0.0075, 'n_ancho': 30, 'cuadros': 70, 'semilla': 7}


def _material_rizo():
    """Rizo de algodón color avena: pelo (sheen) y relieve fino de bucles; franja tejida plana (dobby) a
    3-6 cm del borde y dobladillo de 1 cm, por la coordenada UV de largo en metros (v = s / L)."""
    tela = bpy.data.materials.get('ToallaRizo')
    if tela:
        return tela
    tela = v4['mat']('ToallaRizo', (0.62, 0.58, 0.52), 1.0)
    nt = tela.node_tree
    n, ln = nt.nodes, nt.links.new
    bsdf = n['Principled BSDF']
    bsdf.inputs['Sheen Weight'].default_value = 0.9
    bsdf.inputs['Sheen Roughness'].default_value = 0.45
    bsdf.inputs['Sheen Tint'].default_value = (1.0, 0.97, 0.92, 1)
    coord = n.new('ShaderNodeTexCoord')
    # Bucles del rizo (~1,5 mm) y moteado suave (~2 cm): coordenadas de objeto en metros.
    bucles = n.new('ShaderNodeTexNoise')
    bucles.inputs['Scale'].default_value = 650.0
    bucles.inputs['Detail'].default_value = 3.0
    ln(coord.outputs['Object'], bucles.inputs['Vector'])
    mota = n.new('ShaderNodeTexNoise')
    mota.inputs['Scale'].default_value = 45.0
    mota.inputs['Detail'].default_value = 2.0
    ln(coord.outputs['Object'], mota.inputs['Vector'])
    # Largo en metros desde el borde del frente: UV.y * L (L va en la propiedad 'largo' del objeto).
    largo = n.new('ShaderNodeAttribute')
    largo.attribute_type, largo.attribute_name = 'OBJECT', 'largo'
    sep = n.new('ShaderNodeSeparateXYZ')
    ln(coord.outputs['UV'], sep.inputs['Vector'])
    s = n.new('ShaderNodeMath')
    s.operation = 'MULTIPLY'
    ln(sep.outputs['Y'], s.inputs[0])
    ln(largo.outputs['Fac'], s.inputs[1])

    def franja(centro, medio):
        c = n.new('ShaderNodeMath')
        c.operation = 'COMPARE'
        ln(s.outputs['Value'], c.inputs[0])
        c.inputs[1].default_value, c.inputs[2].default_value = centro, medio
        return c
    dobby = franja(0.045, 0.014)        # franja tejida
    dobladillo = franja(0.005, 0.005)   # dobladillo del borde
    plano = n.new('ShaderNodeMath')
    plano.operation = 'MAXIMUM'
    ln(dobby.outputs['Value'], plano.inputs[0])
    ln(dobladillo.outputs['Value'], plano.inputs[1])
    # Color: avena con moteado de +-3 %; franja algo más oscura y con brillo de hilo.
    base = n.new('ShaderNodeMix')
    base.data_type = 'RGBA'
    base.inputs['A'].default_value = (0.595, 0.555, 0.495, 1)
    base.inputs['B'].default_value = (0.645, 0.605, 0.545, 1)
    ln(mota.outputs['Fac'], base.inputs['Factor'])
    color = n.new('ShaderNodeMix')
    color.data_type = 'RGBA'
    ln(plano.outputs['Value'], color.inputs['Factor'])
    ln(base.outputs['Result'], color.inputs['A'])
    color.inputs['B'].default_value = (0.50, 0.46, 0.405, 1)
    ln(color.outputs['Result'], bsdf.inputs['Base Color'])
    # Relieve: fuerte en el rizo, casi nulo en la franja plana.
    fuerza = n.new('ShaderNodeMapRange')
    ln(plano.outputs['Value'], fuerza.inputs['Value'])
    fuerza.inputs['To Min'].default_value, fuerza.inputs['To Max'].default_value = 0.35, 0.06
    relieve = n.new('ShaderNodeBump')
    relieve.inputs['Distance'].default_value = 0.0012
    ln(fuerza.outputs['Result'], relieve.inputs['Strength'])
    ln(bucles.outputs['Fac'], relieve.inputs['Height'])
    ln(relieve.outputs['Normal'], bsdf.inputs['Normal'])
    return tela


def _toalla_tela(nombre, cx, yb, zb, ancho, caida_f, caida_a, material, barra, props):
    """Toalla de rizo colgada sobre la barra: UNA tela continua (frente, vuelta sobre la barra, atrás) que
    se asienta con simulación de tela (gravedad, choque con barra, pared y consigo misma) para que la
    caída, los pliegues y la vuelta sean naturales; luego espesor (Solidify) y bordes redondos (Subsurf).
    La simulación es determinista (semilla fija, mismos cuadros)."""
    import bmesh
    import random
    T = TOALLA
    rb = 0.009 + T['espesor'] / 2 + 0.0015          # radio de la vuelta: barra + medio espesor + holgura
    arco = math.pi * rb
    L = caida_f + arco + caida_a
    ns, nx = int(round(L / T['paso'])), T['n_ancho']
    azar = random.Random(T['semilla'])
    fases = [azar.uniform(0, 2 * math.pi) for _ in range(4)]

    def punto(sv, tx):
        """Posición inicial para la coordenada de largo sv (m) y de ancho tx (0-1)."""
        x = cx + (tx - 0.5) * ancho
        if sv <= caida_f:                                   # frente, de abajo hacia la barra
            d, lado = caida_f - sv, -1
            y, zz = yb - rb, zb - d
        elif sv <= caida_f + arco:                          # vuelta sobre la barra
            phi = (sv - caida_f) / rb
            return Vector((x, yb - rb * math.cos(phi), zb + rb * math.sin(phi))), 1.0
        else:                                               # atrás, de la barra hacia abajo
            d, lado = sv - caida_f - arco, 1
            y, zz = yb + rb, zb - d
        # Pliegues verticales suaves que crecen hacia abajo; el borde se abre un poco (vuelo).
        a = 0.0075 * min(1.0, d / 0.18)
        k = 0 if lado < 0 else 2
        onda = a * (math.sin(2 * math.pi * 1.55 * tx + fases[k]) + 0.45 * math.sin(2 * math.pi * 3.1 * tx + fases[k + 1]))
        x += (tx - 0.5) * ancho * 0.04 * min(1.0, d / caida_f)
        y += lado * (abs(onda) * 0.6 + 0.4 * onda) + azar.uniform(-4e-4, 4e-4)
        return Vector((x, y, zz)), (1.0 if d < 0.035 else 0.0)

    me = bpy.data.meshes.new(nombre)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new('UVMap')
    filas, pesos = [], []
    for j in range(ns + 1):
        sv = L * j / ns
        fila = []
        for i in range(nx + 1):
            pos, w = punto(sv, i / nx)
            fila.append(bm.verts.new(pos))
            pesos.append(w)
        filas.append(fila)
    for j in range(ns):
        for i in range(nx):
            f = bm.faces.new((filas[j][i], filas[j][i + 1], filas[j + 1][i + 1], filas[j + 1][i]))
            for lp, (ii, jj) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[uv].uv = (ii / nx, jj / ns)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(nombre, me)
    bpy.context.scene.collection.objects.link(o)
    o.data.materials.append(material)
    o['largo'] = L
    fijo = o.vertex_groups.new(name='fijo')
    for idx, w in enumerate(pesos):
        if w > 0:
            fijo.add([idx], w, 'REPLACE')

    # Colisionadores temporales: la barra y la pared (plano en y = 0, normal hacia la cámara).
    sc = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=2.0, location=(cx, -0.0005, zb - 0.3), rotation=(math.pi / 2, 0, 0))
    pared = bpy.context.active_object
    for c in (barra, pared):
        c.modifiers.new('choque', 'COLLISION')
        c.collision.thickness_outer = 0.002
        c.collision.cloth_friction = 20.0
    tela = o.modifiers.new('tela', 'CLOTH')
    cs = tela.settings
    cs.quality = 10
    cs.mass = 0.35                      # kg: toalla de manos de rizo
    cs.tension_stiffness = cs.compression_stiffness = 20
    cs.shear_stiffness = 8
    cs.bending_stiffness = 0.08         # rizo blando
    cs.air_damping = 4.0
    cs.vertex_group_mass = 'fijo'
    cs.pin_stiffness = 1.0
    cc = tela.collision_settings
    cc.use_collision = True
    cc.distance_min = 0.0025
    cc.use_self_collision = True
    cc.self_distance_min = 0.003
    tela.point_cache.frame_start, tela.point_cache.frame_end = 1, T['cuadros']
    cuadro0 = sc.frame_current
    for f in range(1, T['cuadros'] + 1):
        sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    asentada = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    o.modifiers.remove(tela)
    vieja, o.data = o.data, asentada
    bpy.data.meshes.remove(vieja)
    sc.frame_set(cuadro0)
    for c in (barra, pared):
        c.modifiers.remove(c.modifiers['choque'])
    bpy.data.objects.remove(pared, do_unlink=True)

    esp = o.modifiers.new('espesor', 'SOLIDIFY')
    esp.thickness, esp.offset = T['espesor'], 0.0
    o.modifiers.new('suave', 'SUBSURF').levels = 2
    for pol in o.data.polygons:
        pol.use_smooth = True
    return v4['_props'](o, props)


CONSTRUCTORES_AJUSTE = {'toallero': toallero}


def ajustar_ambiente(ambiente):
    aj = AJUSTES_AMBIENTE.get(ambiente, {})
    for prefijo in aj.get('quitar', []):
        for o in [o for o in bpy.data.objects if o.name.startswith(prefijo)]:
            bpy.data.objects.remove(o, do_unlink=True)
    for nombre in aj.get('agregar', []):
        CONSTRUCTORES_AJUSTE[nombre]()
    bpy.context.view_layer.update()


def abrir(ambiente, enc=None):
    s = v4['abrir'](ambiente)
    ampliar_cuarto()
    ajustar_ambiente(ambiente)
    camara_ambiente(s, enc or leer_encuadre())
    return s


def encuadre_producto(s, objs):
    """Recorte cuadrado del producto dentro del lienzo (en ortográfica: escala lineal, sin lente).

    El recorte de lado `lado` px del lienzo se renderiza a PROD_RES con ortho_scale_prod =
    ortho_scale_amb * lado / max(W, H). Su centro = punto principal + shift_prod * lado (como en v4)."""
    W, H = AMB_RES
    M = max(W, H)
    c = s.camera.data
    x0, y0, x1, y1 = bbox_norm(s, objs)
    lado = max(x1 - x0, y1 - y0) / (1 - 2 * MARGEN_PRODUCTO)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    ppx, ppy = W / 2 - c.shift_x * M, H / 2 + c.shift_y * M
    psx, psy = round((cx - ppx) / lado, 5), round(-(cy - ppy) / lado, 5)
    cx, cy = ppx + psx * lado, ppy - psy * lado
    recorte = [cx - lado / 2, cy - lado / 2, cx + lado / 2, cy + lado / 2]
    holgura = min(x0 - recorte[0], y0 - recorte[1], recorte[2] - x1, recorte[3] - y1) / lado
    # Ortográfica: ortho_scale_prod = ortho_scale_amb * lado / M. Perspectiva (sensor AUTO de 36 mm sobre
    # el lado mayor): lente_prod = lente_amb * M / lado (misma relación que v4).
    escala = ({'product_ortho_scale': round(c.ortho_scale * lado / M, 6)} if c.type == 'ORTHO'
              else {'product_lens_mm': round(c.lens * M / lado, 6)})
    return {**escala, 'product_shift': [psx, psy],
            'product_resolution': [PROD_RES, PROD_RES], 'product_crop_in_background': recorte,
            'product_bbox_vitelli_oslo_px': [x0, y0, x1, y1], 'margin_fraction_min': round(holgura, 4),
            'verified_full_product_crop_inside_background':
                recorte[0] >= 0 and recorte[1] >= 0 and recorte[2] <= W and recorte[3] <= H}


def fijar_encuadre():
    """Calcula y congela encuadre-v5.json con la cámara aprobada, Vitelli + Oslo y el primer ambiente."""
    OUT.mkdir(parents=True, exist_ok=True)
    var = variante(CAMARA_APROBADA)
    assert CAMARA_APROBADA, 'falta la aprobación de la cámara (CAMARA_APROBADA)'
    s = v4['abrir'](v4['AMBIENTES'][0])
    ampliar_cuarto()
    prod = lib['cargar_producto']('oslo', str(ROOT / 'public/images/muebles/vitelli-63/acabados/soder.webp'))
    visibles = [o for o in prod if not o.hide_render]
    des = punto_desague(lavamanos_visible())
    colocar_camara(s, var, centro_producto(visibles) if var['tipo'] == 'PERSP_TILT' else des)
    encuadrar(s, visibles)
    c = s.camera
    enc = {
        'version': 5,
        'modo': 'propuesta paralela (no reemplaza a v4)',
        'source_resolution': list(AMB_RES),
        'camera_type': c.data.type,
        'camera_position': [round(v, 7) for v in c.location],
        'camera_rotation': [round(v, 9) for v in c.rotation_euler],
        'camera_note': f"Variante {CAMARA_APROBADA} aprobada: {var['nota']} yaw {var['yaw']}°, "
                       f"{var['elev']}° hacia abajo",
        **({'environment_ortho_scale': round(c.data.ortho_scale, 6)} if c.data.type == 'ORTHO'
           else {'environment_lens_mm': round(c.data.lens, 6)}),
        'environment_shift': [round(c.data.shift_x, 6), round(c.data.shift_y, 6)],
        **encuadre_producto(s, visibles),
        'desague_visible_fraccion': round(visibilidad_desague(s, des), 3),
        'verticalidad_esquina_px': round(verticalidad_px(s), 3),
        'base_scene': v4['BASE_BLEND'].name,
        'set_oculto_a_camara': 'Techo y pared lateral izquierda (siguen dando luz y sombra)',
        'lights': 'Sol y cielo del piloto sin cambios; apliques y LED solo de acento (apagados en capas de producto)',
    }
    (OUT / 'encuadre-v5.json').write_text(json.dumps(enc, indent=2, ensure_ascii=False), encoding='utf-8')
    print('ENCUADRE_V5', json.dumps(enc, ensure_ascii=False), flush=True)
    return enc


def rasgos_ambiente(s, amb):
    """Rasgos proyectados (los mismos de v4) con la cámara v5, en rasgos-v5.json. Marca cuáles quedan
    en cuadro: con la vista ISO parte del cuarto (esquina derecha, ventana) puede quedar fuera."""
    temp = OUT / 'rasgos-v4.json'  # la función v4 escribe con ese nombre literal dentro de OUT (= v5)
    previo = temp.read_text() if temp.exists() else None
    f = v4['rasgos_ambiente'](s, amb)
    if previo is None:
        temp.unlink()
    else:
        temp.write_text(previo)
    W, H = AMB_RES
    if amb == 'moderno':  # objetos del Moderno que v4 también medía (la repisa queda fuera de cuadro)
        for nombre, prefijos in (('espejo', ['Espejo']), ('apliques', ['Aplique-']),
                                 ('planta', ['Maceta', 'Hoja-', 'Tallo-']), ('repisa', ['Repisa', 'Libro-', 'Jarron'])):
            objs = [o for o in bpy.data.objects if o.type == 'MESH' and any(o.name.startswith(p) for p in prefijos)]
            x0, y0, x1, y1 = v4['bbox_px'](s, objs)
            f[nombre] = [max(0, x0), max(0, y0), min(W, x1), min(H, y1)]
        objs = [o for o in bpy.data.objects if o.get('ajuste') == 'toallero']
        if objs:
            x0, y0, x1, y1 = v4['bbox_px'](s, objs)
            f['toallero'] = [max(0, x0), max(0, y0), min(W, x1), min(H, y1)]

    def en_cuadro(v):
        """Caja: área visible > 0. Línea: fracción del segmento dentro del lienzo (0-1)."""
        if len(v) == 4 and not isinstance(v[0], list):
            return 1.0 if v[2] - v[0] > 4 and v[3] - v[1] > 4 else 0.0
        (xa, ya), (xb, yb) = v
        n = 200
        dentro = sum(0 <= xa + (xb - xa) * i / n <= W and 0 <= ya + (yb - ya) * i / n <= H for i in range(n + 1))
        return round(dentro / (n + 1), 3)
    f = {k: {'valor': v, 'en_cuadro': en_cuadro(v)} for k, v in f.items()}
    ruta = OUT / 'rasgos-v5.json'
    todos = json.loads(ruta.read_text()) if ruta.exists() else {}
    todos[amb] = f
    ruta.write_text(json.dumps(todos, indent=1))
    return f


def revision_ambiente(amb, muestras, pct):
    """Greybox v5 de un ambiente: vacío, sin juntas (referencia del validador) y con producto."""
    enc = leer_encuadre()
    s = abrir(amb, enc)
    s.cycles.samples = muestras
    s.render.film_transparent = False
    v4['acentos'](True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / f'greybox-{amb}.blend'))
    r = rasgos_ambiente(s, amb)
    s.render.resolution_percentage = pct
    s.render.filepath = str(OUT / f'greybox-{amb}-vacio.png')
    bpy.ops.render.render(write_still=True)
    juntas = [o for o in bpy.data.objects if o.name.startswith('Junta')]
    for o in juntas:
        o.hide_render = True
    s.render.filepath = str(OUT / f'greybox-{amb}-sin-juntas.png')
    bpy.ops.render.render(write_still=True)
    for o in juntas:
        o.hide_render = False
    lib['cargar_producto']('oslo', str(ROOT / 'public/images/muebles/vitelli-63/acabados/soder.webp'))
    s.render.filepath = str(OUT / f'greybox-{amb}-con-producto.png')
    bpy.ops.render.render(write_still=True)
    print('REVISION_AMBIENTE_V5', amb, json.dumps({k: v['en_cuadro'] for k, v in r.items()}), flush=True)


# ---- Capa de ajustes (decoración agregada sobre la placa aprobada sin regenerarla) -----------------
def capa_ajustes(amb, muestras=256):
    """Renderiza SOLO la decoración agregada (ajuste=*) con la luz del greybox: color (resto del cuarto
    como holdout: tapa y rebota pero no sale) y su sombra sobre pared/piso (con y sin el ajuste, para
    restar las sombras que ya trae la placa). La compone aplicar-ajustes-placa-v5.py."""
    s = abrir(amb)
    v4['acentos'](True)
    s.render.film_transparent = True
    s.render.image_settings.color_mode = 'RGBA'
    s.cycles.samples = muestras
    dst = OUT / 'ajustes'
    dst.mkdir(exist_ok=True)
    mallas = [o for o in bpy.data.objects if o.type == 'MESH' and not o.hide_render]
    ajuste = [o for o in mallas if o.get('ajuste')]
    assert ajuste, f'{amb} no tiene ajustes que agregar'
    for o in mallas:
        o.is_holdout = o not in ajuste
    s.render.filepath = str(dst / f'{amb}-color.png')
    bpy.ops.render.render(write_still=True)
    # Sombra: pared y piso como shadow catcher; el resto no se ve (pero el ajuste sí proyecta).
    for o in mallas:
        o.is_holdout = False
        cuarto = v4['es_cuarto'](o)
        o.is_shadow_catcher = cuarto
        o.visible_camera = cuarto
        if not cuarto and o not in ajuste:
            o.visible_shadow = False
    s.cycles.max_bounces = 0
    s.render.filepath = str(dst / f'{amb}-sombra-con.png')
    bpy.ops.render.render(write_still=True)
    for o in ajuste:
        o.hide_render = True
    s.render.filepath = str(dst / f'{amb}-sombra-sin.png')
    bpy.ops.render.render(write_still=True)
    print('CAPA_AJUSTES_V5', amb, [o.name for o in ajuste], flush=True)


# ---- Máscaras por objeto (indicador de sombras y brillos) ---------------------------------------
GRUPOS_MASCARA = {
    'planta': ['Maceta', 'Hoja-', 'Tallo-'], 'toallero': ['Toallero-', 'Toalla-'],
    'repisa': ['Repisa', 'Libro-', 'Jarron', 'Rama-', 'Cuenco'], 'apliques': ['Aplique-'],
    'espejo': ['Espejo', 'LED-'], 'ventana': ['Ventana-'],
}


def mascaras(amb):
    """Una máscara (alfa) por grupo de objetos con la cámara del ambiente, con la oclusión real: los
    demás objetos son holdout. La usa validar-sombras-brillos-v5.py."""
    s = abrir(amb)
    s.render.film_transparent = True
    s.render.image_settings.color_mode = 'RGBA'
    s.cycles.samples = 4
    s.cycles.max_bounces = 0
    dst = OUT / 'mascaras'
    dst.mkdir(exist_ok=True)
    mallas = [o for o in bpy.data.objects if o.type == 'MESH' and not o.hide_render]
    for grupo, prefijos in GRUPOS_MASCARA.items():
        dentro = [o for o in mallas if any(o.name.startswith(p) for p in prefijos)]
        if not dentro:
            continue
        for o in mallas:
            o.is_holdout = o not in dentro
        s.render.filepath = str(dst / f'{amb}-{grupo}.png')
        bpy.ops.render.render(write_still=True)
    print('MASCARAS_V5', amb, flush=True)


if __name__ == '__main__' and '--' in sys.argv:
    a = sys.argv[sys.argv.index('--') + 1:]
    if a and a[0] == 'encuadre':
        fijar_encuadre()
    if a and a[0] == 'revision-ambiente':
        m = int(a[a.index('--muestras') + 1]) if '--muestras' in a else 128
        p = int(a[a.index('--pct') + 1]) if '--pct' in a else 100
        revision_ambiente(a[1], m, p)
    if a and a[0] == 'capa-ajustes':
        capa_ajustes(a[1], int(a[a.index('--muestras') + 1]) if '--muestras' in a else 256)
    if a and a[0] == 'mascaras':
        mascaras(a[1])
    if a and a[0] == 'variantes':
        m = int(a[a.index('--muestras') + 1]) if '--muestras' in a else 32
        p = int(a[a.index('--pct') + 1]) if '--pct' in a else 50
        amb = a[a.index('--ambiente') + 1] if '--ambiente' in a else v4['AMBIENTES'][0]
        variantes(m, p, amb)
