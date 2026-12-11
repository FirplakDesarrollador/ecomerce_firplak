"""Indicador de sombras y brillos del Mix & Match v5 (flujo VIBEWORKFLOW dffb6324).

Compara lo publicado (placa + sombra + capas de producto del manifiesto v5) contra el greybox 3D del
mismo ambiente. Nació del defecto de la Opción F del 2026-12-09: la sombra del mueble se pintaba
sobre la pared de detrás de la matera (la decoración estaba oculta en el render de sombras) y cruzaba
la matera de la placa con un corte duro; además el producto se veía oscuro y sin brillo.

  python scripts/mix-match/validar-sombras-brillos-v5.py [--ambiente moderno] [--mueble vitelli]
         [--acabado soder] [--lavamanos oslo]

Requiere las máscaras por objeto (blender -b -P scripts/modelos-3d/escena-v5.py -- mascaras moderno)
y el greybox del ambiente (revision-ambiente). Escribe ambientes-v5/revision/sombras-brillos-<amb>.json
y una superposición con los píxeles que fallan en rojo. Sale con código 1 si algún indicador falla.

Indicadores (umbrales en UMBRALES):
  S1 Sombra sobre decoración: donde la sombra del producto toca un objeto decorativo, el contorno del
     objeto en la placa debe coincidir con el del greybox (p90 <= 3 px). Si no, la sombra "flota".
  S2 Bordes de sombra con respaldo: todo salto fuerte de la sombra (>= 20/255 entre píxeles vecinos)
     lejos del producto debe caer sobre un borde geométrico del greybox (+-3 px). Un corte sin
     geometría (como el de la matera) es un error de render, no una sombra.
  B1 Luces y sombras del ambiente: la luminancia suavizada de la placa (pared y piso, sin objetos)
     debe correlacionar con la del greybox iluminado (r >= 0,5): la sombra del producto se calcula con
     la luz del greybox, así que la placa debe tener la misma luz.
  B2 Brillo del producto: lavamanos blanco entre 1,8x y 3,0x la pared detrás (en la placa Moderno la
     matera blanca da p90 = 2,1x la pared: el producto héroe va igual o un poco por encima), con brillo especular
     (p99,5 >= 0,75 lineal) sin quemar (<= 1 % saturado) y veta del mueble con >= 60 % del contraste
     de la muestra del acabado.
  B3 Volumen de la poceta: las caras internas visibles del lavamanos (fondo, pared lateral, pared del
     fondo) deben separarse en brillo: (máx - mín) / máx de sus medianas en sRGB >= 0,08. Con 0,04 la
     poceta se ve plana (todo el interior igual de blanco). Usa las pasadas de normales y posición de
     `AUX_GEOMETRIA=1 blender -b -P scripts/modelos-3d/render-capas-v5.py -- lavamanos --solo <id>`.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / 'assets-fuente/generativo-63x48/ambientes-v5'
PUB = ROOT / 'public'
UMBRALES = {'S1_p90_px': 3.0, 'S1_min_px_sombra': 150, 'S2_salto': 20 / 255, 'S2_tolerancia_px': 3,
            'S2_max_fraccion_sin_respaldo': 0.05, 'B1_r_min': 0.5, 'B2_ratio': (1.8, 3.0),
            'B2_p995_min': 0.75, 'B2_saturado_max': 0.01, 'B2_veta_min': 0.6,
            'B3_contraste_caras_min': 0.08, 'B3_min_px_cara': 2000}

args = sys.argv[1:]


def arg(nombre, defecto):
    return args[args.index(nombre) + 1] if nombre in args else defecto


AMB, MUEBLE = arg('--ambiente', 'moderno'), arg('--mueble', 'vitelli')
ACABADO, LAV = arg('--acabado', 'soder'), arg('--lavamanos', 'oslo')
man = json.loads((PUB / 'images/muebles/capas-63x48-v5/manifest.json').read_text(encoding='utf-8'))
env = next(e for e in man['environments'] if e['id'] == AMB)


def cargar(src, modo='RGBA'):
    return np.asarray(Image.open(PUB / src.lstrip('/')).convert(modo), dtype=np.float32) / 255


def lineal(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def lum(rgb):
    return lineal(rgb) @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)


def borde_de(m):
    return m ^ (cv2.erode(m.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)


placa = cargar(env['src'], 'RGB')
H, W = placa.shape[:2]
sombra = cargar(env['shadows'][MUEBLE])[..., 3]
greybox = np.asarray(Image.open(A / f'greybox-{AMB}-vacio.png').convert('RGB'), dtype=np.float32) / 255
sin_juntas = np.asarray(Image.open(A / f'greybox-{AMB}-sin-juntas.png').convert('L'))
mascaras = {p.stem.split('-', 1)[1]: np.asarray(Image.open(p).convert('RGBA'))[..., 3] > 127
            for p in sorted((A / 'mascaras').glob(f'{AMB}-*.png'))}
assert mascaras, 'faltan las máscaras: blender -b -P scripts/modelos-3d/escena-v5.py -- mascaras ' + AMB

f = man['product_frame']
lado, x0, y0 = round(f['width']), round(f['x']), round(f['y'])


def en_lienzo(src):
    im = Image.open(PUB / src.lstrip('/')).convert('RGBA').resize((lado, lado), Image.Resampling.LANCZOS)
    lienzo = Image.new('RGBA', (W, H))
    lienzo.paste(im, (x0, y0))
    return np.asarray(lienzo, dtype=np.float32) / 255


src_mueble = man['cabinets'][MUEBLE][ACABADO]['cerrado']['src']
src_lav = man['basins'][LAV]['src']
capa_mueble, capa_lav = cargar(src_mueble), cargar(src_lav)
alfa_lav = en_lienzo(src_lav)[..., 3]
alfa_prod = np.maximum(en_lienzo(src_mueble)[..., 3], alfa_lav)
cerca_prod = cv2.dilate((alfa_prod > 0.02).astype(np.uint8), np.ones((21, 21), np.uint8)) > 0

gris = cv2.GaussianBlur((placa @ np.array([.299, .587, .114], dtype=np.float32) * 255).astype(np.uint8), (5, 5), 0)
bordes_placa = cv2.Canny(gris, 30, 90) > 0
dist_placa = cv2.distanceTransform((~bordes_placa).astype(np.uint8), cv2.DIST_L2, 3)
res, falla_px = {}, np.zeros((H, W), bool)

# ---- S1 Sombra sobre decoración ---------------------------------------------------------------------
s1 = {}
zona_sombra = cv2.dilate((sombra > 0.03).astype(np.uint8), np.ones((17, 17), np.uint8)) > 0
for grupo, m in mascaras.items():
    con_sombra = int((m & (sombra > 0.03)).sum())
    if con_sombra < UMBRALES['S1_min_px_sombra']:
        s1[grupo] = {'px_con_sombra': con_sombra, 'estado': 'SIN SOMBRA'}
        continue
    borde = borde_de(m) & zona_sombra & ~cerca_prod
    d = dist_placa[borde]
    p90 = float(np.percentile(d, 90)) if d.size else 0.0
    ok = p90 <= UMBRALES['S1_p90_px']
    if not ok:
        falla_px |= borde & (dist_placa > UMBRALES['S1_p90_px'])
    s1[grupo] = {'px_con_sombra': con_sombra, 'contorno_p90_px': round(p90, 2), 'estado': 'OK' if ok else 'FALLA'}
res['S1_sombra_sobre_decoracion'] = s1

# ---- S2 Bordes de sombra con respaldo geométrico -----------------------------------------------------
salto = np.zeros((H, W), bool)
salto[:, :-1] |= np.abs(np.diff(sombra, axis=1)) >= UMBRALES['S2_salto']
salto[:-1, :] |= np.abs(np.diff(sombra, axis=0)) >= UMBRALES['S2_salto']
salto &= ~cerca_prod
geom = cv2.Canny(cv2.GaussianBlur(sin_juntas, (3, 3), 0), 20, 60) > 0
for m in mascaras.values():
    geom |= borde_de(m)
# Uniones del cuarto (pared-piso, esquina): bordes reales de bajo contraste que Canny no ve en el greybox.
rasgos = json.loads((A / 'rasgos-v5.json').read_text(encoding='utf-8')).get(AMB, {})
lineas = np.zeros((H, W), np.uint8)
for r_ in rasgos.values():
    v_ = r_['valor']
    if len(v_) == 2 and isinstance(v_[0], list):
        cv2.line(lineas, tuple(int(round(c)) for c in v_[0]), tuple(int(round(c)) for c in v_[1]), 1, 2)
geom |= lineas > 0
t = 2 * UMBRALES['S2_tolerancia_px'] + 1
respaldo = cv2.dilate(geom.astype(np.uint8), np.ones((t, t), np.uint8)) > 0
sin_resp = salto & ~respaldo
frac = float(sin_resp.sum() / max(1, salto.sum()))
falla_px |= sin_resp
res['S2_bordes_de_sombra'] = {'px_salto': int(salto.sum()), 'px_sin_respaldo': int(sin_resp.sum()),
                              'fraccion_sin_respaldo': round(frac, 4),
                              'estado': 'OK' if frac <= UMBRALES['S2_max_fraccion_sin_respaldo'] else 'FALLA'}

# ---- B1 Luces y sombras del ambiente vs greybox -----------------------------------------------------
objetos = np.zeros((H, W), bool)
for m in mascaras.values():
    objetos |= m
libre = ~(cv2.dilate(objetos.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0)
fondo = cv2.resize(libre.astype(np.uint8), (W // 4, H // 4), interpolation=cv2.INTER_NEAREST) > 0


def suave(rgb):
    return cv2.GaussianBlur(cv2.resize(np.log(lum(rgb) + 1e-3), (W // 4, H // 4), interpolation=cv2.INTER_AREA), (0, 0), 6)


r = float(np.corrcoef(suave(placa)[fondo], suave(greybox)[fondo])[0, 1])
res['B1_luz_del_ambiente'] = {'r_luminancia': round(r, 3), 'estado': 'OK' if r >= UMBRALES['B1_r_min'] else 'FALLA'}
# Con fondo IA (manifest 'piloto_ia', corrida 2 aceptada 2026-12-09) la sombra del producto ya no sale
# del greybox sino del cociente maestra IA / fondo vacío IA: la luz de la placa y la de la sombra son la
# misma por construcción. B1 queda como aviso (la luz de sol filtrada pedida aleja la placa del greybox).
if 'piloto_ia' in man and res['B1_luz_del_ambiente']['estado'] == 'FALLA':
    res['B1_luz_del_ambiente']['estado'] = 'AVISO'
    res['B1_luz_del_ambiente']['nota'] = 'fondo y sombra IA: la luz no se compara contra el greybox'

# ---- B2 Brillo del producto -------------------------------------------------------------------------
Ll = lum(capa_lav[..., :3])
blanco = (capa_lav[..., 3] > 0.98) & (Ll > 0.06)  # sin la grifería negra
lb = Ll[blanco]
ys, _ = np.nonzero(alfa_lav > 0.5)
pared = np.zeros((H, W), bool)
pared[ys.min():ys.max(), x0:x0 + lado] = True
pared &= ~(cv2.dilate((alfa_prod > 0.02).astype(np.uint8), np.ones((15, 15), np.uint8)) > 0) & ~objetos
ratio = float(np.median(lb) / np.median(lum(placa)[pared]))
p995 = float(np.percentile(lb, 99.5))
sat = float((capa_lav[..., :3][blanco] >= 0.995).any(axis=1).mean())


def contraste_veta(L, m=None, sigma=4):
    hp = L - cv2.GaussianBlur(L, (0, 0), sigma)
    v, base = (hp[m], L[m]) if m is not None else (hp.ravel(), L.ravel())
    return float(v.std() / max(1e-4, base.mean()))


mm = cv2.erode((capa_mueble[..., 3] > 0.98).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
cv_render = contraste_veta(lum(capa_mueble[..., :3]), mm)
muestra = np.asarray(Image.open(PUB / f'images/muebles/vitelli-63/acabados/{ACABADO}.webp').convert('RGB'), dtype=np.float32) / 255
# La muestra (~1,2 m de tablero) se lleva a la densidad del render: el mueble (0,63 m) ocupa su bbox.
bx = man['cabinets'][MUEBLE][ACABADO]['cerrado']['bounds']
escala = (bx[2] - bx[0]) / 0.63 / (muestra.shape[1] / 1.2)
muestra = cv2.resize(muestra, (max(8, int(muestra.shape[1] * escala)), max(8, int(muestra.shape[0] * escala))),
                     interpolation=cv2.INTER_AREA)
veta = cv_render / max(1e-4, contraste_veta(lum(muestra)))
ok_b2 = (UMBRALES['B2_ratio'][0] <= ratio <= UMBRALES['B2_ratio'][1] and p995 >= UMBRALES['B2_p995_min']
         and sat <= UMBRALES['B2_saturado_max'] and veta >= UMBRALES['B2_veta_min'])
res['B2_brillo_del_producto'] = {'lavamanos_vs_pared': round(ratio, 3), 'lavamanos_p995_lineal': round(p995, 3),
                                 'fraccion_saturada': round(sat, 4), 'veta_vs_muestra': round(veta, 3),
                                 'estado': 'OK' if ok_b2 else 'FALLA'}

# ---- B3 Volumen de la poceta ------------------------------------------------------------------------
def leer16(ruta):
    im = cv2.imread(str(ruta), cv2.IMREAD_UNCHANGED)
    return None if im is None else (im.astype(np.float32) / 65535)


geo_n = leer16(A / f'capas/geometria/lavamanos-{LAV}-normal.png')
geo_p = leer16(A / f'capas/geometria/lavamanos-{LAV}-posicion.png')
fuente_lav = A / f'capas/lavamanos-{LAV}.png'
if geo_n is None or geo_p is None or not fuente_lav.exists():
    res['B3_volumen_de_la_poceta'] = {'estado': 'FALLA', 'motivo': 'faltan las pasadas de geometría (AUX_GEOMETRIA=1)'}
else:
    N, aN = geo_n[..., [2, 1, 0]] * 2 - 1, geo_n[..., 3]
    P = geo_p[..., [2, 1, 0]] - np.array([.5, .74, 0], np.float32)
    capa = np.asarray(Image.open(fuente_lav).convert('RGBA'), dtype=np.float32) / 255
    if capa.shape[:2] != N.shape[:2]:
        capa = cv2.resize(capa, (N.shape[1], N.shape[0]), interpolation=cv2.INTER_AREA)
    Lg = lum(capa[..., :3])
    ok = (aN > .99) & (capa[..., 3] > .98) & (Lg > .05)  # sin grifería negra
    zc = np.percentile(P[..., 2][ok & (N[..., 2] > .8)], 97)  # altura de la cubierta
    xs, ys_ = P[..., 0][ok], P[..., 1][ok]
    interior = (ok & (P[..., 2] < zc - .006) & (P[..., 0] > np.percentile(xs, .5) + .015)
                & (P[..., 0] < np.percentile(xs, 99.5) - .015) & (P[..., 1] > np.percentile(ys_, .5) + .015))
    srgb = lambda x: 12.92 * x if x <= .0031308 else 1.055 * x ** (1 / 2.4) - .055
    caras = {'fondo': N[..., 2] > .8, 'pared_lateral_+x': N[..., 0] > .6, 'pared_lateral_-x': N[..., 0] < -.6,
             'pared_del_fondo': N[..., 1] < -.6, 'pared_del_frente': N[..., 1] > .6}
    med = {k: round(srgb(float(np.median(Lg[interior & m]))), 3) for k, m in caras.items()
           if (interior & m).sum() >= UMBRALES['B3_min_px_cara']}
    v = list(med.values())
    c3 = (max(v) - min(v)) / max(v) if len(v) >= 2 else 0.0
    res['B3_volumen_de_la_poceta'] = {'caras_srgb': med, 'contraste': round(c3, 3),
                                      'estado': 'OK' if c3 >= UMBRALES['B3_contraste_caras_min'] else 'FALLA'}

estados = [v['estado'] for v in s1.values()] + [res[k]['estado'] for k in res if k != 'S1_sombra_sobre_decoracion']
res['resultado'] = 'FALLA' if 'FALLA' in estados else 'OK'
res['umbrales'] = {k: list(v) if isinstance(v, tuple) else v for k, v in UMBRALES.items()}
dst = A / 'revision'
dst.mkdir(exist_ok=True)
(dst / f'sombras-brillos-{AMB}.json').write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding='utf-8')
sup = (placa * 0.6 * 255).astype(np.uint8)
sup[..., 0] = np.maximum(sup[..., 0], (sombra * 255).astype(np.uint8) // 2)
sup[falla_px] = (255, 0, 0)
Image.fromarray(sup).save(dst / f'sombras-brillos-{AMB}.png')
print(json.dumps(res, indent=1, ensure_ascii=False))
sys.exit(0 if res['resultado'] == 'OK' else 1)
