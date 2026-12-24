"""Agrega un acabado de grifería a la Opción F (escena v5) desde el render PBR, sin IA (0 créditos).

Flujo 87890707, rama "Grifería en capa propia", acción "Definir el nuevo acabado de grifería".
Requisito: migración hecha (separar-griferia-v5.py) y el render de la grifería en el acabado:
    blender -b -P scripts/modelos-3d/render-capas-v5.py -- griferia --solo <lavamanos> --acabado <id>
    python scripts/mix-match/agregar-griferia-v5.py <acabado> [ids...] [--publicar] [--sin-hojas]

La capa `griferia-<lavamanos>-<acabado>` es el render con el lavamanos y el mueble de corte como holdout,
trasladada con el mismo registro sub-píxel que la migración (queda sobre la capa de lavamanos publicada).
Tapón pintado en 2D (Oslo 48x38, desague.json): se pinta con la misma geometría y el tono del grifo del
acabado, modulado por la luz del fondo de la poceta. KPI: metal sin quemar (<= 2 % de píxeles con algún
canal >= 254), tono del tapón vs grifo (<= 10 %) y contorno igual al de la grifería negra migrada.
Acabado con `modelo` en el catálogo (otra geometría: Vivaldi, Voga): la capa trae `lienzo_arriba_px` más arriba que el
marco (son más altas) y no se compara con el contorno de la negra. La capa del lavamanos conserva la sombra y el
reflejo de la grifería genérica, así que se publica además un `retoque`: solo los píxeles del lavamanos que cambian
con la grifería nueva, re-iluminados con la luz de la capa publicada; uno por copia de cáusticas suaves de cada ambiente
(se anotan en `environments[].capas_suaves`; si se vuelve a correr suavizar-causticas-ambiente-v5.py hay que
publicar de nuevo estos acabados).
Salida: ambientes-v5/capas/griferia/acabados/, hojas en ambientes-v5/revision/griferia-<acabado>/.
"""
import importlib.util, json, sys
from pathlib import Path
import numpy as np, cv2
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location('sep', ROOT / 'scripts/mix-match/separar-griferia-v5.py')
sep = importlib.util.module_from_spec(_spec)
_argv, sys.argv = sys.argv, sys.argv[:1]
_spec.loader.exec_module(sep)
sys.argv = _argv
ACABADO = sys.argv[1]
IDS = [a for a in sys.argv[2:] if not a.startswith('--')]
CAT = json.loads((ROOT / 'scripts/mix-match/catalogo-mix-match.json').read_text(encoding='utf-8'))['griferia_acabados']
assert ACABADO in CAT and ACABADO != 'nota', ACABADO
IDS = IDS or CAT[ACABADO]['lavamanos']
OUT = sep.GRI / 'acabados'
MODELO = CAT[ACABADO].get('modelo')
ARRIBA = MODELO['lienzo_arriba_px'] if MODELO else 0
man = sep.man
lin, srgb = sep.lin, sep.srgb


def capa_acabado(lid):
    P = sep.pub(man['basins'][lid].get('src_con_griferia', man['basins'][lid]['src']))
    R = sep.leer(sep.CAP / f'lavamanos-{lid}.png')
    dx, dy, _ = sep.registro(P, R)
    G = sep.mover_rgba(sep.leer(sep.GRI / f'griferia-{lid}-{ACABADO}.png'), dx, dy)
    assert G.shape == (sep.RES + ARRIBA, sep.RES, 4), (lid, G.shape)
    encima, G = G[:ARRIBA], G[ARRIBA:]
    Gn3 = sep.mover_rgba(sep.leer(sep.GRI / f'griferia-{lid}-negro.png'), dx, dy)
    info = {'registro_px': [round(dx, 3), round(dy, 3)]}
    tap = sep.tapon_pintado(lid, P)
    grifo = G[..., 3] > .99
    if tap is not None:
        cob, _ = tap
        L = sep.leer(sep.MIG / f'lavamanos-{lid}.png')       # luz del fondo de la poceta (sin grifería)
        cerca = cv2.dilate((cob > .5).astype(np.uint8), np.ones((41, 41), np.uint8)).astype(bool) & (L[..., 3] > .99) & (cob < .02)
        luz = np.clip(lin(L[..., :3]) / max(1e-4, float(np.median(lin(L[..., :3])[cerca].mean(1)))), .5, 2.2)
        cg = np.median(lin(G[..., :3])[grifo], 0)          # tono medio del grifo en este acabado
        if isinstance(CAT[ACABADO]['material'], dict):
            # metal: el tono del grifo trae el reflejo cálido de la pared; el tapón refleja la porcelana del fondo
            # de la poceta: se toma la luminancia del grifo con el color base del material.
            base = np.float64(CAT[ACABADO]['material']['base'])
            cg = base / base.mean() * float(cg @ [.2126, .7152, .0722])
        t = srgb(cg * luz)
        a = np.maximum(G[..., 3], cob)
        rgb = (G[..., :3] * G[..., 3:4] + t * cob[..., None] * (1 - G[..., 3:4])) / np.maximum(a[..., None], 1e-9)
        G = np.concatenate([np.where(a[..., None] > 0, rgb, 0), a[..., None]], -1)
        Gn3 = np.concatenate([Gn3[..., :3], np.maximum(Gn3[..., 3], cob)[..., None]], -1)
        info['tapon_pintado_px'] = int((cob > .5).sum())
    G = sep.q8(np.concatenate([encima, G]))
    Gn3 = np.concatenate([np.zeros_like(encima), Gn3])
    grifo = np.concatenate([encima[..., 3] > .99, grifo])
    assert not (G[0, :, 3] > 0).any(), (lid, 'la grifería toca el borde de arriba del lienzo')
    m = G[..., 3] > .5
    sat = (np.round(G[..., :3] * 255) >= 254).any(-1) & m
    info['saturados_pct'] = round(float(sat.sum() / m.sum() * 100), 3)
    # contorno: alfa del acabado vs alfa de la grifería negra 3D (misma geometría)
    a1, a2 = G[..., 3] > .5, Gn3[..., 3] > .5
    if not MODELO:
        info['iou_contorno_vs_negro_3d'] = round(float((a1 & a2).sum() / (a1 | a2).sum()), 4)
    # tono del tapón vs grifo (luminancia lineal media); tapón = lo que está bajo la cubierta del grifo
    Y = lin(G[..., :3]) @ [.2126, .7152, .0722]
    ys = np.nonzero(m)
    bajo = m & (np.arange(G.shape[0])[:, None] > np.percentile(ys[0], 90))
    info['luminancia_grifo'] = round(float(Y[grifo].mean()), 4)
    info['luminancia_tapon'] = round(float(Y[bajo].mean()), 4) if bajo.sum() > 30 else None
    return G, info


def retoque(lid, G):
    """Capas que llevan el lavamanos publicado (y sus copias suaves) a la sombra de la grifería nueva."""
    b = man['basins'][lid]
    P = sep.pub(b.get('src_con_griferia', b['src']))
    dx, dy, _ = sep.registro(P, sep.leer(sep.CAP / f'lavamanos-{lid}.png'))
    antes = sep.mover_rgba(sep.leer(sep.GRI / f'lavamanos-{lid}-sin-griferia.png'), dx, dy)
    nuevo = sep.mover_rgba(sep.leer(sep.GRI / f'lavamanos-{lid}-sombra-{ACABADO}.png'), dx, dy)
    opaco = (antes[..., 3] > .99) & (nuevo[..., 3] > .99)
    dif = np.abs(sep.gb(antes[..., :3], 1) - sep.gb(nuevo[..., :3], 1)).max(-1) * opaco
    # el tapón es el mismo y va en la grifería: su reflejo no se retoca (todo lo que queda bajo el grifo, menos el tapón)
    n, et, st, _ = cv2.connectedComponentsWithStats((G[ARRIBA:, :, 3] > .03).astype(np.uint8))
    mayor = 1 + int(np.argmax(st[1:, 4]))
    tapon = cv2.dilate(((et > 0) & (et != mayor)).astype(np.uint8), np.ones((61, 61), np.uint8)) > 0
    D = cv2.morphologyEx((dif > .012).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
    # Bajo la grifería genérica la capa publicada trae restos de la migración (los tapaba ella): se rehace toda su huella.
    generica = sep.leer(sep.MIG / f'griferia-{lid}-negro.png')[..., 3] > 0
    generica = cv2.dilate(generica.astype(np.uint8), np.ones((13, 13), np.uint8)) > 0
    D |= generica
    D &= ~tapon
    nucleo = cv2.dilate(D.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(np.float64)
    alfa = np.clip(sep.gb(nucleo, 4) * 2, 0, 1) * ~tapon
    capas = {}
    variantes = [b['src']] + sorted({e['capas_suaves'][b['src']] for e in man['environments'] if b['src'] in (e.get('capas_suaves') or {})})
    for src in variantes:
        L = sep.pub(src)
        muestra = (nucleo < .5) & opaco & (L[..., 3] > .99)
        zona = cv2.dilate(nucleo.astype(np.uint8), np.ones((161, 161), np.uint8)) > 0
        # luz de la capa publicada sin la sombra genérica: cociente publicada / render de antes, y donde el render de
        # antes es casi negro (contacto de la base genérica) se rellena con los vecinos
        muestra |= (nucleo > 0) & opaco & (L[..., 3] > .99) & ((lin(antes[..., :3]) @ [.2126, .7152, .0722]) > .12)
        color = _con_luz(L[..., :3], antes[..., :3], nuevo[..., :3], muestra & zona & ~generica, zona & (nuevo[..., 3] > .5))
        a = alfa * np.where(generica, nuevo[..., 3], L[..., 3] * (nuevo[..., 3] > .5))
        capas[src] = sep.q8(np.concatenate([np.where(a[..., None] > 0, color, 0), a[..., None]], -1))
    return capas, {'px': int((alfa > .5).sum()), 'dif_max_render': round(float(dif.max()), 3)}


def _con_luz(L, antes, nuevo, muestra, opaco):
    """`nuevo` con la luz de `L` respecto a `antes`: cociente lineal medido en `muestra` y, donde no se puede medir,
    interpolado sin saltos entre los bordes (Laplace, solo sobre la loza `opaco`; a 1/4 de resolución)."""
    r = np.log(np.clip((lin(L) + 1e-3) / (lin(antes) + 1e-3), .3, 3))
    m = cv2.erode(muestra.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(np.float64)
    den = sep.gb(m, 2)
    r = np.stack([sep.gb(r[..., k] * m, 2) for k in range(3)], -1) / np.maximum(den, 1e-6)[..., None]
    fijo = den > .5
    h, w = m.shape
    peq = lambda x: cv2.resize(x, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
    f = peq(fijo.astype(np.float64)); dentro = peq(opaco.astype(np.float64)) > .3
    b = peq(r * fijo[..., None]) / np.maximum(f, 1e-6)[..., None]
    F = (f > .5) & dentro
    x = np.where(F[..., None], b, b[F].mean(0))
    vec = np.float64([[0, 1, 0], [1, 0, 1], [0, 1, 0]])
    n = np.maximum(cv2.filter2D(dentro.astype(np.float64), -1, vec), 1e-6)[..., None]
    libre = dentro & ~F
    ys, xs = np.nonzero(libre)
    c = np.s_[max(ys.min() - 2, 0):ys.max() + 3, max(xs.min() - 2, 0):xs.max() + 3]
    y, d, lb, nn = x[c].copy(), dentro[c][..., None], libre[c][..., None], n[c]
    for _ in range(6000):
        y = np.where(lb, cv2.filter2D(y * d, -1, vec, borderType=cv2.BORDER_CONSTANT) / nn, y)
    x[c] = y
    # fuera de la loza: el valor del vecino, para que el reescalado no ensucie el borde
    g = np.maximum(sep.gb(dentro.astype(np.float64), 2), 1e-6)[..., None]
    x = np.where(dentro[..., None], x, np.stack([sep.gb(x[..., k] * dentro, 2) for k in range(3)], -1) / g)
    grande = cv2.resize(x, (w, h), interpolation=cv2.INTER_CUBIC)
    t = np.clip(sep.gb(fijo.astype(np.float64), 3) * 2 - 1, 0, 1)[..., None]
    return srgb(lin(nuevo) * np.exp(grande * (1 - t) + r * t))


def pegar(G):
    """Capa de grifería (con su tramo de arriba) al lienzo del ambiente."""
    s = sep.FS / sep.RES
    pm = np.concatenate([G[..., :3] * G[..., 3:4], G[..., 3:4]], -1).astype(np.float32)
    pm = cv2.warpAffine(pm, np.float32([[s, 0, sep.FX], [0, s, sep.FY - ARRIBA * s]]), (sep.W, sep.H), flags=cv2.INTER_AREA, borderValue=0)
    a = pm[..., 3:4].astype(np.float64)
    return np.concatenate([np.where(a > 1e-6, pm[..., :3] / np.maximum(a, 1e-6), 0), a], -1)


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    rep = {'acabado': ACABADO, 'material': CAT[ACABADO]['material'], 'lavamanos': {}}
    capas, retoques = {}, {}
    for lid in IDS:
        G, info = capa_acabado(lid)
        sep.guardar(G, OUT / f'griferia-{lid}-{ACABADO}.png')
        capas[lid] = G
        if MODELO:
            retoques[lid], info['retoque'] = retoque(lid, G)
            for i, x in enumerate(retoques[lid].values()):
                sep.guardar(x, OUT / f'retoque-{lid}-{ACABADO}-{i}.png')
        info['estado_saturacion'] = 'APROBADO' if info['saturados_pct'] <= 2 else 'FALLÓ'
        rep['lavamanos'][lid] = info
        print(lid, json.dumps(info, ensure_ascii=False))
    amb = next(e for e in man['environments'] if e['id'] == man['default_environment'])
    fondo = sep.pub(amb['src'])[..., :3]
    hojas = sep.REV / f'griferia-{ACABADO}'
    hojas.mkdir(parents=True, exist_ok=True)
    for c in [] if '--sin-hojas' in sys.argv else man['verified_combinations']:
        mid, lid, ac = c['mueble'], c['lavamanos'], c['acabado']
        if lid not in capas:
            continue
        base = sep.over(sep.over(fondo, sep.pub(amb['shadows'][mid])), sep.a_lienzo(sep.pub(man['cabinets'][mid][ac]['cerrado']['src'])))
        L = sep.leer(sep.MIG / f'lavamanos-{lid}.png')
        Gn = sep.leer(sep.MIG / f'griferia-{lid}-negro.png')
        neg = sep.q8(sep.over(sep.over(base, sep.a_lienzo(L)), sep.a_lienzo(Gn)))
        Ln = sep.over(L, retoques[lid][man['basins'][lid]['src']]) if lid in retoques else L
        nue = sep.q8(sep.over(sep.over(base, sep.a_lienzo(Ln)), pegar(capas[lid])))
        Image.fromarray((nue * 255 + .5).astype(np.uint8)).save(hojas / f'{mid}-{lid}-{ac}-{ACABADO}.png')
        ys, xs = np.nonzero(np.maximum(sep.a_lienzo(L)[..., 3], pegar(capas[lid])[..., 3]) > .02)
        x0, y0, x1, y1 = xs.min() - 30, ys.min() - 30, xs.max() + 30, ys.max() + 30
        t = [Image.fromarray((x[y0:y1, x0:x1] * 255 + .5).astype(np.uint8)) for x in (neg, nue)]
        h = Image.new('RGB', (t[0].width * 2 + 10, t[0].height), 'white')
        h.paste(t[0], (0, 0)); h.paste(t[1], (t[0].width + 10, 0))
        h.save(hojas / f'{mid}-{lid}-{ac}-negro-vs-{ACABADO}.png')
    (sep.REV / f'griferia-{ACABADO}.json').write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    if '--publicar' in sys.argv:
        assert 'faucets' in man, 'falta la migración publicada (separar-griferia-v5.py --publicar)'
        assert all(v['estado_saturacion'] == 'APROBADO' for v in rep['lavamanos'].values()), 'metal quemado: no se publica'
        fa = man['faucets']
        en_marco = lambda c: [c[0], c[1] - ARRIBA, c[2], c[3] - ARRIBA]     # marco de producto: y < 0 es el tramo de arriba
        fa['finishes'][ACABADO] = {'nombre': CAT[ACABADO]['nombre'],
                                   'muestra': [int(v) for v in np.round(srgb(np.float64(CAT[ACABADO]['material']['base'])) * 255)]
                                   if isinstance(CAT[ACABADO]['material'], dict) else CAT[ACABADO]['muestra_srgb']}
        if MODELO:
            fa['finishes'][ACABADO]['modelo'] = MODELO['id']
        for lid in IDS:
            fa['layers'].setdefault(lid, {})[ACABADO] = {
                'src': sep.webp(OUT / f'griferia-{lid}-{ACABADO}.png', f'griferia-{lid}-{ACABADO}'),
                'bounds': en_marco(Image.open(OUT / f'griferia-{lid}-{ACABADO}.png').getbbox()),
                'grifo': en_marco(sep.caja_grifo(OUT / f'griferia-{lid}-{ACABADO}.png')),
                'kpi': rep['lavamanos'][lid]}
            if MODELO:
                pubs = {src: sep.webp(OUT / f'retoque-{lid}-{ACABADO}-{i}.png', f'retoque-{lid}-{ACABADO}')
                        for i, src in enumerate(retoques[lid])}
                base = man['basins'][lid]['src']
                fa['layers'][lid][ACABADO].update(arriba_px=ARRIBA, retoque=pubs[base])
                for e in man['environments']:
                    suave = (e.get('capas_suaves') or {}).get(base)
                    if suave:
                        e['capas_suaves'][pubs[base]] = pubs[suave]
        # retoques de publicaciones anteriores: fuera del manifiesto
        vivos = {g['retoque'] for l in fa['layers'].values() for g in l.values() if g.get('retoque')}
        for e in man['environments']:
            if e.get('capas_suaves'):
                e['capas_suaves'] = {k: v for k, v in e['capas_suaves'].items() if '/v5-retoque-' not in k or k in vivos}
        sep.MAN.write_text(json.dumps(man, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print('PUBLICADO', ACABADO)
