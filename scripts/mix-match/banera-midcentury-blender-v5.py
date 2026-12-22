"""Bañera y columna de ducha del Mid-century (Opción F), renderizadas en el greybox v5 con su cámara, sol y cielo.

La IA dibuja la bañera con otra perspectiva que la del cuarto, así que la bañera se modela aquí con la geometría real:
a lo largo de la pared derecha (x 0,80-1,60 m, y -1,70-0 m, 55 cm de alto), faldón de terrazo (muestra rectificada del
zócalo IA) y cuerpo de acrílico blanco; columna de ducha negra mate en la pared del fondo.

  blender -b greybox-moderno.blend --python scripts/mix-match/banera-midcentury-blender-v5.py -- <carpeta-salida> [muestras]
         [--faldon-liso]

--faldon-liso (2026-12-22, versión azul del moodboard): faldón blanco brillante sin textura; el enchapado de piezas
cápsula con lechada roja se coloca después en 2D con la misma cámara (capsula-moodboard-v5.py), así la luz del
render queda limpia.

Salidas (1800x1350 = lienzo + franja de piso, cámara Blender; banera-midcentury-v5.py las lleva a la placa):
  objeto.png   bañera y ducha, RGBA
  sombra-con.png paredes y piso con la bañera haciendo sombra
  sombra-sin.png paredes y piso sin la bañera (sombra = con / sin)
"""
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
OUT = Path(args[0])
MUESTRAS = int(args[1]) if len(args) > 1 and args[1].isdigit() else 96
FALDON_LISO = '--faldon-liso' in args
TERRAZO = Path(__file__).resolve().parents[2] / 'assets-fuente/generativo-63x48/ambientes-v5/generados/midcentury/banera/terrazo-muestra.png'
PISO_Z, BORDE_Z = -0.29, 0.26
X0, X1, Y0, Y1 = 0.80, 1.60, -1.70, 0.0

sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.samples = MUESTRAS
sc.cycles.use_denoising = True
# 1800x1350: las 1200 filas de arriba son el lienzo y las 150 de abajo la franja de piso de los muebles a piso
# (el desplazamiento de la cámara se mide en el lado mayor: bajar 75 px de 1800 deja intacto lo de arriba).
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1800, 1350, 100
sc.camera.data.shift_y -= 75 / 1800
sc.render.film_transparent = True
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGBA'
sc.render.image_settings.color_depth = '16'
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for t in ('OPTIX', 'CUDA', 'HIP', 'ONEAPI', 'METAL'):
        try:
            prefs.compute_device_type = t
            prefs.get_devices()
            if any(d.type == t for d in prefs.devices):
                for d in prefs.devices:
                    d.use = True
                sc.cycles.device = 'GPU'
                break
        except Exception:
            pass
except Exception:
    pass

# Fuera: luces de acento (las capas de producto van solo con sol y cielo) y la decoración del Moderno.
for o in bpy.data.objects:
    if o.type == 'LIGHT' and o.name != 'Sol':
        o.hide_render = True
    if o.name.startswith(('Hoja-', 'Tallo-', 'Rama-', 'Maceta', 'Repisa', 'Libro', 'Vela', 'Jarron', 'Aplique', 'Toall',
                          'Espejo', 'LED', 'Cuenco', 'Junta')):
        o.hide_render = True


def material(nombre, base, rugosidad, metal=0.0, imagen=None):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*base, 1)
    b.inputs['Roughness'].default_value = rugosidad
    b.inputs['Metallic'].default_value = metal
    if imagen:
        t = m.node_tree.nodes.new('ShaderNodeTexImage')
        t.image = bpy.data.images.load(str(imagen))
        t.extension = 'MIRROR'
        m.node_tree.links.new(t.outputs['Color'], b.inputs['Base Color'])
    return m


acrilico = material('Acrilico', (0.86, 0.86, 0.85), 0.07)
acrilico.node_tree.nodes['Principled BSDF'].inputs['Coat Weight'].default_value = 0.6
terrazo = (material('FaldonLiso', (0.80, 0.80, 0.79), 0.18) if FALDON_LISO
           else material('TerrazoBanera', (1, 1, 1), 0.35, imagen=TERRAZO))
negro = material('NegroMate', (0.018, 0.018, 0.018), 0.42, metal=0.6)


def caja(nombre, a, b):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.active_object
    o.name = nombre
    o.scale = [(b[i] - a[i]) for i in range(3)]
    o.location = [(a[i] + b[i]) / 2 for i in range(3)]
    bpy.ops.object.transform_apply(scale=True, location=True)
    return o


# ---- bañera: caja menos cuenco redondeado ----
banera = caja('Banera', (X0, Y0, PISO_Z), (X1 - 0.002, Y1 - 0.002, BORDE_Z))
cuenco = caja('Cuenco-corte', (X0 + 0.075, Y0 + 0.08, BORDE_Z - 0.40), (X1 - 0.075, Y1 - 0.075, BORDE_Z + 0.2))
bv = cuenco.modifiers.new('bisel', 'BEVEL')
bv.width, bv.segments = 0.12, 10
bpy.context.view_layer.objects.active = cuenco
bpy.ops.object.modifier_apply(modifier='bisel')
bo = banera.modifiers.new('cuenco', 'BOOLEAN')
bo.operation, bo.object, bo.solver = 'DIFFERENCE', cuenco, 'EXACT'
bpy.context.view_layer.objects.active = banera
bpy.ops.object.modifier_apply(modifier='cuenco')
bpy.data.objects.remove(cuenco)
bv = banera.modifiers.new('canto', 'BEVEL')
bv.width, bv.segments, bv.limit_method, bv.angle_limit = 0.008, 3, 'ANGLE', math.radians(40)
bpy.ops.object.modifier_apply(modifier='canto')
banera.data.materials.clear()
banera.data.materials.append(acrilico)
banera.data.materials.append(terrazo)
bm = bmesh.new()
bm.from_mesh(banera.data)
uv = bm.loops.layers.uv.active or bm.loops.layers.uv.new('UVMap')
for f in bm.faces:
    c, n = f.calc_center_median(), f.normal
    lado = abs(n.z) < 0.3 and (c.x < X0 + 0.01 or c.y < Y0 + 0.01) and c.z < BORDE_Z - 0.01
    f.material_index = 1 if lado else 0
    for l in f.loops:
        p = l.vert.co
        l[uv].uv = ((p.y if abs(n.x) > abs(n.y) else p.x) / 1.2, (p.z - PISO_Z) / 0.39)
bm.to_mesh(banera.data)
bm.free()
for p in banera.data.polygons:
    p.use_smooth = True


# ---- columna de ducha (pared del fondo) ----
def cilindro(nombre, a, b, r, mat=negro):
    a, b = Vector(a), Vector(b)
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=r, depth=(b - a).length, location=(a + b) / 2)
    o = bpy.context.active_object
    o.name = nombre
    o.rotation_mode = 'QUATERNION'
    o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference((b - a).normalized())
    o.data.materials.append(mat)
    for p in o.data.polygons:
        p.use_smooth = True
    return o


XD, YD = 1.20, -0.065
cilindro('Ducha-tubo', (XD, YD, 0.62), (XD, YD, 1.74), 0.012)
cilindro('Ducha-brazo', (XD, YD, 1.74), (XD, -0.42, 1.74), 0.010)
cilindro('Ducha-codo', (XD, YD, 1.725), (XD, YD, 1.755), 0.014)
cilindro('Ducha-flor', (XD, -0.42, 1.705), (XD, -0.42, 1.72), 0.125)
cilindro('Ducha-flor-cuello', (XD, -0.42, 1.72), (XD, -0.42, 1.745), 0.02)
cilindro('Ducha-termostato', (XD - 0.17, YD, 0.60), (XD + 0.17, YD, 0.60), 0.026)
for s in (-1, 1):
    cilindro(f'Ducha-perilla{s}', (XD + s * 0.17, YD, 0.60), (XD + s * 0.20, YD, 0.60), 0.030)
    cilindro(f'Ducha-toma{s}', (XD + s * 0.15, 0, 0.60), (XD + s * 0.15, YD, 0.60), 0.012)
cilindro('Ducha-soporte', (XD, 0, 1.45), (XD, YD, 1.45), 0.010)
cilindro('Ducha-deslizador', (XD, YD, 1.18), (XD, YD, 1.24), 0.020)
mano_a, mano_b = Vector((XD, YD - 0.035, 1.12)), Vector((XD, YD - 0.075, 1.33))
cilindro('Ducha-mango', mano_a, mano_b, 0.013)
cilindro('Ducha-mano', mano_b, mano_b + (mano_b - mano_a).normalized() * 0.025, 0.045)
cu = bpy.data.curves.new('Manguera', 'CURVE')
cu.dimensions, cu.bevel_depth, cu.bevel_resolution = '3D', 0.007, 4
sp = cu.splines.new('BEZIER')
pts = [(XD, YD, 0.575), (XD + 0.03, -0.16, 0.36), (XD + 0.02, -0.14, 0.62), (XD, YD - 0.03, 1.11)]
sp.bezier_points.add(len(pts) - 1)
for bp, p in zip(sp.bezier_points, pts):
    bp.co = p
    bp.handle_left_type = bp.handle_right_type = 'AUTO'
mg = bpy.data.objects.new('Ducha-manguera', cu)
sc.collection.objects.link(mg)
cu.materials.append(negro)
NUEVOS = [o for o in bpy.data.objects if o.name.startswith(('Banera', 'Ducha'))]
CAPTORES = [o for o in bpy.data.objects if o.name in ('Fondo-der', 'Fondo-izq', 'Fondo-alto', 'Fondo-bajo', 'Lateral1', 'Piso')]

OUT.mkdir(parents=True, exist_ok=True)
for o in bpy.data.objects:
    if o.type == 'MESH' or o.type == 'CURVE':
        o.visible_camera = o in NUEVOS
sc.render.filepath = str(OUT / 'objeto.png')
bpy.ops.render.render(write_still=True)

for o in bpy.data.objects:
    if o.type in ('MESH', 'CURVE'):
        o.visible_camera = o in CAPTORES
sc.render.film_transparent = False
sc.render.filepath = str(OUT / 'sombra-con.png')
bpy.ops.render.render(write_still=True)
for o in NUEVOS:
    o.hide_render = True
sc.render.filepath = str(OUT / 'sombra-sin.png')
bpy.ops.render.render(write_still=True)
print('LISTO', OUT)
