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


def pintar_tapon(capa, cfg):
    """Tapón de desagüe sobre el fondo visible de la poceta, con la geometría 3D del render
    (`capas/geometria/lavamanos-<id>-posicion|normal.png`): un disco del diámetro real del tapón, apoyado en
    el fondo justo detrás del borde frontal que lo tapa desde esta cámara. Color: la grifería de la misma capa
    (mediana de sus píxeles oscuros), modulado por la luz que recibe el fondo (manchas de sol incluidas);
    acabado mate: aro apenas más claro atrás y junta oscura alrededor."""
    g = A / 'capas/geometria'
    pos = cv2.imread(str(g / f'lavamanos-{LID}-posicion.png'), cv2.IMREAD_UNCHANGED).astype(np.float64) / 65535
    nor = cv2.imread(str(g / f'lavamanos-{LID}-normal.png'), cv2.IMREAD_UNCHANGED).astype(np.float64) / 65535
    assert pos.shape[:2] == capa.shape[:2], 'la geometría auxiliar no coincide con la capa'
    P = pos[..., 2::-1] - [.5, .74, 0]                     # mundo (m), codificación de geometria_aux()
    Nz = nor[..., 0] * 2 - 1
    vis = (pos[..., 3] > .99) & (capa[..., 3] > .99) & (Nz > .9)
    r = cfg['diametro_mm'] / 2000
    xc = cfg['x_m']
    zz = P[..., 2][vis & (np.abs(P[..., 0] - xc) < 2 * r)]
    fondo = vis & (P[..., 2] < np.percentile(zz, 5) + .04)  # fondo de la poceta (no la cubierta)
    yf = [P[..., 1][fondo & (np.abs(P[..., 0] - x) < .002)].min() for x in np.linspace(xc - r, xc + r, 9)]
    # Centro: se corre hacia atrás desde el borde visible hasta que el disco entero se ve (su área visible
    # deja de crecer) y se agrega la holgura; así el contorno es la elipse completa, sin el corte recto del
    # borde frontal que lo tapa.
    yy = np.arange(min(yf) + r * .5, max(yf) + r * 3, .001)
    area = np.array([(fondo & (np.hypot(P[..., 0] - xc, P[..., 1] - y) < r)).sum() for y in yy])
    yc = float(yy[np.argmax(area >= .985 * area.max())]) + cfg.get('holgura_mm', 4) / 1000
    cerca = fondo & (np.hypot(P[..., 0] - xc, P[..., 1] - yc) < r * 3)
    zc = float(np.median(P[..., 2][cerca & (np.hypot(P[..., 0] - xc, P[..., 1] - yc) < r * 1.2)]))
    d = np.hypot(P[..., 0] - xc, P[..., 1] - yc) - r        # distancia (m) al borde del tapón
    px = float(np.median(np.hypot(*np.gradient(P[..., 0])) + np.hypot(*np.gradient(P[..., 1]))))  # m por px
    # Visibilidad del fondo con borde suave: el corte del borde frontal de la poceta (que tapa la parte de
    # adelante del tapón: en el Oslo 48x38 se ven solo ~4 cm de fondo y el tapón mide 62 mm) sin escalones.
    fsua = cv2.GaussianBlur(fondo.astype(np.float32), (0, 0), .8) * (capa[..., 3] > .99)
    cob = np.clip(.5 - d / px, 0, 1) * fsua                # cobertura con antialias
    junta = np.clip(1 - np.abs(d - .0012) / .0012, 0, 1) * fsua * (1 - cob)
    aro = np.clip(1 - np.abs(d + .0015) / .0015, 0, 1) * cob * ((P[..., 1] - yc) > 0)
    L = lin(capa[..., :3])
    luz = L / max(1e-4, float(np.median(L[cerca].mean(1))))  # luz relativa del fondo (sol y sombra)
    luz = np.clip(luz, .5, 2.2)
    gri = (capa[..., 3] > .99) & (L.mean(2) < lin(np.float32(.25)))
    cg = np.median(L[gri], 0)                              # tono de la grifería en esta capa
    t = cg * luz * (1 + 1.2 * aro[..., None])
    out = capa.copy()
    L2 = L * (1 - .45 * junta[..., None])                  # sombra de la junta en la porcelana
    L2 = L2 * (1 - cob[..., None]) + t * cob[..., None]
    out[..., :3] = srgb(L2)
    return out, {'diametro_mm': cfg['diametro_mm'], 'centro_m': [round(xc, 4), round(yc, 4), round(zc, 4)],
                 'px_visibles': int((cob > .5).sum()), 'color_griferia_srgb': [int(v) for v in srgb(cg) * 255]}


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
# Desagüe (flujo 87890707: el tapón lleva el color y la textura de la grifería). `desague.json` en la carpeta
# de la pieza: `borrar_ia` (elipse en px del lienzo) quita el desagüe que la IA dibujó donde el 3D no lo
# tiene, para que la re-iluminación no deje su rastro; `tapon` pinta después el tapón en el fondo visible.
DES = json.loads((D / 'desague.json').read_text(encoding='utf-8')) if (D / 'desague.json').exists() else {}
if DES.get('borrar_ia'):
    e = DES['borrar_ia']
    mb = np.zeros((H, W), np.uint8)
    cv2.ellipse(mb, tuple(map(int, e['centro'])), tuple(map(int, e['semiejes'])), e.get('angulo', 0), 0, 360, 255, -1)
    ia = cv2.inpaint((np.clip(ia, 0, 1) * 255).astype(np.uint8), mb, 6, cv2.INPAINT_TELEA).astype(np.float32) / 255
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
# --brillo k (indicador B2, validar-sombras-brillos-v5.py): curva lineal y = k·x / (1 + (k-1)·x), que sube los
# medios y deja el blanco en 1 (no quema brillos). Solo en la cerámica: el peso sube con la luminancia (0,04-0,12
# lineal), así la grifería y el tapón negros no se aclaran. Oslo 63x48 con tapón en su sitio real (2026-12-14): k = 1,18 da B2 1,81, IA-2 2,97 (≤3) y 0,97 % saturado (≤1 %); k = 1,2 pasa de IA-2 3 y k = 1,16 no llega a B2 1,8.
K_BRILLO = float(arg('--brillo', '1'))
if K_BRILLO != 1:
    y = lin(bas2[..., :3])
    w = np.clip(((y @ np.float32([.2126, .7152, .0722])) - .04) / .08, 0, 1)[..., None]
    w = w * w * (3 - 2 * w)
    bas2[..., :3] = srgb(y + w * (y * K_BRILLO / (1 + (K_BRILLO - 1) * y) - y))
    inf['brillo_k'] = K_BRILLO
if DES.get('tapon'):
    bas2, inf['desague'] = pintar_tapon(bas2, DES['tapon'])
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
