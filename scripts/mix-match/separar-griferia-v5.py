"""Separa la grifería de las capas de lavamanos YA publicadas de la Opción F (escena v5), sin IA (0 créditos).

Flujo 87890707, rama "Grifería en capa propia", acción "Separar la grifería en capa propia (migración única)".

  1. Render auxiliar (mismo anclaje y asiento del grifo que la capa publicada):
       blender -b -P scripts/modelos-3d/render-capas-v5.py -- lavamanos-sin-griferia --solo <id>
       blender -b -P scripts/modelos-3d/render-capas-v5.py -- griferia --solo <id>     (negro y cromo)
  2. python scripts/mix-match/separar-griferia-v5.py [ids...]          -> migración + KPI de regresión + hojas
     python scripts/mix-match/separar-griferia-v5.py --publicar         -> además publica (respaldo previo)

Método (composición exacta, como la hace el navegador: `over` en sRGB con alfa recto):
  - Huella F = alfa de la grifería 3D (registrada sub-píxel contra la capa publicada) dilatada 2 px; en el
    Oslo 48x38 se suma el tapón pintado en 2D (desague.json -> geometría de pintar_tapon).
  - Lavamanos sin grifería: fuera de F, la capa publicada píxel a píxel; dentro, el render sin grifo ni tapón
    (que conserva su sombra) re-iluminado con el cociente publicada/3D de los vecinos (relleno por difusión).
  - Grifería negra: el alfa mínimo (>= alfa 3D) y el color que, compuestos sobre el lavamanos nuevo,
    reproducen la capa publicada: conserva exactamente la luz IA aprobada del grifo.
Salida: ambientes-v5/capas/griferia/migracion/, evidencia en ambientes-v5/revision/migracion-griferia.json
y hojas antes/después por cruce en ambientes-v5/revision/migracion-griferia/.
"""
import hashlib, io, json, shutil, sys
from pathlib import Path
import numpy as np, cv2
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / 'assets-fuente/generativo-63x48/ambientes-v5'
CAP = A / 'capas'
GRI = CAP / 'griferia'
MIG = GRI / 'migracion'
REV = A / 'revision'
PUB = ROOT / 'public/images/muebles/capas-63x48-v5'
MAN = PUB / 'manifest.json'
man = json.loads(MAN.read_text(encoding='utf-8'))
IDS = [a for a in sys.argv[1:] if not a.startswith('--')] or ['oslo', 'genova', 'bari', 'oslo-48x38']
W, H = 1800, 1200
f = man['product_frame']; FX, FY, FS, RES = f['x'], f['y'], f['width'], f['resolution']


def leer(p): return np.asarray(Image.open(p).convert('RGBA'), np.float64) / 255
def pub(src): return leer(PUB / Path(src).name)
def lin(x): return np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)
def srgb(x): x = np.clip(x, 0, 1); return np.where(x <= .0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - .055)
def gb(x, s): return cv2.GaussianBlur(x, (0, 0), s)
def q8(x): return np.round(np.clip(x, 0, 1) * 255) / 255
def lab(x): return cv2.cvtColor(np.clip(x, 0, 1).astype(np.float32), cv2.COLOR_RGB2LAB).astype(np.float64)


def over(b, c):
    """`c` (RGBA recto) sobre `b` (RGB o RGBA recto), resultado recto."""
    a = c[..., 3:4]
    if b.shape[-1] == 3:
        return b * (1 - a) + c[..., :3] * a
    ab = b[..., 3:4]
    ao = a + ab * (1 - a)
    rgb = (c[..., :3] * a + b[..., :3] * ab * (1 - a)) / np.maximum(ao, 1e-9)
    return np.concatenate([rgb, ao], -1)


def mover(x, dx, dy):
    if abs(dx) < 1e-3 and abs(dy) < 1e-3:
        return x
    return cv2.warpAffine(x, np.float64([[1, 0, dx], [0, 1, dy]]), x.shape[1::-1], flags=cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_CONSTANT, borderValue=0)


def mover_rgba(x, dx, dy):
    """Traslación sub-píxel en premultiplicado (sin halos de color en el borde)."""
    pm = np.concatenate([x[..., :3] * x[..., 3:4], x[..., 3:4]], -1)
    pm = mover(pm, dx, dy)
    a = pm[..., 3:4]
    return np.concatenate([np.where(a > 1e-6, pm[..., :3] / np.maximum(a, 1e-6), 0), a], -1)


def a_lienzo(c):
    """Capa del marco de producto (RGBA recto) al lienzo 1800x1200, premultiplicada como el navegador."""
    s = FS / RES
    pm = np.concatenate([c[..., :3] * c[..., 3:4], c[..., 3:4]], -1).astype(np.float32)
    pm = cv2.warpAffine(pm, np.float32([[s, 0, FX], [0, s, FY]]), (W, H), flags=cv2.INTER_AREA, borderValue=0)
    a = pm[..., 3:4].astype(np.float64)
    return np.concatenate([np.where(a > 1e-6, pm[..., :3] / np.maximum(a, 1e-6), 0), a], -1)


def registro(p, r):
    """Desplazamiento (dx, dy) que lleva el render 3D `r` sobre la capa publicada `p`, por correlación de fase
    de las siluetas (alfa). El gris no sirve: la luz IA (manchas de sol) daba picos espurios de ~45 px.
    Tope de 3 px: más que eso es otra geometría y se detiene."""
    (dx, dy), resp = cv2.phaseCorrelate(r[..., 3].astype(np.float32), p[..., 3].astype(np.float32))
    assert abs(dx) <= 3 and abs(dy) <= 3 and resp > .5, ('registro fuera de rango', dx, dy, resp)
    return float(dx), float(dy), float(resp)


def tapon_pintado(lid, capa):
    """Cobertura (0..1) del tapón pintado en 2D (agregar-lavamanos-ia-v5.pintar_tapon), misma geometría."""
    d = A / 'generados/chatgpt-piloto/lavamanos' / lid / 'desague.json'
    if not d.exists():
        return None
    cfg = json.loads(d.read_text(encoding='utf-8')).get('tapon')
    if not cfg:
        return None
    g = CAP / 'geometria'
    pos = cv2.imread(str(g / f'lavamanos-{lid}-posicion.png'), cv2.IMREAD_UNCHANGED).astype(np.float64) / 65535
    nor = cv2.imread(str(g / f'lavamanos-{lid}-normal.png'), cv2.IMREAD_UNCHANGED).astype(np.float64) / 65535
    P = pos[..., 2::-1] - [.5, .74, 0]
    Nz = nor[..., 0] * 2 - 1
    vis = (pos[..., 3] > .99) & (capa[..., 3] > .99) & (Nz > .9)
    r = cfg['diametro_mm'] / 2000
    xc = cfg['x_m']
    zz = P[..., 2][vis & (np.abs(P[..., 0] - xc) < 2 * r)]
    fondo = vis & (P[..., 2] < np.percentile(zz, 5) + .04)
    yf = [P[..., 1][fondo & (np.abs(P[..., 0] - x) < .002)].min() for x in np.linspace(xc - r, xc + r, 9)]
    yy = np.arange(min(yf) + r * .5, max(yf) + r * 3, .001)
    area = np.array([(fondo & (np.hypot(P[..., 0] - xc, P[..., 1] - y) < r)).sum() for y in yy])
    yc = float(yy[np.argmax(area >= .985 * area.max())]) + cfg.get('holgura_mm', 4) / 1000
    d_ = np.hypot(P[..., 0] - xc, P[..., 1] - yc) - r
    px = float(np.median(np.hypot(*np.gradient(P[..., 0])) + np.hypot(*np.gradient(P[..., 1]))))
    fsua = cv2.GaussianBlur(fondo.astype(np.float32), (0, 0), .8) * (capa[..., 3] > .99)
    cob = np.clip(.5 - d_ / max(px, 1e-9), 0, 1) * fsua
    junta = np.clip(1 - np.abs(d_ - .0012) / .0012, 0, 1) * fsua * (1 - cob)
    return cob, junta


def reiluminar(Pc, Ac, muestra):
    """Color del render sin grifería con la luz de la capa publicada: cociente lineal por canal en `muestra`,
    rellenado hacia adentro por difusión (convolución normalizada a varias escalas)."""
    m = muestra.astype(np.float64)
    r = np.where(m[..., None] > 0, (lin(Pc) + 1e-4) / (lin(Ac) + 1e-4), 1)
    r = np.clip(r, .3, 3)
    lleno = np.zeros(m.shape, bool)
    out = np.ones_like(r)
    for s in (2, 4, 8, 16, 32, 64):
        num = np.stack([gb(r[..., k] * m, s) for k in range(3)], -1)
        den = gb(m, s)
        ok = (den > .15) & ~lleno
        out[ok] = num[ok] / den[ok, None]
        lleno |= ok
    out[m > 0] = r[m > 0]
    return srgb(lin(Ac) * out)


def separar(lid):
    b = man['basins'][lid]
    P = pub(b['src'])
    R = leer(CAP / f'lavamanos-{lid}.png')
    Aa = leer(GRI / f'lavamanos-{lid}-sin-griferia.png')
    G = leer(GRI / f'griferia-{lid}-negro.png')
    assert P.shape == R.shape == Aa.shape == G.shape == (RES, RES, 4), lid
    dx, dy, resp = registro(P, R)
    Aa, G, R = mover_rgba(Aa, dx, dy), mover_rgba(G, dx, dy), mover_rgba(R, dx, dy)
    inter = ((P[..., 3] > .5) & (R[..., 3] > .5)).sum(); union = ((P[..., 3] > .5) | (R[..., 3] > .5)).sum()
    Ag3 = G[..., 3].copy()
    info = {'registro_px': [round(dx, 3), round(dy, 3)], 'registro_resp': round(resp, 3),
            'iou_publicada_vs_3d': round(float(inter / union), 4)}
    tap = tapon_pintado(lid, P)
    if tap is not None:  # tapón pintado en 2D: pasa a la grifería
        Ag3 = np.maximum(Ag3, tap[0])
        info['tapon_pintado_px'] = int((tap[0] > .5).sum())
    F = cv2.dilate((Ag3 > 1 / 255).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0  # huella: alfa + 2 px
    # Re-iluminación: vecinos del lavamanos fuera de la huella (ambas capas opacas).
    muestra = (~cv2.dilate(F.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)) & (P[..., 3] > .99) & (Aa[..., 3] > .99)
    zona = cv2.dilate(F.astype(np.uint8), np.ones((161, 161), np.uint8)) > 0
    Cl = reiluminar(P[..., :3], Aa[..., :3], muestra & zona)
    # --- lavamanos sin grifería ---
    L = P.copy()
    Al = np.where(F, Aa[..., 3], P[..., 3])
    L[..., :3] = np.where(F[..., None], Cl, P[..., :3])
    # Fuera de la silueta del lavamanos (grifo contra la pared) o en su borde: nunca más opaco que la publicada.
    Al = np.where(F, np.minimum(Al, np.where(Ag3 > 1 / 255, 1, P[..., 3])), Al)
    # Sin grifo 3D encima y en el borde de alguna de las dos siluetas: se conserva la publicada.
    conserva = F & (Ag3 <= 1 / 255) & ((P[..., 3] < .999) | (Aa[..., 3] < .99))
    Al = np.where(conserva, P[..., 3], Al)
    L[..., :3] = np.where(conserva[..., None], P[..., :3], L[..., :3])
    Al = np.where(F & (Ag3 > 1 / 255), np.minimum(Al, P[..., 3]), Al)
    L[..., 3] = Al
    L = q8(L); Al = L[..., 3]; Cl = L[..., :3]
    # --- grifería negra: alfa mínimo y color que reproducen la publicada sobre el lavamanos nuevo ---
    Ap, Cp = P[..., 3], P[..., :3]
    with np.errstate(divide='ignore', invalid='ignore'):
        ag_alfa = np.where(Al < 1 - 1e-6, 1 - (1 - Ap) / np.maximum(1 - Al, 1e-9), 0)
        prem_l = Al[..., None] * Cl
        objetivo = Ap[..., None] * Cp
        # opaco detrás (Al=1): Ag >= 1 - Cp/Cl y Ag >= (Cp-Cl)/(1-Cl) para que el color quede en [0,1]
        ag_col = np.max(np.maximum(1 - objetivo / np.maximum(prem_l, 1e-9),
                                   (objetivo - prem_l) / np.maximum(1 - prem_l, 1e-9)), -1)
    ag_col = np.where(np.abs(objetivo - prem_l).max(-1) < .5 / 255, 0, ag_col)
    Ag = np.where(F, np.clip(np.maximum.reduce([Ag3, ag_alfa, ag_col]), 0, 1), 0)
    Ag = np.ceil(Ag * 255 - 1e-6) / 255
    with np.errstate(divide='ignore', invalid='ignore'):
        Cg = (objetivo - (1 - Ag[..., None]) * prem_l) / np.maximum(Ag[..., None], 1e-9)
    Cg = np.where(Ag[..., None] > 0, np.clip(Cg, 0, 1), 0)
    Gn = q8(np.concatenate([Cg, Ag[..., None]], -1))
    info['huella_px'] = int(F.sum())
    info['alfa_griferia_extra_px'] = int(((Gn[..., 3] > .02) & (Ag3 <= 1 / 255)).sum())
    return P, L, Gn, F, Ag3, Aa, info


def kpi(nombre, antes, despues, F_l, borde_l):
    """Regresión: fuera de la huella diferencia máx. (en 1/255); dentro ΔE76 medio y máx. fuera del borde."""
    d = np.abs(np.round(antes * 255) - np.round(despues * 255)).max(-1)
    dE = np.linalg.norm(lab(antes) - lab(despues), axis=2)
    lejos = F_l & ~borde_l
    return {'cruce': nombre, 'fuera_dif_max_255': int(d[~F_l].max()), 'fuera_px_distintos': int((d[~F_l] > 0).sum()),
            'dentro_dE76_medio': round(float(dE[F_l].mean()), 3), 'dentro_dE76_p99': round(float(np.percentile(dE[F_l], 99)), 3),
            'dentro_fuera_borde_dE76_max': round(float(dE[lejos].max()) if lejos.any() else 0, 3),
            'dentro_fuera_borde_px_dE_gt3': int((dE[lejos] > 3).sum())}


def caja_grifo(ruta):
    """Caja [x0, y0, x1, y1] del grifo solo (la mayor pieza conexa del alfa, sin el tapón): encuadre de miniaturas."""
    a = np.asarray(Image.open(ruta).convert('RGBA'))[..., 3]
    n, _, st, _ = cv2.connectedComponentsWithStats((a > 8).astype(np.uint8))
    x, y, w, h, _ = st[1 + int(np.argmax(st[1:, 4]))]
    return [int(x), int(y), int(x + w), int(y + h)]


def guardar(x, p):
    p.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.round(np.clip(x, 0, 1) * 255).astype(np.uint8), 'RGBA').save(p)


def webp(ruta, nombre):
    buf = io.BytesIO(); Image.open(ruta).save(buf, 'WEBP', lossless=True, exact=True, quality=94, method=6)
    dat = buf.getvalue(); dst = PUB / f'v5-{nombre}.{hashlib.sha256(dat).hexdigest()[:12]}.webp'
    if not dst.exists():
        dst.write_bytes(dat)
    assert np.array_equal(np.asarray(Image.open(dst).convert('RGBA')), np.asarray(Image.open(ruta).convert('RGBA'))), dst
    return '/images/muebles/capas-63x48-v5/' + dst.name


if __name__ == '__main__':
    reporte = {'fecha': '2026-12-14', 'metodo': __doc__.split('Método')[1].split('Salida')[0].strip(), 'lavamanos': {}, 'cruces': []}
    amb = next(e for e in man['environments'] if e['id'] == man['default_environment'])
    fondo = pub(amb['src'])[..., :3]
    capas = {}
    for lid in IDS:
        P, L, Gn, F, Ag3, Aa, info = separar(lid)
        guardar(L, MIG / f'lavamanos-{lid}.png'); guardar(Gn, MIG / f'griferia-{lid}-negro.png')
        capas[lid] = (P, L, Gn, F, Ag3)
        # residuo negro en el lavamanos sin grifería (dentro de la huella): píxeles con luminancia < 0,25
        lum = L[..., :3] @ [.2126, .7152, .0722]
        info['residuo_oscuro_en_lavamanos_px'] = int((F & (L[..., 3] > .5) & (lum < .25)).sum())
        # producto solo (marco de producto, sin escalar): composición exacta
        k = kpi(f'{lid} (marco de producto)', over(np.full(P.shape[:2] + (3,), .5), P),
                over(over(np.full(P.shape[:2] + (3,), .5), L), Gn), F,
                cv2.dilate(((Ag3 > 0) & (Ag3 < 1)).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)
        info['kpi_producto'] = k
        reporte['lavamanos'][lid] = info
        print(lid, json.dumps(info, ensure_ascii=False))
    hojas = REV / 'migracion-griferia'
    hojas.mkdir(parents=True, exist_ok=True)
    for c in man['verified_combinations']:
        mid, lid, ac = c['mueble'], c['lavamanos'], c['acabado']
        if lid not in capas:
            continue
        P, L, Gn, F, Ag3 = capas[lid]
        base = over(fondo, pub(amb['shadows'][mid])[:fondo.shape[0]])   # sombras a piso: 1350 de alto
        base = over(base, a_lienzo(pub(man['cabinets'][mid][ac]['cerrado']['src'])))
        antes = q8(over(base, a_lienzo(P)))
        despues = q8(over(over(base, a_lienzo(L)), a_lienzo(Gn)))
        F_l = a_lienzo(np.concatenate([np.zeros(F.shape + (3,)), F[..., None].astype(float)], -1))[..., 3] > 0
        F_l = cv2.dilate(F_l.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        Ag_l = a_lienzo(np.concatenate([np.zeros(F.shape + (3,)), Ag3[..., None]], -1))[..., 3]
        borde_l = cv2.dilate(((Ag_l > 0) & (Ag_l < 1)).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        k = kpi(f'{mid}+{lid} ({ac})', antes, despues, F_l, borde_l)
        k['estado'] = 'APROBADO' if (k['fuera_dif_max_255'] <= 1 and k['dentro_dE76_medio'] <= 1
                                     and k['dentro_fuera_borde_px_dE_gt3'] == 0) else 'FALLÓ'
        reporte['cruces'].append(k)
        print(json.dumps(k, ensure_ascii=False))
        # hoja: antes | después | lavamanos sin grifería (en la escena) | diferencia x10
        sin = q8(over(base, a_lienzo(L)))
        dif = np.clip(np.abs(antes - despues) * 10, 0, 1)
        ys, xs = np.nonzero(a_lienzo(P)[..., 3] > .02)
        x0, y0, x1, y1 = xs.min() - 20, ys.min() - 20, xs.max() + 20, ys.max() + 20
        t = [Image.fromarray((x[y0:y1, x0:x1] * 255 + .5).astype(np.uint8)) for x in (antes, despues, sin, dif)]
        hoja = Image.new('RGB', (t[0].width * 4 + 30, t[0].height), 'white')
        for i, x in enumerate(t):
            hoja.paste(x, (i * (x.width + 10), 0))
        hoja.save(hojas / f'{mid}-{lid}-{ac}.png')
    reporte['estado'] = 'APROBADO' if all(c['estado'] == 'APROBADO' for c in reporte['cruces']) else 'FALLÓ'
    (REV / 'migracion-griferia.json').write_text(json.dumps(reporte, ensure_ascii=False, indent=1), encoding='utf-8')
    print('ESTADO', reporte['estado'])
    if '--publicar' in sys.argv:
        assert reporte['estado'] == 'APROBADO', 'el KPI de regresión falló: no se publica'
        resp = A / 'revision/respaldo-pre-griferia'
        resp.mkdir(parents=True, exist_ok=True)
        if not (resp / 'manifest.json').exists():
            shutil.copy2(MAN, resp / 'manifest.json')
        for lid in IDS:
            b = man['basins'][lid]
            b.setdefault('src_con_griferia', b['src'])
            b['src'] = webp(MIG / f'lavamanos-{lid}.png', f'lavamanos-{lid}')
            b['bounds'] = list(Image.open(MIG / f'lavamanos-{lid}.png').getbbox())
        fa = man.setdefault('faucets', {'finishes': {}, 'layers': {}})
        cat = json.loads((ROOT / 'scripts/mix-match/catalogo-mix-match.json').read_text(encoding='utf-8'))['griferia_acabados']
        fa['finishes'].setdefault('negro', {'nombre': cat['negro']['nombre'], 'muestra': cat['negro']['muestra_srgb']})
        for lid in IDS:
            fa['layers'].setdefault(lid, {})['negro'] = {
                'src': webp(MIG / f'griferia-{lid}-negro.png', f'griferia-{lid}-negro'),
                'bounds': list(Image.open(MIG / f'griferia-{lid}-negro.png').getbbox()),
                'grifo': caja_grifo(MIG / f'griferia-{lid}-negro.png'),
                'migracion': reporte['lavamanos'][lid]}
        fa['default'] = 'negro'
        MAN.write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding='utf-8')
        print('PUBLICADO; respaldo en', resp)
