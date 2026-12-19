"""Render de PRUEBA: Básico elevado 48x38 Soder + ECO 48x38 (con tapón) en la escena v4, sin tocar el repo.

Ejecuta render-capas-v4.py SIN editarlo (patrón de render-capas-v5.py) con un catálogo ampliado en memoria
y salida en la carpeta de pruebas. Uso:
  blender -b -P render-prueba-eco.py -- escena --forzar --solo basico-elevado-48x38-eco
  blender -b -P render-prueba-eco.py -- sombras --forzar --solo moderno:basico-elevado-48x38
  blender -b -P render-prueba-eco.py -- sombras --forzar --solo moderno:vacio
"""
import copy
import json
import os
from pathlib import Path

ROOT = Path(r'C:/Users/Rik/OneDrive/Escritorio/ecomerce_firplak')
PRUEBA = Path(os.environ.get('PRUEBA_OUT', r'C:/Users/Rik/AppData/Local/Temp/claude/s/262422930828/scratchpad/prueba-eco-veta-ph'))
PRUEBA.mkdir(parents=True, exist_ok=True)
MBL = 'assets-fuente/banos-ia/modelos-3d/muebles/basico-elevado-48x38'
CARCASA = str(PRUEBA / 'carcasa-basico-48x38.stl')  # piezas del grupo acabado, sin manija (generado aparte)
TAPON = 'assets-fuente/banos-ia/modelos-3d/lavamanos-con-tapon/eco-48x38-tapon.stl'
MANIJA = f'{MBL}/manija-curva-fpk.stl'

_cat = json.loads((ROOT / 'scripts/mix-match/catalogo-mix-match.json').read_text(encoding='utf-8'))
CAT = copy.deepcopy(_cat)
CAT['muebles'].append({'id': 'basico-elevado-48x38', 'nombre': 'Básico elevado', 'descripcion': 'Elevado · una puerta',
                       'medida': '48x38', 'fuente': {'tipo': 'stl', 'archivo': CARCASA, 'arriba': 'Z'},
                       'grupo_corte': 'tapa-48', 'acabados': ['soder'], 'estados': ['cerrado']})
CAT['lavamanos'].append({'id': 'eco', 'nombre': 'Eco', 'forma': 'Poceta ovalada',
                         'fuente': {'tipo': 'stl', 'archivo': 'assets-fuente/banos-ia/modelos-3d/lavamanos/eco-48x38.stl', 'arriba': 'Y'}})
CAT['publicacion']['casos_contorno'] = [['basico-elevado-48x38', 'eco']]

_src4 = ROOT / 'scripts/modelos-3d/render-capas-v4.py'
codigo = _src4.read_text(encoding='utf-8-sig')
SUST = [
    ("CATALOGO = json.loads((ROOT / 'scripts/mix-match/catalogo-mix-match.json').read_text(encoding='utf-8'))",
     "CATALOGO = CAT_PRUEBA"),
    ("OUT = V4 / 'capas' / ('prueba' if prueba else '')", "OUT = PRUEBA_OUT"),
    ("HUELLAS = V4 / 'capas' / 'huellas.json'", "HUELLAS = PRUEBA_OUT / 'huellas.json'"),
    ("pref.compute_device_type = 'HIP'", "pref.compute_device_type = 'OPTIX'"),
    # Manija: mismo desplazamiento que la carcasa, material metálico.
    ("""        bpy.context.view_layer.update()
        return objs
    raise ValueError""", """        man = importar_stl({'archivo': MANIJA_PRUEBA, 'arriba': 'Z'}, suavizar=False)
        metal = lib['principled']('ManijaSatinado', (0.62, 0.62, 0.62), 0.3)
        metal.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = 1.0
        for o in man:
            o.location += delta
            o.data.materials.clear()
            o.data.materials.append(metal)
        bpy.context.view_layer.update()
        print('MUEBLE_DELTA_M', [round(float(d), 5) for d in delta], flush=True)
        return objs + man
    raise ValueError"""),
    # Tapón: misma traslación que el lavamanos, material de la grifería.
    ("""        glb = cargar_glb()
        lavamanos_stl(glb, lid)
""", """        glb = cargar_glb()
        _stl, _info = lavamanos_stl(glb, lid)
        print('LAVAMANOS_INFO', json.dumps(_info), flush=True)
        _tap = importar_stl({'archivo': TAPON_PRUEBA, 'arriba': 'Y'})
        _mat = next(o for o in glb if o.name.startswith('Grifo_') and not o.hide_render).active_material
        for o in _tap:
            o.location += Vector(_info['traslacion_m'])
            o.data.materials.clear()
            o.data.materials.append(_mat)
        bpy.context.view_layer.update()
"""),
    # El camino 'stl' de v4 no estaba probado: en la fase escena la carcasa de corte se oculta ANTES de
    # leer su plano de contacto. Se marca la carcasa visible antes de ocultarla.
    ("""            for o in glb:
                if kind(o) == 'mueble':
                    o.hide_render = True
            importar_mueble(mid, acabado, glb)""", """            for o in glb:
                if kind(o) == 'mueble':
                    o['_corte_visible'] = not o.hide_render
                    o.hide_render = True
            importar_mueble(mid, acabado, glb)"""),
    # UV físicas en metros: el importador STL deja la escala en el objeto (vértices en mm), así que la
    # textura de 0,7 m se repetía cada 0,7 mm y el acabado salía liso. Se aplica la escala antes de las UV.
    ("""        objs = importar_stl(m['fuente'], suavizar=False)
        pts = vertices(objs)""", """        objs = []
        for _pieza, _veta in VETAS_PRUEBA.items():
            _nuevos = importar_stl({'archivo': f'{MBL_PRUEBA}/{_pieza}', 'arriba': 'Z'}, suavizar=False)
            for _o in _nuevos:
                _o['veta'] = _veta
                _o.name = 'Basico_' + _pieza.split('-basico')[0]
            objs += _nuevos
        for o in objs:
            print('ESCALA_OBJ', o.name, tuple(round(v, 6) for v in o.scale), flush=True)
            if tuple(o.scale) != (1.0, 1.0, 1.0):
                from mathutils import Matrix as _M
                o.data.transform(_M.Diagonal((*o.scale, 1.0)))
                o.scale = (1.0, 1.0, 1.0)
        bpy.context.view_layer.update()
        pts = vertices(objs)"""),
    # Veta por pieza: la textura corre a lo largo de U; u = coordenada sobre el eje de la veta (en metros).
    ("""            o.data.materials.append(material)
            uv_planas(o.data)""", """            o.data.materials.append(material)
            uv_veta(o.data, o['veta'])"""),
    ("def importar_obj(m, textura, acabado=None):", """def uv_veta(mesh, veta):
    g = {'x': 0, 'z': 2}[veta]
    uv = mesh.uv_layers.get('UVMap') or mesh.uv_layers.new(name='UVMap')
    for polygon in mesh.polygons:
        axis = max(range(3), key=lambda i: abs(polygon.normal[i]))
        plano = [i for i in range(3) if i != axis]
        for i in polygon.loop_indices:
            co = mesh.vertices[mesh.loops[i].vertex_index].co
            if g in plano:
                otro = plano[0] if plano[1] == g else plano[1]
                uv.data[i].uv = (co[g], co[otro])
            else:
                x, y, z = co
                uv.data[i].uv = ((-y if axis == 0 else x), (y if axis == 2 else z))


def importar_obj(m, textura, acabado=None):"""),
    ("corte = [o for o in (glb or cargar_glb()) if o.name.startswith('Carcasa_') and not o.hide_render]",
     "corte = [o for o in (glb or cargar_glb()) if o.name.startswith('Carcasa_') and (not o.hide_render or o.get('_corte_visible'))]"),
]
for viejo, nuevo in SUST:
    assert codigo.count(viejo) == 1, viejo[:70]
    codigo = codigo.replace(viejo, nuevo)

VETAS_PRUEBA = {
    'lat-izq-basico-48x38-elevado.stl': 'z', 'lat-der-basico-48x38-elevado.stl': 'z',
    'puerta-basico-48x38-elevado.stl': 'x', 'base-basico-48x38-elevado.stl': 'x',
    'ref-del-basico-48x38-elevado.stl': 'x', 'ref-trasero-basico-48x38-elevado.stl': 'x',
}
g = {'VETAS_PRUEBA': VETAS_PRUEBA, 'MBL_PRUEBA': MBL, '__file__': str(_src4), '__name__': '__main__', 'CAT_PRUEBA': CAT, 'PRUEBA_OUT': PRUEBA,
     'MANIJA_PRUEBA': MANIJA, 'TAPON_PRUEBA': TAPON}
exec(compile(codigo, str(_src4), 'exec'), g)
