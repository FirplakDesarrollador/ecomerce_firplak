"""Agrega un lavamanos a la Opción F (escena v5) con el pase fotorrealista por capas (flujo 87890707).

  1. Render 3D:  blender -b -P scripts/modelos-3d/render-capas-v5.py -- lavamanos --solo <id>
  2. python scripts/mix-match/agregar-lavamanos-ia-v5.py preparar <id> [--mueble vitelli] [--acabado soder]
     (Medida nueva sin mueble publicado, p. ej. 48x38: antes `publicar-3d <id>` publica la capa 3D sin
     cruces para que agregar-mueble-ia-v5.py la use en su entrada; luego mueble IA y después este paso.)
     Compone la escena publicada (fondo IA + sombra IA + mueble re-iluminado) con el lavamanos 3D:
     generados/chatgpt-piloto/lavamanos/<id>/entrada.png. Se edita en ChatGPT Image con la maestra
     aceptada (v2/maestra-B-1800.png) como referencia de luz y texturas → ia.png en la misma carpeta.
  3. python scripts/mix-match/agregar-lavamanos-ia-v5.py procesar <id> [--sigma 1.2] [--publicar]
     Registra ia.png contra la entrada, mide deriva (IA-1), bordes internos y ΔE (IA-2), y re-ilumina la
     capa 3D con el cociente de luz IA/entrada (por canal, solo en el interior, borde por promedio): la
     forma y la silueta siguen siendo las del 3D. Con --publicar agrega la capa y el cruce
     <mueble>+<id> (fuente del catálogo) al manifiesto v5. Las demás capas no cambian.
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
modo, LID = sys.argv[1], sys.argv[2]
def arg(n, d): return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
MUEBLE, ACABADO, AMB = arg('--mueble', 'vitelli'), arg('--acabado', 'soder'), 'moderno'
D = A / 'generados/chatgpt-piloto/lavamanos' / LID; D.mkdir(parents=True, exist_ok=True)
man = json.loads(MAN.read_text(encoding='utf-8'))
W, H = 1800, 1200
f = man['product_frame']; FX, FY, FS, RES = f['x'], f['y'], f['width'], f['resolution']
gb = lambda x, s: cv2.GaussianBlur(x, (0, 0), s).reshape(x.shape)


def ficha(lid, capa):
    """Entrada del manifiesto para un lavamanos (nombre, forma y medida del catálogo)."""
    lc = next(l for l in CAT['lavamanos'] if l['id'] == lid)
    e = {'nombre': lc['nombre'], 'forma': lc['forma'], 'faucet': 'Negro', 'bounds': list(Image.open(capa).getbbox())}
    if lc.get('medida'):
        e['medida'] = lc['medida']
    return e


def webp(ruta):
    buf = io.BytesIO(); Image.open(ruta).save(buf, 'WEBP', lossless=True, quality=94, method=6)
    dat = buf.getvalue(); dst = PUB / f'v5-lavamanos-{LID}.{hashlib.sha256(dat).hexdigest()[:12]}.webp'
    if not dst.exists(): dst.write_bytes(dat)
    return '/images/muebles/capas-63x48-v5/' + dst.name


if modo == 'publicar-3d':
    # Capa 3D sin cruces: no se ofrece en la web (lavamanosDe exige cruce verificado) hasta el paso IA.
    capa = A / f'capas/lavamanos-{LID}.png'
    man['basins'][LID] = {'src': webp(capa), **ficha(LID, capa)}
    MAN.write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding='utf-8')
    print('PUBLICADO 3D', man['basins'][LID]); sys.exit(0)


def pub(src, modo_='RGBA'): return np.asarray(Image.open(PUB / Path(src).name).convert(modo_), np.float32) / 255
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


amb = next(e for e in man['environments'] if e['id'] == AMB)
fondo = pub(amb['src'], 'RGB')
sombra = pub(amb['shadows'][MUEBLE])
cab_c = a_lienzo(pub(man['cabinets'][MUEBLE][ACABADO]['cerrado']['src']))
bas = np.asarray(Image.open(A / f'capas/lavamanos-{LID}.png').convert('RGBA'), np.float32) / 255
bas_c = a_lienzo(bas)
entrada = sobre(sobre(sobre(fondo, sombra), cab_c), bas_c)

if modo == 'preparar':
    u8(entrada).save(D / 'entrada.png')
    print('ENTRADA', D / 'entrada.png')
    sys.exit(0)

# ---- procesar -------------------------------------------------------------------------------------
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
vis = (bas_c[..., 3] > .5).astype(np.uint8)
# IA-1 silueta: borde 3D del lavamanos → borde más cercano en la IA
borde3d = (vis - cv2.erode(vis, np.ones((3, 3), np.uint8))) > 0
bia = cv2.Canny(cv2.GaussianBlur(gris(ia).astype(np.uint8), (5, 5), 0), 20, 60) > 0
dia = cv2.distanceTransform((~bia).astype(np.uint8), cv2.DIST_L2, 3)
inf['IA1_silueta_p90_px'] = round(float(np.percentile(dia[borde3d], 90)), 2)
# Bordes internos: bordes del 3D dentro del lavamanos que la IA conserva (p90) y bordes que inventa
interior = cv2.erode(vis, np.ones((9, 9), np.uint8)) > 0
b3 = (cv2.Canny(cv2.GaussianBlur(gris(entrada).astype(np.uint8), (5, 5), 0), 20, 60) > 0) & interior
d3 = cv2.distanceTransform((~(cv2.Canny(cv2.GaussianBlur(gris(entrada).astype(np.uint8), (5, 5), 0), 20, 60) > 0)).astype(np.uint8), cv2.DIST_L2, 3)
inf['bordes_internos_3D_en_IA_p90_px'] = round(float(np.percentile(dia[b3], 90)), 2) if b3.any() else None
nuevos = bia & interior & (d3 > 4)
inf['bordes_internos_nuevos_frac'] = round(float(nuevos.sum() / max(1, (bia & interior).sum())), 3)

# Re-iluminación (método v3 validado con Oslo)
sigma = float(arg('--sigma', '1.2'))
m = cv2.erode(vis, np.ones((7, 7), np.uint8)).astype(np.float32)[..., None]
den = gb(m, sigma) + 1e-6
r = (gb(lin(ia) * m, sigma) / den + 1e-4) / (gb(lin(entrada) * m, sigma) / den + 1e-4)
r = np.clip(r, .55, 1.8) * m + (1 - m)
r = np.where(m > 0, r, gb((r - 1) * m, 4) / (gb(m, 4) + 1e-6) + 1).astype(np.float32)
bas2 = bas.copy(); bas2[..., :3] = srgb(lin(bas[..., :3]) * a_capa(r).reshape(RES, RES, 3))
final = sobre(sobre(sobre(fondo, sombra), cab_c), a_lienzo(bas2))
mk = vis > 0
dE = lambda a, b: float(np.linalg.norm(lab(a) - lab(b), axis=2)[mk].mean())
inf['IA2_dE_lavamanos'] = {'final_vs_ia': round(dE(final, ia), 2), 'entrada_vs_ia': round(dE(entrada, ia), 2)}
# IA-4 costuras: banda 1-3 px fuera y dentro del borde, contra 5-8 px a cada lado
dfu = cv2.distanceTransform(1 - vis, cv2.DIST_L2, 5); dde = cv2.distanceTransform(vis, cv2.DIST_L2, 5)
L = gris(final)
cost = {}
for nom, d_ in (('fuera', dfu), ('dentro', dde)):
    b = (d_ >= 1) & (d_ <= 3); ref = (d_ >= 5) & (d_ <= 8)
    cost[nom] = round(float(L[b].mean() / L[ref].mean() - 1), 3)
inf['IA4_costura'] = cost
Image.fromarray((np.clip(bas2, 0, 1) * 255 + .5).astype(np.uint8), 'RGBA').save(D / f'lavamanos-{LID}-ia.png')
u8(final).save(D / 'final.png')
bb = cv2.boundingRect(cv2.dilate(vis, np.ones((61, 61), np.uint8)))
t = [u8(x).crop((bb[0], bb[1], bb[0] + bb[2], bb[1] + bb[3])) for x in (entrada, ia, final)]
hoja = Image.new('RGB', (t[0].width * 3 + 20, t[0].height), 'white')
for k, x in enumerate(t): hoja.paste(x, (k * (x.width + 10), 0))
hoja.save(D / 'comparacion-entrada-ia-final.png')
(D / 'medicion.json').write_text(json.dumps(inf, indent=1), encoding='utf-8')
print(json.dumps(inf, indent=1))

if '--publicar' in sys.argv:
    capa = D / f'lavamanos-{LID}-ia.png'
    man['basins'][LID] = {'src': webp(capa), **ficha(LID, capa),
                          'piloto_ia': {'medicion': inf, 'entrada': str((D / 'entrada.png').relative_to(ROOT).as_posix())}}
    cr = next(c for c in CAT['cruces'] if (c['mueble'], c['lavamanos'], c['acabado']) == (MUEBLE, LID, ACABADO))
    man['verified_combinations'] = [c for c in man['verified_combinations'] if (c['mueble'], c['lavamanos']) != (MUEBLE, LID)]
    man['verified_combinations'].append({k: cr[k] for k in ('mueble', 'lavamanos', 'acabado', 'estado', 'fuente')})
    MAN.write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding='utf-8')
    print('PUBLICADO', man['basins'][LID]['src'])
