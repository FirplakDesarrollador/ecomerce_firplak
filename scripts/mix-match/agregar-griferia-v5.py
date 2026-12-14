"""Agrega un acabado de grifería a la Opción F (escena v5) desde el render PBR, sin IA (0 créditos).

Flujo 87890707, rama "Grifería en capa propia", acción "Definir el nuevo acabado de grifería".
Requisito: migración hecha (separar-griferia-v5.py) y el render de la grifería en el acabado:
    blender -b -P scripts/modelos-3d/render-capas-v5.py -- griferia --solo <lavamanos> --acabado <id>
    python scripts/mix-match/agregar-griferia-v5.py <acabado> [ids...] [--publicar]

La capa `griferia-<lavamanos>-<acabado>` es el render con el lavamanos y el mueble de corte como holdout,
trasladada con el mismo registro sub-píxel que la migración (queda sobre la capa de lavamanos publicada).
Tapón pintado en 2D (Oslo 48x38, desague.json): se pinta con la misma geometría y el tono del grifo del
acabado, modulado por la luz del fondo de la poceta. KPI: metal sin quemar (<= 2 % de píxeles con algún
canal >= 254), tono del tapón vs grifo (<= 10 %) y contorno igual al de la grifería negra migrada.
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
man = sep.man
lin, srgb = sep.lin, sep.srgb


def capa_acabado(lid):
    P = sep.pub(man['basins'][lid].get('src_con_griferia', man['basins'][lid]['src']))
    R = sep.leer(sep.CAP / f'lavamanos-{lid}.png')
    dx, dy, _ = sep.registro(P, R)
    G = sep.mover_rgba(sep.leer(sep.GRI / f'griferia-{lid}-{ACABADO}.png'), dx, dy)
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
    G = sep.q8(G)
    m = G[..., 3] > .5
    sat = (np.round(G[..., :3] * 255) >= 254).any(-1) & m
    info['saturados_pct'] = round(float(sat.sum() / m.sum() * 100), 3)
    # contorno: alfa del acabado vs alfa de la grifería negra 3D (misma geometría)
    a1, a2 = G[..., 3] > .5, Gn3[..., 3] > .5
    info['iou_contorno_vs_negro_3d'] = round(float((a1 & a2).sum() / (a1 | a2).sum()), 4)
    # tono del tapón vs grifo (luminancia lineal media); tapón = lo que está bajo la cubierta del grifo
    Y = lin(G[..., :3]) @ [.2126, .7152, .0722]
    ys = np.nonzero(m)
    bajo = m & (np.arange(G.shape[0])[:, None] > np.percentile(ys[0], 90))
    info['luminancia_grifo'] = round(float(Y[grifo].mean()), 4)
    info['luminancia_tapon'] = round(float(Y[bajo].mean()), 4) if bajo.sum() > 30 else None
    return G, info


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    rep = {'acabado': ACABADO, 'material': CAT[ACABADO]['material'], 'lavamanos': {}}
    capas = {}
    for lid in IDS:
        G, info = capa_acabado(lid)
        sep.guardar(G, OUT / f'griferia-{lid}-{ACABADO}.png')
        capas[lid] = G
        info['estado_saturacion'] = 'APROBADO' if info['saturados_pct'] <= 2 else 'FALLÓ'
        rep['lavamanos'][lid] = info
        print(lid, json.dumps(info, ensure_ascii=False))
    amb = next(e for e in man['environments'] if e['id'] == man['default_environment'])
    fondo = sep.pub(amb['src'])[..., :3]
    hojas = sep.REV / f'griferia-{ACABADO}'
    hojas.mkdir(parents=True, exist_ok=True)
    for c in man['verified_combinations']:
        mid, lid, ac = c['mueble'], c['lavamanos'], c['acabado']
        if lid not in capas:
            continue
        base = sep.over(sep.over(fondo, sep.pub(amb['shadows'][mid])), sep.a_lienzo(sep.pub(man['cabinets'][mid][ac]['cerrado']['src'])))
        L = sep.leer(sep.MIG / f'lavamanos-{lid}.png')
        Gn = sep.leer(sep.MIG / f'griferia-{lid}-negro.png')
        neg = sep.q8(sep.over(sep.over(base, sep.a_lienzo(L)), sep.a_lienzo(Gn)))
        nue = sep.q8(sep.over(sep.over(base, sep.a_lienzo(L)), sep.a_lienzo(capas[lid])))
        Image.fromarray((nue * 255 + .5).astype(np.uint8)).save(hojas / f'{mid}-{lid}-{ac}-{ACABADO}.png')
        ys, xs = np.nonzero(np.maximum(sep.a_lienzo(L)[..., 3], sep.a_lienzo(capas[lid])[..., 3]) > .02)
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
        fa['finishes'][ACABADO] = {'nombre': CAT[ACABADO]['nombre'],
                                   'muestra': [int(v) for v in np.round(srgb(np.float64(CAT[ACABADO]['material']['base'])) * 255)]
                                   if isinstance(CAT[ACABADO]['material'], dict) else CAT[ACABADO]['muestra_srgb']}
        for lid in IDS:
            fa['layers'].setdefault(lid, {})[ACABADO] = {
                'src': sep.webp(OUT / f'griferia-{lid}-{ACABADO}.png', f'griferia-{lid}-{ACABADO}'),
                'bounds': list(Image.open(OUT / f'griferia-{lid}-{ACABADO}.png').getbbox()),
                'grifo': sep.caja_grifo(OUT / f'griferia-{lid}-{ACABADO}.png'),
                'kpi': rep['lavamanos'][lid]}
        sep.MAN.write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding='utf-8')
        print('PUBLICADO', ACABADO)
