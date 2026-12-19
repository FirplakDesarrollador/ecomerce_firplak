"""Acabado nuevo de un mueble ya publicado en la Opción F (escena v5) SIN un pase IA nuevo (flujo 87890707).

La capa IA publicada de un acabado base (p. ej. Soder) es el render 3D de ese acabado por un mapa de luz que
vino de la IA (agregar-mueble-ia-v5.py procesar: luminancia σ3 × color de la luz σ12, recortado a 0,55-1,8).
La geometría, la cámara y la escena son las mismas para todos los acabados, así que ese mapa se recupera
(capa publicada / render 3D del acabado base, en lineal y por canal) y se aplica al render 3D del acabado
nuevo. Ventajas: 0 créditos y las manchas de sol no cambian al cambiar de color en el configurador.
La sombra del mueble NO se toca (es de la geometría y la comparten todos sus acabados).

  python scripts/mix-match/heredar-luz-acabado-v5.py <mueble> --acabado nola [--base soder] [--lavamanos oslo] [--publicar]

Salidas en generados/chatgpt-piloto/muebles/<mueble>-<acabado>/: <mueble>-<acabado>-cerrado-ia.png,
final.png (escena publicada + sombra publicada + capa + lavamanos), comparacion-base-nuevo.png, medicion.json.
KPI de control: aplicar el mapa recuperado al render del acabado base debe reproducir la luz de la capa
publicada (ΔE76 medio ≤1 en medias locales σ3); el ΔE del acabado nuevo contra su render 3D sin luz IA se informa como referencia.
Con --publicar agrega la capa del mueble y los cruces del catálogo de ese acabado con los lavamanos ya
publicados. No cambia sombras ni otras capas.
"""
import hashlib, io, json, sys
sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path
import numpy as np, cv2
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / 'assets-fuente/generativo-63x48/ambientes-v5'
PUB = ROOT / 'public/images/muebles/capas-63x48-v5'
MAN = PUB / 'manifest.json'
CAT = json.loads((ROOT / 'scripts/mix-match/catalogo-mix-match.json').read_text(encoding='utf-8'))
MID = sys.argv[1]
def arg(n, d): return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
AC, BASE, LAV, AMB = arg('--acabado', None), arg('--base', 'soder'), arg('--lavamanos', 'oslo'), 'moderno'
# --base-luz <carpeta>: capa-*.png y render-*.png archivados del acabado base, cuando sus capas actuales cambiaron
# de veta (48x43, 2026-12-18) y ya no sirven para recuperar la luz IA. Permite --acabado igual a --base.
BASE_LUZ = arg('--base-luz', None)
assert AC and (AC != BASE or BASE_LUZ), 'falta --acabado (distinto de --base)'
D = A / 'generados/chatgpt-piloto/muebles' / f'{MID}-{AC}'; D.mkdir(parents=True, exist_ok=True)
man = json.loads(MAN.read_text(encoding='utf-8'))
W, H = 1800, 1200
f = man['product_frame']; FX, FY, FS, RES = f['x'], f['y'], f['width'], f['resolution']
# Muebles a piso (`a_piso_mm`): lienzo y recorte alargados hacia abajo (render-capas-v5.py), fondo con la franja
# igual que en agregar-mueble-ia-v5.py.
A_PISO = next(x for x in CAT['muebles'] if x['id'] == MID).get('a_piso_mm')
EX, RESY = (150, RES + 340) if A_PISO else (0, RES)
H += EX
ELEV = round((A_PISO - 800) * 37.32 / 60, 2) if A_PISO else 0.0  # px por mm proyectados en la tapa (encuadre-v5)
gb = lambda x, s: cv2.GaussianBlur(x, (0, 0), s).reshape(x.shape)


def lin(x): return np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)
def srgb(x): x = np.clip(x, 0, 1); return np.where(x <= .0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - .055)
def leer(p): return np.asarray(Image.open(p).convert('RGBA'), np.float32) / 255
def pub(src): return leer(PUB / Path(src).name)
def a_lienzo(c, dy=0.0):
    s = FS / RES; return cv2.warpAffine(c, np.float32([[s, 0, FX], [0, s, FY - dy]]), (W, H), flags=cv2.INTER_AREA, borderValue=0)
def sobre(b, c): a = c[..., 3:4]; return b * (1 - a) + c[..., :3] * a
def u8(x): return Image.fromarray((np.clip(x, 0, 1) * 255 + .5).astype(np.uint8))
def lab(x): return cv2.cvtColor((np.clip(x, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2LAB).astype(np.float32) * [100 / 255, 1, 1] - [0, 128, 128]


capa_base = pub(man['cabinets'][MID][BASE]['cerrado']['src'])
ren_base = leer(A / f'capas/{MID}-{BASE}-cerrado.png')
if BASE_LUZ:
    capa_base, ren_base = (leer(next((ROOT / BASE_LUZ).glob(f'{n}-*.png'))) for n in ('capa', 'render'))
ren_nuevo = leer(A / f'capas/{MID}-{AC}-cerrado.png')
inf = {'metodo': f'luz IA heredada de la capa publicada {BASE} (sin pase IA nuevo)',
       'capa_base': BASE_LUZ or man['cabinets'][MID][BASE]['cerrado']['src']}
assert (np.abs(ren_base[..., 3] - ren_nuevo[..., 3]) > .1).sum() == 0, 'el render del acabado nuevo no tiene la misma silueta que el base'

# Alineación de la capa publicada con el render actual (el Vitelli se re-ancló a 80 cm trasladando la capa IA).
(dx, dy), _ = cv2.phaseCorrelate(capa_base[..., 3], ren_base[..., 3])
inf['desfase_capa_vs_render_px'] = [round(dx, 2), round(dy, 2)]
if abs(dx) > .05 or abs(dy) > .05:
    capa_base = np.clip(cv2.warpAffine(capa_base, np.float32([[1, 0, -dx], [0, 1, -dy]]), (RES, RESY), flags=cv2.INTER_CUBIC, borderValue=0), 0, 1)
ok = ((ren_base[..., 3] > .99) & (capa_base[..., 3] > .99)).astype(np.uint8)
inter = ok.sum() / max(((ren_base[..., 3] > .5) | (capa_base[..., 3] > .5)).sum(), 1)
inf['iou_capa_vs_render'] = round(float(inter), 4)
m = cv2.erode(ok, np.ones((5, 5), np.uint8)).astype(np.float32)[..., None]

# ¿La capa publicada es el render 3D actual re-iluminado? (correlación del detalle fino, σ3). Tiziano y Básico:
# 0,95, la capa es render × luz y el cociente por píxel (σ1,5 contra el ruido de 8 bits) recupera la luz exacta.
# Vitelli: 0,43, la capa es la imagen IA del piloto trasladada a 80 cm (otra veta); un cociente por píxel copiaría
# esa veta, así que la luz es el cociente de medias locales a σ3 (igual que procesar en agregar-mueble-ia-v5).
g = lambda x: cv2.cvtColor((np.clip(x[..., :3], 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
hp = lambda x: x - cv2.GaussianBlur(x, (0, 0), 3)
corr = float(np.corrcoef(hp(g(capa_base))[m[..., 0] > 0], hp(g(ren_base))[m[..., 0] > 0])[0, 1])
inf['correlacion_detalle_capa_vs_render'] = round(corr, 3)
SIG = 1.5 if corr >= .9 else 3.0
inf['luz_por'] = 'cociente por píxel σ1,5' if SIG == 1.5 else 'cociente de medias locales σ3 (la capa base no es el render actual)'
if SIG == 1.5:
    r = np.clip(lin(capa_base[..., :3]) / np.maximum(lin(ren_base[..., :3]), 1e-4), .55, 1.8)
    r = gb(r * m, SIG) / (gb(m, SIG) + 1e-6)
else:
    media = lambda x: gb(x * m, SIG) / (gb(m, SIG) + 1e-6)
    r = np.clip(media(lin(capa_base[..., :3])) / np.maximum(media(lin(ren_base[..., :3])), 1e-4), .55, 1.8)
# Recorte como en procesar y relleno hacia el borde por promedio normalizado.
r = np.where(m > 0, r, gb((r - 1) * m, 6) / (gb(m, 6) + 1e-6) + 1).astype(np.float32)
r = np.clip(r, .55, 1.8)
inf['luz_pct_1_50_99'] = np.percentile(r[m[..., 0] > 0], [1, 50, 99], axis=0).round(3).tolist()

def aplicar(ren):
    out = ren.copy(); out[..., :3] = srgb(lin(ren[..., :3]) * r); return out

vis = (ren_base[..., 3] > .99) & (capa_base[..., 3] > .99)
de = lambda a, b, mk: float(np.linalg.norm(lab(a[..., :3]) - lab(b[..., :3]), axis=2)[mk].mean())
# Control de la luz: el render base con la luz recuperada contra la capa publicada, en medias locales σ3 (luz,
# no veta) y por píxel (informativo: en el Vitelli la veta publicada es otra).
control = aplicar(ren_base)
lp = lambda x: np.dstack([srgb(gb(lin(x[..., :3]) * vis[..., None], 3) / (gb(vis[..., None].astype(np.float32), 3) + 1e-6)), x[..., 3:]])
inf['control_dE_luz_sigma3'] = round(de(lp(control), lp(capa_base), vis), 2)
inf['control_dE_por_pixel'] = round(de(control, capa_base, vis), 2)
inf['control_estado'] = 'OK' if inf['control_dE_luz_sigma3'] <= 1 else 'FALLA'
# --suavizar N (acabados lisos, p. ej. Blanco cálido): el cociente trae un rastro tenue de la veta de la base. Se
# filtra con el render nuevo como guía (filtro guiado, radio N): borra la veta y respeta juntas, cantos y manijas.
SUAV = int(arg('--suavizar', '0'))
if SUAV:
    caja = lambda x: cv2.blur(x * m, (2 * SUAV + 1,) * 2).reshape(x.shape) / (cv2.blur(m, (2 * SUAV + 1,) * 2)[..., None] + 1e-6)
    gui = (lin(ren_nuevo[..., :3]) @ np.float32([.2126, .7152, .0722]))[..., None].astype(np.float32)
    mg, mr = caja(gui), caja(r)
    ka = (caja(gui * r) - mg * mr) / (caja(gui * gui) - mg * mg + 4e-4)
    r2 = caja(ka) * gui + caja(mr - ka * mg)
    r = np.clip(np.where(m > 0, r2, gb((r2 - 1) * m, 6) / (gb(m, 6) + 1e-6) + 1), .55, 1.8).astype(np.float32)
    inf['suavizado_guiado_px'] = SUAV
nuevo = aplicar(ren_nuevo)
inf['dE_nuevo_vs_render_3d'] = round(de(nuevo, ren_nuevo, vis), 2)
inf['dE_base_publicada_vs_render_3d'] = round(de(capa_base, ren_base, vis), 2)

Image.fromarray((np.clip(nuevo, 0, 1) * 255 + .5).astype(np.uint8), 'RGBA').save(D / f'{MID}-{AC}-cerrado-ia.png')
amb = next(e for e in man['environments'] if e['id'] == AMB)
fondo = pub(amb['src'])[..., :3]
if A_PISO:
    fondo = np.vstack([fondo, pub(amb['extension']['src'])[..., :3]])
sombra = pub(amb['shadows'][MID])
bas = a_lienzo(pub(man['basins'][LAV]['src']), ELEV)
finales = [sobre(sobre(sobre(fondo, sombra), a_lienzo(c)), bas) for c in (capa_base, nuevo)]
u8(finales[1]).save(D / 'final.png')
prod = (a_lienzo(ren_base)[..., 3] + bas[..., 3] > .5).astype(np.uint8)
bx, by, bw, bh = cv2.boundingRect(cv2.dilate(prod, np.ones((121, 121), np.uint8)))
t = [u8(x).crop((bx, by, bx + bw, by + bh)) for x in finales]
hoja = Image.new('RGB', (t[0].width * 2 + 10, t[0].height), 'white')
for k, x in enumerate(t): hoja.paste(x, (k * (x.width + 10), 0))
hoja.save(D / 'comparacion-base-nuevo.png')
(D / 'medicion.json').write_text(json.dumps(inf, indent=1, ensure_ascii=False), encoding='utf-8')
print(json.dumps(inf, indent=1, ensure_ascii=False))

if '--publicar' in sys.argv:
    if inf['control_estado'] != 'OK' and '--forzar' not in sys.argv:
        sys.exit(f"NO SE PUBLICA: el control de luz da ΔE {inf['control_dE_luz_sigma3']} > 1")
    capa = D / f'{MID}-{AC}-cerrado-ia.png'
    buf = io.BytesIO(); Image.open(capa).save(buf, 'WEBP', lossless=True, quality=94, method=6)
    dat = buf.getvalue(); dst = PUB / f'v5-{MID}-{AC}-cerrado.{hashlib.sha256(dat).hexdigest()[:12]}.webp'
    if not dst.exists(): dst.write_bytes(dat)
    man['cabinets'][MID][AC] = {'cerrado': {'src': '/images/muebles/capas-63x48-v5/' + dst.name,
                                            'bounds': list(Image.open(capa).getbbox()), 'luz_heredada_de': BASE} | ({'resolution_y': RESY} if A_PISO else {})}
    man.setdefault('piloto_ia_muebles', {})[f'{MID}-{AC}'] = {'medicion': inf, 'metodo': inf['metodo']}
    nuevos = [c for c in CAT['cruces'] if c['mueble'] == MID and c['acabado'] == AC and c['lavamanos'] in man['basins']]
    clave = lambda c: (c['mueble'], c['lavamanos'], c['acabado'], c['estado'])
    hay = {clave(c) for c in man['verified_combinations']}
    for c in nuevos:
        if clave(c) not in hay:
            man['verified_combinations'].append({k: c[k] for k in ('mueble', 'lavamanos', 'acabado', 'estado', 'fuente')}); hay.add(clave(c))
    MAN.write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding='utf-8')
    print('PUBLICADO', man['cabinets'][MID][AC]['cerrado']['src'], [c['lavamanos'] for c in nuevos])
