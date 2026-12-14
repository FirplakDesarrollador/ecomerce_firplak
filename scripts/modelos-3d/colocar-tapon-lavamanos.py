"""Coloca el "Tapon lavamanos v2" en un lavamanos SIN pasar por Fusion (2026-12-14, Oslo 63x48).

El Oslo 63x48 es la referencia de la unión del tapón ("Lavamanos Oslo 63x48 ens"), pero su `-tapon.stl` nunca
se exportó (validacion-fusion.json) y en la Opción F el desagüe salía como un hueco gris. El tapón es la misma
pieza en todos los lavamanos, así que se copia el de una plantilla exportada desde Fusion con el mismo eje arriba
y se traslada al desagüe del lavamanos destino con la regla de asiento de lavamanos-tapon-ensambles:
la base de la pestaña baja por el eje del desagüe hasta tocar el lavamanos en el anillo r = 31,4 mm.

  python scripts/modelos-3d/colocar-tapon-lavamanos.py validar      # plantilla contra sí misma (KPI <= 0,5 mm)
  python scripts/modelos-3d/colocar-tapon-lavamanos.py oslo-63x48   # escribe lavamanos-con-tapon/oslo-63x48-tapon.stl

Desagüe = el agujero pasante encerrado más bajo de la poceta: rayos verticales que no tocan ninguna cara,
rodeados por superficie en un anillo de 45 mm. Solo eje arriba Y (bari, oslo-63x48).
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
M3D = ROOT / 'assets-fuente/banos-ia/modelos-3d'
VALIDACION = M3D / 'lavamanos-con-tapon/validacion-fusion.json'
PLANTILLA = 'bari-63x48'          # exportado de Fusion, eje arriba +Y como oslo-63x48
R_ASIENTO = 31.4                  # mm, radio de contacto de la pestaña con el avellanado
UP = 1                            # índice del eje arriba (Y)
H = [0, 2]                        # ejes horizontales (X, Z)


def leer_stl(p):
    b = Path(p).read_bytes()
    n = int(np.frombuffer(b, '<u4', 1, 80)[0])
    assert len(b) == 84 + 50 * n, f'{p}: no es STL binario'
    rec = np.frombuffer(b, np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')]), n, 84)
    return rec['v'].astype(np.float64)


def escribir_stl(p, tri, cabecera=b'colocar-tapon-lavamanos.py'):
    rec = np.zeros(len(tri), np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')]))
    nn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-12)
    rec['n'], rec['v'] = nn, tri
    Path(p).write_bytes(cabecera.ljust(80, b' ')[:80] + np.uint32(len(tri)).tobytes() + rec.tobytes())


class Alturas:
    """Altura máxima (eje arriba) de la malla bajo puntos (x, z): rayos verticales vectorizados."""

    def __init__(self, tri):
        self.a, self.b, self.c = tri[:, 0], tri[:, 1], tri[:, 2]
        h = tri[:, :, H]
        self.lo, self.hi = h.min(1), h.max(1)

    def __call__(self, pts):
        out = np.full(len(pts), np.nan)
        for i, (x, z) in enumerate(pts):
            m = (self.lo[:, 0] <= x) & (self.hi[:, 0] >= x) & (self.lo[:, 1] <= z) & (self.hi[:, 1] >= z)
            if not m.any():
                continue
            a, b, c = self.a[m], self.b[m], self.c[m]
            ax, az, bx, bz, cx, cz = a[:, 0], a[:, 2], b[:, 0], b[:, 2], c[:, 0], c[:, 2]
            den = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz)
            ok = np.abs(den) > 1e-12
            den = np.where(ok, den, 1.0)
            l1 = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / den
            l2 = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / den
            l3 = 1 - l1 - l2
            dentro = ok & (l1 >= -1e-9) & (l2 >= -1e-9) & (l3 >= -1e-9)
            if dentro.any():
                out[i] = (l1 * a[:, UP] + l2 * b[:, UP] + l3 * c[:, UP])[dentro].max()
        return out


def anillo(cx, cz, r, n=32):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.c_[cx + r * np.cos(t), cz + r * np.sin(t)]


def desague(tri):
    """Centro (x, z) del agujero pasante encerrado más bajo y altura del asiento a r = R_ASIENTO."""
    alt = Alturas(tri)
    h = tri[:, :, H].reshape(-1, 2)
    (x0, z0), (x1, z1) = h.min(0), h.max(0)
    gx, gz = np.meshgrid(np.arange(x0, x1, 4.0), np.arange(z0, z1, 4.0))
    pts = np.c_[gx.ravel(), gz.ravel()]
    agujeros = []
    for cx, cz in pts[np.isnan(alt(pts))]:
        r45 = alt(anillo(cx, cz, 45.0, 16))
        if not np.isnan(r45).any():
            agujeros.append((cx, cz, float(r45.mean())))
    assert agujeros, 'sin agujeros encerrados'
    agujeros.sort(key=lambda t: t[2])                       # el más bajo: poceta, no la cubierta
    base = np.array(agujeros[0][:2])
    cl = np.array([a[:2] for a in agujeros if np.hypot(*(np.array(a[:2]) - base)) < 40])
    cx, cz = cl.mean(0)
    for paso in (0.5, 0.25):                                 # refinamiento: centroide del vacío
        gx, gz = np.meshgrid(np.arange(cx - 30, cx + 30, paso), np.arange(cz - 30, cz + 30, paso))
        p = np.c_[gx.ravel(), gz.ravel()]
        p = p[np.hypot(p[:, 0] - cx, p[:, 1] - cz) < 30]
        vacio = p[np.isnan(alt(p))]
        cx, cz = vacio.mean(0)
    radio_hueco = float(np.sqrt(len(vacio) * paso * paso / np.pi))
    asiento = alt(anillo(cx, cz, R_ASIENTO, 64))
    assert not np.isnan(asiento).any(), 'el anillo de asiento cae en el vacío'
    return {'centro_xz_mm': [round(float(cx), 3), round(float(cz), 3)], 'radio_hueco_mm': round(radio_hueco, 2),
            'asiento_y_mm': round(float(asiento.max()), 3),
            'asiento_rango_mm': round(float(asiento.max() - asiento.min()), 3)}


def parche(destino, r_parche=36.0, r_ajuste=48.0, sobre=0.1, n_ang=96):
    """Disco de cerámica que tapa el agujero real y su avellanado cuando el tapón se corre a la vista
    (render-capas-v5.py, DESAGUE_VISIBLE_DY_M). Continúa el embudo del fondo: por cada ángulo, la altura del
    fondo entre r_parche y r_ajuste se ajusta a una recta y se prolonga hacia el centro, `sobre` mm encima."""
    lav = leer_stl(M3D / f'lavamanos/{destino}.stl')
    d = desague(lav)
    cx, cz = d['centro_xz_mm']
    alt = Alturas(lav)
    t = np.linspace(0, 2 * np.pi, n_ang, endpoint=False)
    rs = np.linspace(r_parche, r_ajuste, 7)
    pend, base, resid = np.zeros(n_ang), np.zeros(n_ang), []
    for i, ti in enumerate(t):
        y = alt(np.c_[cx + rs * np.cos(ti), cz + rs * np.sin(ti)])
        assert not np.isnan(y).any(), ('fondo incompleto', ti)
        p = np.polyfit(rs - r_parche, y, 1)
        pend[i], base[i] = p
        resid.append(float(np.abs(np.polyval(p, rs - r_parche) - y).max()))
    radios = np.linspace(0, r_parche, 37)[1:]
    # vértices: centro + anillos (r, θ); altura = recta prolongada del fondo
    centro_y = float(np.mean(base + pend * (0 - r_parche))) + sobre
    V = [np.array([cx, centro_y, cz])]
    for r in radios:
        y = base + pend * (r - r_parche) + sobre
        V += [np.array([cx + r * np.cos(a), yy, cz + r * np.sin(a)]) for a, yy in zip(t, y)]
    V = np.array(V)
    idx = lambda k, j: 1 + k * n_ang + (j % n_ang)
    F = [(0, idx(0, j + 1), idx(0, j)) for j in range(n_ang)]
    for k in range(len(radios) - 1):
        for j in range(n_ang):
            F += [(idx(k, j), idx(k, j + 1), idx(k + 1, j + 1)), (idx(k, j), idx(k + 1, j + 1), idx(k + 1, j))]
    tri = V[np.array(F)]
    nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    tri = np.where((nrm[:, 1] < 0)[:, None, None], tri[:, [0, 2, 1]], tri)    # normales hacia arriba (+Y)
    salida = M3D / f'lavamanos-con-tapon/{destino}-parche-desague.stl'
    escribir_stl(salida, tri, b'parche del desague (colocar-tapon-lavamanos.py)')
    val = json.loads(VALIDACION.read_text(encoding='utf-8'))
    val[salida.name] = {
        'sha256': hashlib.sha256(salida.read_bytes()).hexdigest(), 'triangulos': int(len(tri)),
        'fuente': f'Generado: tapa el agujero y el avellanado de lavamanos/{destino}.stl cuando el tapón se corre '
                  'a la vista en la Opción F (render-capas-v5.py, DESAGUE_VISIBLE_DY_M). No es una pieza del producto.',
        'centro_xz_mm': [cx, cz], 'radio_mm': r_parche, 'sobre_fondo_mm': sobre,
        'pendiente_fondo_grados': [round(float(np.degrees(np.arctan(-pend.max()))), 2),
                                   round(float(np.degrees(np.arctan(-pend.min()))), 2)],
        'residuo_recta_mm_max': round(max(resid), 3), 'eje_arriba': [0.0, 1.0, 0.0], 'unidades': 'mm'}
    VALIDACION.write_text(json.dumps(val, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(json.dumps({'salida': salida.relative_to(ROOT).as_posix(), **val[salida.name]}, ensure_ascii=False, indent=1))


def main():
    if len(sys.argv) > 2 and sys.argv[1] == 'parche':
        return parche(sys.argv[2])
    val = json.loads(VALIDACION.read_text(encoding='utf-8'))
    ref = val[f'{PLANTILLA}-tapon.stl']
    assert ref['eje_arriba'] == [0.0, 1.0, 0.0]
    tapon = leer_stl(M3D / f'lavamanos-con-tapon/{PLANTILLA}-tapon.stl')
    base_ref = np.array(ref['base_pestana_mm'])
    destino = sys.argv[1] if len(sys.argv) > 1 else 'validar'

    if destino == 'validar':
        d = desague(leer_stl(M3D / f'lavamanos/{PLANTILLA}.stl'))
        err = np.array([d['centro_xz_mm'][0], d['asiento_y_mm'], d['centro_xz_mm'][1]]) - base_ref
        print(json.dumps({'plantilla': PLANTILLA, 'medido': d, 'fusion_base_pestana_mm': ref['base_pestana_mm'],
                          'error_xyz_mm': np.round(err, 3).tolist(), 'kpi_ok': bool(np.abs(err).max() <= 0.5)},
                         ensure_ascii=False, indent=1))
        return

    d = desague(leer_stl(M3D / f'lavamanos/{destino}.stl'))
    nueva = np.array([d['centro_xz_mm'][0], d['asiento_y_mm'], d['centro_xz_mm'][1]])
    salida = M3D / f'lavamanos-con-tapon/{destino}-tapon.stl'
    escribir_stl(salida, tapon + (nueva - base_ref))
    sha = hashlib.sha256(salida.read_bytes()).hexdigest()
    val[f'{destino}-tapon.stl'] = {
        'sha256': sha, 'triangulos': int(len(tapon)),
        'fuente_fusion': f'Sin Fusion: {PLANTILLA}-tapon.stl (Tapon lavamanos v2) trasladado con '
                         'scripts/modelos-3d/colocar-tapon-lavamanos.py; referencia "Lavamanos Oslo 63x48 ens"',
        'base_pestana_mm': [round(float(v), 3) for v in nueva], 'eje_arriba': [0.0, 1.0, 0.0], 'unidades': 'mm',
        'exportado': '2026-12-14 STL binario (traslación de la plantilla)', 'desague_medido': d}
    VALIDACION.write_text(json.dumps(val, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(json.dumps({'salida': salida.relative_to(ROOT).as_posix(), **val[f'{destino}-tapon.stl']},
                     ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
