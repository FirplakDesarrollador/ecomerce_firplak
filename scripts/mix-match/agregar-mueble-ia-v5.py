"""Agrega un mueble × acabado a la Opción F (escena v5) con el pase fotorrealista por capas (flujo 87890707).

  1. Render 3D:  blender -b -P scripts/modelos-3d/render-capas-v5.py -- muebles --solo <id> --acabado <ac>
                 blender -b -P scripts/modelos-3d/render-capas-v5.py -- sombras --solo moderno:<id>
  2. python scripts/mix-match/agregar-mueble-ia-v5.py preparar <id> [--acabado soder] [--lavamanos oslo]
     Escena publicada (fondo IA) + sombra 3D + mueble 3D + lavamanos IA publicado →
     generados/chatgpt-piloto/muebles/<id>-<ac>/entrada.png. Se edita en ChatGPT Image con la maestra
     aceptada como referencia → ia.png.
  3. python scripts/mix-match/agregar-mueble-ia-v5.py procesar <id> [--acabado soder] [--publicar]
     - Mueble: re-iluminado con el cociente IA/entrada por canal (σ3), normalizado por su mediana (el acabado
       de catálogo manda; de la IA vienen la luz cálida, las manchas de sol y el contacto). La luz se mide a
       >8 px del lavamanos.
     - Sombra: cociente IA / fondo publicado (normalizado por su mediana lejos del producto), solo oscurecer,
       solo pared y piso, dentro de la envolvente de la sombra 3D; contacto 3D con caída suave ≤0,45.
     - IA-5 halo de borde: la sombra a 1-6 px del producto no puede ser más clara que a 12-24 px en tramos de 151 px (≤0,20);
       si falla no publica (--forzar para publicar igual).
     Con --publicar agrega capa, sombra, info del mueble y los cruces del catálogo con los lavamanos ya
     publicados. Las demás capas no cambian.
  Modelo de imagen: por defecto Higgsfield `gpt_image_2_6` (high, 2k, 3:2; gasta créditos, confirmar antes);
  si no hay acceso a Higgsfield, pedir al usuario acceso a su ChatGPT (ChatGPT Image, mismo modelo base).
"""
import hashlib, io, json, sys
from pathlib import Path
import numpy as np, cv2
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / 'assets-fuente/generativo-63x48/ambientes-v5'
PUB = ROOT / 'public/images/muebles/capas-63x48-v5'
MAN = PUB / 'manifest.json'
CAT = json.loads((ROOT / 'scripts/mix-match/catalogo-mix-match.json').read_text(encoding='utf-8'))
modo, MID = sys.argv[1], sys.argv[2]
def arg(n, d): return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
AC, LAV, AMB = arg('--acabado', 'soder'), arg('--lavamanos', 'oslo'), 'moderno'
D = A / 'generados/chatgpt-piloto/muebles' / f'{MID}-{AC}'; D.mkdir(parents=True, exist_ok=True)
man = json.loads(MAN.read_text(encoding='utf-8'))
W, H = 1800, 1200
f = man['product_frame']; FX, FY, FS, RES = f['x'], f['y'], f['width'], f['resolution']
gb = lambda x, s: cv2.GaussianBlur(x, (0, 0), s).reshape(x.shape)
W3 = np.array([.2126, .7152, .0722], np.float32)


def pub(src, m='RGBA'): return np.asarray(Image.open(PUB / Path(src).name).convert(m), np.float32) / 255
def lin(x): return np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)
def srgb(x): x = np.clip(x, 0, 1); return np.where(x <= .0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - .055)
def a_lienzo(c):
    s = FS / RES; return cv2.warpAffine(c, np.float32([[s, 0, FX], [0, s, FY]]), (W, H), flags=cv2.INTER_AREA, borderValue=0)
def a_capa(i):
    s = RES / FS; return cv2.warpAffine(i, np.float32([[s, 0, -FX * s], [0, s, -FY * s]]), (RES, RES), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
def sobre(b, c): a = c[..., 3:4]; return b * (1 - a) + c[..., :3] * a
def u8(x): return Image.fromarray((np.clip(x, 0, 1) * 255 + .5).astype(np.uint8))
def gris(x): return cv2.cvtColor((np.clip(x, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
def lab(x): return cv2.cvtColor((np.clip(x, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2LAB).astype(np.float32) * [100 / 255, 1, 1] - [0, 128, 128]
def mascara(n): return np.asarray(Image.open(A / f'mascaras/{AMB}-{n}.png').convert('RGBA'), np.float32)[..., 3] / 255


def sombra_3d():
    """Oscurecimiento 3D = 1 - luz(con mueble)/luz(vacío) de las pasadas -luz (como publicar-capas-v5)."""
    def leer(r):
        x = cv2.imread(str(r), cv2.IMREAD_UNCHANGED).astype(np.float32) / 65535
        return (x[..., 2::-1] @ W3) / np.maximum(x[..., 3], 1e-4), x[..., 3]
    con, a_con = leer(A / f'capas/sombra-{AMB}-{MID}-luz.png')
    sin, _ = leer(A / f'capas/sombra-{AMB}-vacio-luz.png')
    inc = np.clip((1 - np.clip(con / np.maximum(sin, 1e-5), 0, 1) - .01) / .99, 0, 1)
    hueco = a_con < .5; inc[hueco] = 0
    for _ in range(12):
        inc = np.where(hueco, np.maximum(inc, cv2.dilate(inc, np.ones((5, 5), np.uint8))), inc)
    inc[sin < 1e-4] = 0
    s = np.zeros((H, W, 4), np.float32); s[..., 3] = inc
    return s


amb = next(e for e in man['environments'] if e['id'] == AMB)
fondo = pub(amb['src'], 'RGB')
s3d = sombra_3d()
cab = np.asarray(Image.open(A / f'capas/{MID}-{AC}-cerrado.png').convert('RGBA'), np.float32) / 255
cab_c = a_lienzo(cab)
bas_c = a_lienzo(pub(man['basins'][LAV]['src']))
# Sombra de la entrada: la sombra IA ya aprobada de un mueble de la misma huella (--sombra-ref, p. ej.
# vitelli para tiziano: misma caja, IoU 0,92). La sombra 3D cruda es más dura que la escena aprobada y
# arrastraba a la IA; la 3D solo define la envolvente y el contacto.
REF = arg('--sombra-ref', None)
s_ent = pub(amb['shadows'][REF]) if REF else s3d
entrada = sobre(sobre(sobre(fondo, s_ent), cab_c), bas_c)

if modo == 'preparar':
    u8(entrada).save(D / 'entrada.png'); print('ENTRADA', D / 'entrada.png'); sys.exit(0)

ia = np.asarray(Image.open(D / arg('--ia', 'ia.png')).convert('RGB').resize((W, H), Image.Resampling.LANCZOS), np.float32) / 255
inf = {}
x0, y0, x1, y1 = int(FX), int(FY), int(FX + FS), int(FY + FS)
(dx, dy), _ = cv2.phaseCorrelate(gris(entrada)[y0:y1, x0:x1], gris(ia)[y0:y1, x0:x1])
ia = cv2.warpAffine(ia, np.float32([[1, 0, -dx], [0, 1, -dy]]), (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
inf['registro_px'] = [round(dx, 2), round(dy, 2)]
zonas = []
for j in range(3):
    for i in range(3):
        sl = np.s_[j * H // 3:(j + 1) * H // 3, i * W // 3:(i + 1) * W // 3]
        (zx, zy), _ = cv2.phaseCorrelate(gris(entrada)[sl], gris(ia)[sl]); zonas.append(round(float(np.hypot(zx, zy)), 2))
inf['IA1_zonas_px'] = zonas
vis_cab = ((cab_c[..., 3] > .5) & (bas_c[..., 3] < .5)).astype(np.uint8)
borde = (vis_cab - cv2.erode(vis_cab, np.ones((3, 3), np.uint8))) > 0
bia = cv2.Canny(cv2.GaussianBlur(gris(ia).astype(np.uint8), (5, 5), 0), 20, 60) > 0
dia = cv2.distanceTransform((~bia).astype(np.uint8), cv2.DIST_L2, 3)
inf['IA1_silueta_mueble_p90_px'] = round(float(np.percentile(dia[borde], 90)), 2)

# Mueble re-iluminado
d_lav = cv2.distanceTransform((bas_c[..., 3] < .5).astype(np.uint8), cv2.DIST_L2, 5)
m = cv2.erode((vis_cab * (d_lav > 8)).astype(np.uint8), np.ones((7, 7), np.uint8)).astype(np.float32)[..., None]
# Luz en luminancia a σ3 (manchas de sol) y color de la luz a σ12 (calidez general). Por canal a σ3 la
# IA dejaba franjas naranjas y azules en los bordes de las manchas (Tiziano, costado izquierdo).
def _cociente(sigma, por_canal):
    den = gb(m, sigma) + 1e-6
    a, b = lin(ia), lin(entrada)
    if not por_canal:
        a, b = (a @ W3)[..., None], (b @ W3)[..., None]
    return (gb(a * m, sigma) / den + 1e-4) / (gb(b * m, sigma) / den + 1e-4)
r_lum = _cociente(3, False)
r_col = _cociente(12, True); r_col = r_col / ((r_col * W3).sum(2, keepdims=True) + 1e-6)
r = r_lum * r_col
r = r / np.median(r[m[..., 0] > 0], axis=0)
r = np.clip(r, .55, 1.8) * m + (1 - m)
r = np.where(m > 0, r, gb((r - 1) * m, 4) / (gb(m, 4) + 1e-6) + 1).astype(np.float32)
cab2 = cab.copy(); cab2[..., :3] = srgb(lin(cab[..., :3]) * a_capa(r).reshape(RES, RES, 3))
cab2_c = a_lienzo(cab2)

# Sombra IA
prod = ((cab_c[..., 3] + bas_c[..., 3]) > .5).astype(np.uint8)
dist = cv2.distanceTransform(1 - prod, cv2.DIST_L2, 5)
env = (cv2.dilate((s3d[..., 3] > .02).astype(np.uint8), np.ones((31, 31), np.uint8)) > 0) | (dist <= 20)
deco = np.zeros((H, W), np.float32)
for mk in ('apliques', 'espejo', 'planta', 'repisa', 'ventana', 'toallero'):
    deco = np.maximum(deco, mascara(mk))
deco = cv2.dilate(deco, np.ones((5, 5), np.uint8))
lm, lf = lin(ia) @ W3, lin(fondo) @ W3
lejos = (~(cv2.dilate(env.astype(np.uint8), np.ones((61, 61), np.uint8)) > 0)) & (deco < .5)
k_tono = float(np.median(lm[lejos] / np.maximum(lf[lejos], 1e-4)))
inf['tono_ia_vs_fondo'] = round(k_tono, 3)
envf = gb(env.astype(np.float32), 8) * (dist > 0)
# La silueta de la IA no coincide al píxel con la 3D (Tiziano: ~4 px a la izquierda). Su madera clara en
# esa franja se leía como "pared sin sombra" y dejaba un halo claro pegado al borde. El cociente se mide a
# >8 px del producto y la franja se rellena desde afuera (promedio normalizado); el contacto lo da el 3D.
fuera = (dist > 8).astype(np.float32)
rs = (gb(lm * fuera, 2.5) / k_tono + 1e-4) / (gb(lf * fuera, 2.5) + 1e-4)
_pf = gb(fuera, 6) + 1e-6
rs = np.where(fuera > 0, rs, gb(rs * fuera, 6) / _pf)
a_ia = np.clip(1 - np.clip(rs, 0, 1) ** (1 / 2.4), 0, .85) * envf * (1 - deco)
toalla = mascara('toallero')
caida = np.clip((8 - dist) / 6, 0, 1) ** 1.5
a_3d = np.minimum(gb(s3d[..., 3], 1.5) * caida, .45) * (1 - cv2.dilate(toalla, np.ones((5, 5), np.uint8)))
sombra = np.zeros((H, W, 4), np.float32); sombra[..., 3] = np.maximum(a_ia, a_3d)

final = sobre(sobre(sobre(fondo, sombra), cab2_c), bas_c)
mk = vis_cab > 0
dE = lambda a, b, mm: float(np.linalg.norm(lab(a) - lab(b), axis=2)[mm].mean())
inf['IA2_dE_mueble'] = {'final_vs_ia': round(dE(final, ia, mk), 2), 'entrada_vs_ia': round(dE(entrada, ia, mk), 2)}
zs = (envf > .3) & (dist > 3) & (deco < .5)
inf['IA2_dE_zona_sombra'] = {'final_vs_ia': round(dE(final, ia, zs), 2), 'entrada_vs_ia': round(dE(entrada, ia, zs), 2)}
L = gris(final); yy, xx = np.mgrid[0:H, 0:W]; t5 = cv2.dilate(toalla, np.ones((5, 5), np.uint8)) > .5
inf['S3_contacto'] = {}
for lado, sel in {'izq': xx < int(FX) + 150, 'der': xx > int(FX + FS) - 150}.items():
    c = sel & (dist >= 1) & (dist <= 8) & (yy < 1000) & ~t5; l = sel & (dist >= 25) & (dist <= 45) & (yy < 1000) & ~t5
    inf['S3_contacto'][lado] = round(float(1 - L[c].mean() / L[l].mean()), 3)
# IA-5 Halo de borde (10/12/2026): la sombra pegada al producto (1-6 px) no puede ser más clara que la de
# 12-24 px en el mismo tramo de borde (ventana de 151 px: una mancha de sol real es local, un halo recorre el
# borde). Tiziano con halo 0,40; corregido 0,12; Vitelli aprobado 0,14 (sol real junto al borde).
# Umbral 0,20: bloquea --publicar salvo --forzar.
def halo_borde(a, dist, excluir):
    ok = (excluir < .5) & (np.mgrid[0:H, 0:W][0] < 1150)
    b = (ok & (dist >= 1) & (dist <= 6)).astype(np.float32); rf = (ok & (dist >= 12) & (dist <= 24)).astype(np.float32)
    bx = lambda x: cv2.boxFilter(x, -1, (151, 151), normalize=False)
    nb, nr = bx(b), bx(rf)
    ab, ar = bx(a * b) / np.maximum(nb, 1), bx(a * rf) / np.maximum(nr, 1)
    h = np.where((nb > 151) & (nr > 151) & (ar > .08), ar - ab, 0)
    y, x = np.unravel_index(int(np.argmax(h)), h.shape)
    return round(float(h.max()), 3), [int(x), int(y)]
inf['IA5_halo_borde'], inf['IA5_halo_donde_px'] = halo_borde(sombra[..., 3], dist, deco)
inf['IA5_estado'] = 'OK' if inf['IA5_halo_borde'] <= .20 else 'FALLA'
Image.fromarray((np.clip(cab2, 0, 1) * 255 + .5).astype(np.uint8), 'RGBA').save(D / f'{MID}-{AC}-cerrado-ia.png')
Image.fromarray((np.clip(sombra, 0, 1) * 255 + .5).astype(np.uint8), 'RGBA').save(D / f'sombra-{AMB}-{MID}-ia.png')
u8(final).save(D / 'final.png')
bb = cv2.boundingRect(cv2.dilate(prod, np.ones((121, 121), np.uint8)))
t = [u8(x).crop((bb[0], bb[1], bb[0] + bb[2], bb[1] + bb[3])) for x in (entrada, ia, final)]
hoja = Image.new('RGB', (t[0].width * 3 + 20, t[0].height), 'white')
for k, x in enumerate(t): hoja.paste(x, (k * (x.width + 10), 0))
hoja.save(D / 'comparacion-entrada-ia-final.png')
(D / 'medicion.json').write_text(json.dumps(inf, indent=1), encoding='utf-8')
print(json.dumps(inf, indent=1))

if '--publicar' in sys.argv and inf['IA5_estado'] == 'FALLA' and '--forzar' not in sys.argv:
    sys.exit(f"NO SE PUBLICA: IA-5 halo de borde {inf['IA5_halo_borde']} > 0,20 en {inf['IA5_halo_donde_px']} (revisar la sombra junto al borde; --forzar para publicar igual)")
if '--publicar' in sys.argv:
    def publicar(ruta, nombre):
        buf = io.BytesIO(); Image.open(ruta).save(buf, 'WEBP', lossless=True, quality=94, method=6)
        dat = buf.getvalue(); dst = PUB / f'{nombre}.{hashlib.sha256(dat).hexdigest()[:12]}.webp'
        if not dst.exists(): dst.write_bytes(dat)
        return '/images/muebles/capas-63x48-v5/' + dst.name
    capa = D / f'{MID}-{AC}-cerrado-ia.png'
    man['cabinets'].setdefault(MID, {})[AC] = {'cerrado': {'src': publicar(capa, f'v5-{MID}-{AC}-cerrado'),
                                                           'bounds': list(Image.open(capa).getbbox())}}
    amb['shadows'][MID] = publicar(D / f'sombra-{AMB}-{MID}-ia.png', f'v5-sombra-{AMB}-{MID}')
    mc = next(x for x in CAT['muebles'] if x['id'] == MID)
    man['cabinet_info'][MID] = {k: mc[k] for k in ('nombre', 'descripcion', 'medida')}
    man.setdefault('piloto_ia_muebles', {})[f'{MID}-{AC}'] = {'medicion': inf, 'entrada': (D / 'entrada.png').relative_to(ROOT).as_posix()}
    nuevos = [c for c in CAT['cruces'] if c['mueble'] == MID and c['acabado'] == AC and c['lavamanos'] in man['basins']]
    clave = lambda c: (c['mueble'], c['lavamanos'], c['acabado'], c['estado'])
    hay = {clave(c) for c in man['verified_combinations']}
    for c in nuevos:
        if clave(c) not in hay:
            man['verified_combinations'].append({k: c[k] for k in ('mueble', 'lavamanos', 'acabado', 'estado', 'fuente')}); hay.add(clave(c))
    MAN.write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding='utf-8')
    print('PUBLICADO', man['cabinets'][MID][AC]['cerrado']['src'], amb['shadows'][MID], [c['lavamanos'] for c in nuevos])
