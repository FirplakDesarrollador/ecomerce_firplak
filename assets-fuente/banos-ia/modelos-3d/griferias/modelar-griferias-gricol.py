"""Modela las griferias Gricol que vende firplak.com (Vivaldi baja y Voga baja) con las cotas de sus planos.
Marco: mm, Z arriba, Z=0 cubierta, eje de la perforacion en el origen, pico hacia -Y.
Cotas del plano: Vivaldi 183 alto, 130 de la espalda del cuerpo a la salida (107 desde el eje: asi cuadra con la
foto, y el 110 de la manija se mide igual), 110 altura de salida, 110 largo de manija. Ese plano no esta a escala.
Voga 170 alto, 155,75 eje-salida, 103,5 altura de salida, 122,5 cuerpo, 119,54 manija. Lo demas sale de escalar plano/foto.
"""
import bpy, bmesh, math
from mathutils import Vector, Matrix


def _obj(n, bm, bisel=0, seg=3):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(n); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(n, me); bpy.context.scene.collection.objects.link(o)
    if bisel:
        m = o.modifiers.new('b', 'BEVEL'); m.width = bisel; m.segments = seg; m.limit_method = 'ANGLE'; m.angle_limit = math.radians(40)
        m.harden_normals = False
    return o


def aplicar(o):
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    o.modifiers.clear(); o.data = me
    return o


def torno(n, perfil, seg=128):
    """perfil [(r, z)] cerrado contra el eje."""
    bm = bmesh.new(); an = []
    for r, z in perfil:
        an.append([bm.verts.new((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z)) for i in range(seg)])
    for a, b in zip(an, an[1:]):
        for i in range(seg):
            bm.faces.new((a[i], a[(i + 1) % seg], b[(i + 1) % seg], b[i]))
    bm.faces.new(an[0]); bm.faces.new(an[-1])
    return _obj(n, bm)


def redondeado(r, z0, z1, b, k=5):
    """cilindro r de z0 a z1 con canto redondeado b, como perfil de torno."""
    p = [(r - b + b * math.sin(a), z0 + b - b * math.cos(a)) for a in [math.pi / 2 * i / k for i in range(k + 1)]]
    q = [(r - b + b * math.cos(a), z1 - b + b * math.sin(a)) for a in [math.pi / 2 * i / k for i in range(k + 1)]]
    return p + q


def extruir(n, prof, ancho, bisel, seg=3):
    """prof [(f, z)] con f hacia el frente (-Y); ancho en X."""
    bm = bmesh.new()
    a = [bm.verts.new((-ancho / 2, -f, z)) for f, z in prof]; b = [bm.verts.new((ancho / 2, -f, z)) for f, z in prof]
    bm.faces.new(a); bm.faces.new(b)
    for i in range(len(prof)):
        j = (i + 1) % len(prof); bm.faces.new((a[i], a[j], b[j], b[i]))
    return _obj(n, bm, bisel, seg)


def booleana(o, h, op):
    m = o.modifiers.new('x', 'BOOLEAN'); m.object = h; m.operation = op; m.solver = 'EXACT'
    aplicar(o); bpy.data.objects.remove(h); return o


def arco(cx, cz, r, a0, a1, k):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / k)), cz + r * math.sin(math.radians(a0 + (a1 - a0) * i / k))) for i in range(k + 1)]


def vivaldi():
    R, RC, RB, H = 23.2, 24.3, 26.0, 183.0
    cuerpo = torno('viv_cuerpo', redondeado(RB, 0, 4.0, 1.2) + redondeado(R, 4.0, 148.0, .8))
    cuello = torno('viv_cuello', [(21, 146), (21, 154)])
    # tapa: base inclinada (mas baja al frente), como en el plano
    tapa = torno('viv_tapa', [(RC, 140)] + redondeado(RC, 140, H, 1.6)[6:])
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=200)
    c = _obj('corte', bm); c.matrix_world = Matrix.Translation((0, 0, 150.6)) @ Matrix.Rotation(math.radians(5), 4, 'X') @ Matrix.Translation((0, 0, -100))
    booleana(tapa, c, 'DIFFERENCE')
    # palanca: varilla con punta redondeada
    r = 5.0; L = 85.7
    pal = torno('viv_palanca', [(r, 0)] + [(r * math.cos(a), L - r + r * math.sin(a)) for a in [math.pi / 2 * i / 8 for i in range(8)]], 48)
    pal.matrix_world = Matrix.Translation((0, 0, H - 9.5)) @ Matrix.Rotation(math.pi / 2, 4, 'X')
    # pico: cilindro horizontal con punta cortada en diagonal; aireador sobre el corte
    rp, zc, tip, ang = 14.0, 120.0, 118.0, math.radians(23)
    pico = torno('viv_pico', [(rp, 0)] + redondeado(rp, 0, tip, .8)[6:], 96)
    pico.matrix_world = Matrix.Translation((0, 0, zc)) @ Matrix.Rotation(math.pi / 2, 4, 'X'); 
    n = Vector((0, -math.sin(ang), -math.cos(ang))); sal = Vector((0, -107, 110)); c0 = sal - n * 5.5
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=120)
    c = _obj('corte', bm); c.matrix_world = Matrix.Translation(c0) @ Vector((0, 0, 1)).rotation_difference(n).to_matrix().to_4x4() @ Matrix.Translation((0, 0, 60))
    booleana(pico, c, 'DIFFERENCE')
    M = Matrix.Translation(c0) @ Vector((0, 0, 1)).rotation_difference(n).to_matrix().to_4x4()
    a1 = torno('viv_aireador', [(11.2, -6)] + redondeado(11.2, -6, 5.5, .7)[6:] + [(9.2, 5.5), (9.2, 3)], 64); a1.matrix_world = M
    a2 = torno('viv_malla', [(9.3, 2), (9.3, 3.6)], 64); a2.matrix_world = M
    return [cuerpo, cuello, tapa, pal, pico, a1], [a2], []


def voga():
    A = 45.0
    prof = [(-21.9, 0), (-21.9, 122.5)] + arco(170.2, 114.9, 7.6, 90, -90, 14)
    prof += arco(47, 86.3, 21, 90, 180, 14)
    # cara frontal concava que abre hacia la base
    prof += [(26 + 7 * (t ** 2.2), 86.3 * (1 - t)) for t in [i / 16 for i in range(1, 17)]]
    cuerpo = extruir('vog_cuerpo', prof, A, 1.1); aplicar(cuerpo)
    cuello = torno('vog_cuello', [(18.5, 120), (18.5, 128), (17, 131), (17, 136)]); 
    # manija: bloque + palanca que sube hacia el frente
    m = [(-21.9, 131.5), (-21.9, 162.0), (97.4, 170.0), (97.6, 166.4), (52, 156.5)] + [(52 - 30 * (1 - (1 - t) ** 1.0) , 156.5 - 7.5 * t ** 2) for t in (.25, .5, .75)] + [(22.5, 146), (21.9, 128.5)]
    manija = extruir('vog_manija', m, A, 1.0); aplicar(manija)
    # rebaje de la cara inferior de la palanca (se ve en la foto)
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=(29, 44, 7), verts=bm.verts)
    c = _obj('corte', bm); c.matrix_world = Matrix.Translation((0, -53, 157.2)) @ Matrix.Rotation(math.radians(-10), 4, 'X')
    booleana(manija, c, 'DIFFERENCE')
    a1 = torno('vog_aireador', [(9.0, 103.5), (9.0, 108.5)], 64)
    a2 = torno('vog_malla', [(7.4, 103.4), (7.4, 104)], 64)
    for o in (a1, a2): o.location.y = -155.75
    ind = []
    for i, nm in enumerate(('rojo', 'azul')):
        bm = bmesh.new()
        ps = [(3.9 * math.cos(t), 3.9 * math.sin(t)) for t in [math.pi / 2 + (1 if i == 0 else -1) * math.pi * k / 24 for k in range(25)]]
        f = [bm.verts.new((x, -22.75, 139 + z)) for x, z in ps]; bm.faces.new(f)
        ind.append(_obj('vog_' + nm, bm))
    return [cuerpo, cuello, manija], [a1, a2], ind


MODELOS = {'vivaldi-baja': vivaldi, 'voga-baja': voga}
