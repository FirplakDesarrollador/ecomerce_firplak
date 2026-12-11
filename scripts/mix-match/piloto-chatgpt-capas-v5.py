"""Piloto de la rama "Pase fotorrealista por capas" (flujo 87890707) con ChatGPT Image.

Entradas (generados/chatgpt-piloto/salidas): 1-maestra.png (combinación completa mejorada) y
2-fondo.png (placa vacía mejorada con la maestra como guía). Sale:
- fondo IA normalizado al lienzo 1800x1200,
- lavamanos RE-ILUMINADO con la maestra sin perder su resolución (1600) ni su forma:
  se toma de la IA solo la luz (cociente de luminancia lineal de la maestra contra el compuesto
  render, suavizado) y se aplica a la capa PBR. Por canal y sigma fino para traer reflejos y luz moteada.
- mueble: render PBR (la IA cambió el acabado; ver comentario abajo).
- sombra: sigue siendo la capa 3D publicada.
Mide IA-1 (alineación del fondo) e IA-2 (ΔE por máscara contra la maestra) y, con --publicar,
publica las capas en el manifiesto v5 (volver atrás: correr publicar-capas-v5.py).
"""
import hashlib, io, json, shutil, sys
from pathlib import Path
import numpy as np, cv2
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / 'assets-fuente/generativo-63x48/ambientes-v5'
P = A / 'generados/chatgpt-piloto'
PUB = ROOT / 'public/images/muebles/capas-63x48-v5'
MAN = PUB / 'manifest.json'
man = json.loads(MAN.read_text(encoding='utf-8'))
# Fuentes PBR: siempre las del manifiesto previo al piloto (si ya se publicó un piloto, el vigente trae capas IA)
BK = P / 'piloto/manifest-antes-del-piloto.json'
man_pbr = json.loads(BK.read_text(encoding='utf-8')) if BK.exists() else man
W, H = 1800, 1200
f = man['product_frame']; FX, FY, FS = f['x'], f['y'], f['width']; RES = f['resolution']

def rgba(src):
    return np.asarray(Image.open(PUB / Path(src).name).convert('RGBA'), dtype=np.float32) / 255
def lin(x): return np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)
def srgb(x): x = np.clip(x, 0, 1); return np.where(x <= .0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - .055)
def a_lienzo(capa):  # capa RES x RES -> lienzo (afín, sub-píxel)
    s = FS / RES; M = np.float32([[s, 0, FX], [0, s, FY]])
    return cv2.warpAffine(capa, M, (W, H), flags=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR, borderValue=0)
def a_capa(img):  # lienzo -> RES x RES
    s = RES / FS; M = np.float32([[s, 0, -FX * s], [0, s, -FY * s]])
    return cv2.warpAffine(img, M, (RES, RES), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
def sobre(base, capa):
    a = capa[..., 3:4]; return base * (1 - a) + capa[..., :3] * a
def norm(p): return np.asarray(Image.open(p).convert('RGB').resize((W, H), Image.Resampling.LANCZOS), dtype=np.float32) / 255

amb = man['environments'][0]; amb_pbr = man_pbr['environments'][0]
bg_old = np.asarray(Image.open(PUB / Path(amb_pbr['src']).name).convert('RGB'), dtype=np.float32) / 255
sombra = rgba(amb_pbr['shadows']['vitelli'])
cab = rgba(man_pbr['cabinets']['vitelli']['soder']['cerrado']['src'])
bas = rgba(man_pbr['basins']['oslo']['src'])
def arg(nombre, defecto):
    return sys.argv[sys.argv.index(nombre) + 1] if nombre in sys.argv else defecto
maestra = norm(P / arg('--maestra', 'salidas/1-maestra.png')); fondo = norm(P / arg('--fondo', 'salidas/2-fondo.png'))
SALIDA = arg('--salida', 'piloto')
cab_c, bas_c = a_lienzo(cab), a_lienzo(bas)
# Toalla (v2): la IA mueve su contorno (~6 px, S1 falla) e inventa estampados; se reinstala la toalla 3D
# de la placa (ajuste 3D aprobado) con el tono y la luz de baja frecuencia del fondo IA, y la franja donde
# sobresalía la toalla IA se rellena con la pared vecina.
if '--toalla-3d' in sys.argv:
    tm = np.asarray(Image.open(A / 'mascaras/moderno-toallero.png').convert('RGBA'), np.float32)[..., 3] / 255
    t_in = cv2.erode((tm > .5).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(np.float32)
    banda = ((cv2.dilate((tm > .02).astype(np.uint8), np.ones((15, 15), np.uint8)) > 0) & (tm < .5)).astype(np.uint8)
    f8 = (np.clip(fondo, 0, 1) * 255).astype(np.uint8)
    f8 = cv2.inpaint(f8, banda * 255, 6, cv2.INPAINT_TELEA)
    fondo_rel = f8.astype(np.float32) / 255
    _gb = lambda x, s_: cv2.GaussianBlur(x, (0, 0), s_).reshape(x.shape)
    m3 = t_in[..., None]
    r_t = (_gb(lin(fondo) * m3, 8) / (_gb(m3, 8) + 1e-6) + 1e-4) / (_gb(lin(bg_old) * m3, 8) / (_gb(m3, 8) + 1e-6) + 1e-4)
    r_t = np.where(m3 > 0, r_t, _gb((r_t - 1) * m3, 6) / (_gb(m3, 6) + 1e-6) + 1)
    toalla_3d = srgb(lin(bg_old) * np.clip(r_t, .4, 2.5))
    a_t = tm[..., None]
    fondo = fondo_rel * (1 - a_t) + toalla_3d * a_t
render = sobre(sobre(sobre(bg_old, sombra), cab_c), bas_c)
inf = {}

# IA-1 del fondo: alineación global y por zonas contra la placa publicada
g = lambda x: cv2.cvtColor((x * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
go, gf = g(bg_old), g(fondo)
(dx, dy), _ = cv2.phaseCorrelate(go, gf); inf['fondo_traslacion_global_px'] = [round(dx, 2), round(dy, 2)]
zon = []
for j in range(3):
    for i in range(3):
        sl = np.s_[j * H // 3:(j + 1) * H // 3, i * W // 3:(i + 1) * W // 3]
        (zx, zy), _ = cv2.phaseCorrelate(go[sl], gf[sl]); zon.append(round(float(np.hypot(zx, zy)), 2))
inf['fondo_desplazamiento_por_zona_px'] = zon

vis_bas = (bas_c[..., 3] > .5).astype(np.float32)
vis_cab = ((cab_c[..., 3] > .5) & (bas_c[..., 3] < .5)).astype(np.float32)
# v4: la luz del mueble se mide a >8 px del borde del lavamanos (el borde IA del lavamanos se corre 2-3 px
# y su blanco contaminaba la franja alta del costado); esa franja se rellena desde el interior.
_d_lav = cv2.distanceTransform((bas_c[..., 3] < .5).astype(np.uint8), cv2.DIST_L2, 5)
vis_cab = vis_cab * (_d_lav > 8)
# Re-iluminación de producto con la maestra (v2, 09/12/2026 tras revisión del usuario)
# 1) Registro sub-píxel de la maestra contra el render en el recorte de producto (la IA se corre ~1 px).
# 2) Cociente de luz medido SOLO en el interior de cada pieza (máscara erosionada 3 px): en el borde la
#    maestra mezcla blanco y madera y el cociente oscila; v1 lo extendía con dilatación (máximo) y
#    dejaba una costura clara punteada bajo el lavamanos.
# 3) El borde se rellena por convolución normalizada desde el interior (promedio, no máximo).
# 4) Mueble: por canal (trae el color cálido de la luz; en v2 solo-luminancia dejó la cara lateral gris), sigma 3 (quita la veta inventada por la IA) y ganancia global normalizada
#    por canal (mediana = 1) para que el acabado Soder siga siendo el de catálogo; conserva la luz relativa
#    (manchas de sol, contacto bajo el lavamanos) para que la luz no se corte en la costura.
gb = lambda x, s: cv2.GaussianBlur(x, (0, 0), s).reshape(x.shape)
x0p, y0p = int(FX), int(FY); x1p, y1p = int(FX + FS), int(FY + FS)
(rdx, rdy), _ = cv2.phaseCorrelate(g(render)[y0p:y1p, x0p:x1p], g(maestra)[y0p:y1p, x0p:x1p])
maestra_reg = cv2.warpAffine(maestra, np.float32([[1, 0, -rdx], [0, 1, -rdy]]), (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
inf['registro_maestra_px'] = [round(rdx, 2), round(rdy, 2)]
def cociente(vis, sigma, por_canal, normalizar):
    m = cv2.erode(vis, np.ones((7, 7), np.uint8))[..., None]
    ai, rf = lin(maestra_reg), lin(render)
    if not por_canal:
        w = np.array([.2126, .7152, .0722], np.float32)
        ai, rf = (ai @ w)[..., None], (rf @ w)[..., None]
    den = gb(m, sigma) + 1e-6
    r = (gb(ai * m, sigma) / den + 1e-4) / (gb(rf * m, sigma) / den + 1e-4)
    if normalizar:
        r = r / np.median(r[m[..., 0] > 0], axis=0)
    r = np.clip(r, 0.55, 1.8) * m + (1 - m)
    relleno = gb((r - 1) * m, 4) / (gb(m, 4) + 1e-6) + 1  # borde: promedio del interior cercano
    return np.where(m > 0, r, relleno).astype(np.float32)
def reiluminar(capa, vis, sigma, por_canal, normalizar=False):
    rc = a_capa(cociente(vis, sigma, por_canal, normalizar)).reshape(RES, RES, -1)
    out = capa.copy(); out[..., :3] = srgb(lin(capa[..., :3]) * rc)
    return out
bas2 = reiluminar(bas, vis_bas, 1.2, True)
cab2 = reiluminar(cab, vis_cab, 3.0, True, normalizar=True) if '--mueble-pbr' not in sys.argv else cab.copy()
# Sombra (v2): cociente maestra / fondo vacío (ambas IA, alineadas), solo oscurecer, dentro de la
# envolvente de la sombra 3D dilatada + banda de contacto; el 3D garantiza el contacto (≤6 px).
if '--sombra-ia' in sys.argv:
    prod = ((cab_c[..., 3] + bas_c[..., 3]) > .5).astype(np.uint8)
    dist = cv2.distanceTransform(1 - prod, cv2.DIST_L2, 5)
    env = (cv2.dilate((sombra[..., 3] > .02).astype(np.uint8), np.ones((31, 31), np.uint8)) > 0) | (dist <= 20)
    env = gb(env.astype(np.float32), 8) * (dist > 0)
    w3 = np.array([.2126, .7152, .0722], np.float32)
    lm, lf = lin(maestra) @ w3, lin(fondo) @ w3
    fuera = (dist > 2).astype(np.float32)
    r = (gb(lm * fuera, 2.5) + 1e-4) / (gb(lf * fuera, 2.5) + 1e-4)
    # la capa se compone en sRGB: oscurecer la luz lineal por r equivale a r^(1/2.4) en sRGB
    a_ia = np.clip(1 - np.clip(r, 0, 1) ** (1 / 2.4), 0, .85) * env
    toalla = np.asarray(Image.open(A / 'mascaras/moderno-toallero.png').convert('RGBA'), np.float32)[..., 3] / 255
    caida = np.clip((8 - dist) / 6, 0, 1) ** 1.5  # contacto con caída suave (el corte duro a 6 px dejaba escalones)
    a_3d = np.minimum(gb(sombra[..., 3], 1.5) * caida, .45) * (1 - cv2.dilate(toalla, np.ones((5, 5), np.uint8)))  # sin muesca sobre la toalla
    # S1: la sombra IA solo cae en pared y piso; las manchas de sol de maestra y fondo no coinciden
    # exactamente sobre la decoración y el cociente ensuciaba ventana, planta y espejo. La toalla toma
    # la sombra 3D (contorno exacto de su máscara).
    deco = np.zeros((H, W), np.float32)
    for mk in ('apliques', 'espejo', 'planta', 'repisa', 'ventana', 'toallero'):
        deco = np.maximum(deco, np.asarray(Image.open(A / f'mascaras/moderno-{mk}.png').convert('RGBA'), np.float32)[..., 3] / 255)
    deco = cv2.dilate(deco, np.ones((5, 5), np.uint8))
    a_ia = a_ia * (1 - deco)
    # Toalla: sin sombra; en la maestra la toalla está iluminada (la sombra 3D dejaba una franja oscura
    # que la luz IA no justifica). La toalla 3D reinstalada se probó y se veía peor que la de la IA.
    a = np.maximum(a_ia, a_3d)
    sombra = np.zeros_like(sombra); sombra[..., 3] = a
    d = dist
    inf['S3_contacto'] = {}
    piloto_tmp = sobre(fondo, sombra)
    for lado, sel in {'izq': (np.mgrid[0:H, 0:W][1] < int(FX) + 150), 'der': (np.mgrid[0:H, 0:W][1] > int(FX + FS) - 150)}.items():
        L = cv2.cvtColor((piloto_tmp * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
        c, l = sel & (d >= 1) & (d <= 8) & (np.mgrid[0:H, 0:W][0] < 1000), sel & (d >= 25) & (d <= 45) & (np.mgrid[0:H, 0:W][0] < 1000)
        inf['S3_contacto'][lado] = round(float(1 - L[c].mean() / L[l].mean()), 3)
piloto = sobre(sobre(sobre(fondo, sombra), a_lienzo(cab2)), a_lienzo(bas2))

# IA-2: ΔE76 medio por máscara contra la maestra
def lab(x): return cv2.cvtColor((np.clip(x, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2LAB).astype(np.float32) * [100 / 255, 1, 1] - [0, 128, 128]
Lm, Lp, Lr = lab(maestra), lab(piloto), lab(render)
fondo_m = (cv2.dilate(((cab_c[..., 3] + bas_c[..., 3]) > .02).astype(np.uint8), np.ones((25, 25), np.uint8)) == 0)
for nombre, m in (('lavamanos', vis_bas > 0), ('mueble', vis_cab > 0), ('fondo', fondo_m)):
    inf[f'IA2_dE_{nombre}'] = {'piloto_vs_maestra': round(float(np.linalg.norm(Lp[m].mean(0) - Lm[m].mean(0))), 2),
                               'render_vs_maestra': round(float(np.linalg.norm(Lr[m].mean(0) - Lm[m].mean(0))), 2),
                               'piloto_vs_render': round(float(np.linalg.norm(Lp[m].mean(0) - Lr[m].mean(0))), 2)}
print(json.dumps(inf, indent=1))

u8 = lambda x: Image.fromarray((np.clip(x, 0, 1) * 255 + .5).astype(np.uint8))
out = P / SALIDA; out.mkdir(exist_ok=True)
u8(render).save(out / 'a-render.png'); u8(maestra).save(out / 'b-maestra.png'); u8(piloto).save(out / 'c-piloto-capas.png')
u8(fondo).save(out / 'fondo-ia-1800.png')
Image.fromarray((np.clip(cab2, 0, 1) * 255 + .5).astype(np.uint8), 'RGBA').save(out / 'vitelli-soder-cerrado-ia.png')
Image.fromarray((np.clip(bas2, 0, 1) * 255 + .5).astype(np.uint8), 'RGBA').save(out / 'lavamanos-oslo-ia.png')
box = (int(FX) - 60, int(FY) - 40, int(FX + FS) + 60, H)
tiles = [u8(x).crop(box) for x in (render, maestra, piloto)]
w, h = tiles[0].size; hoja = Image.new('RGB', (w * 3 + 20, h), 'white')
for k, t in enumerate(tiles): hoja.paste(t, (k * (w + 10), 0))
hoja.save(out / 'comparacion-render-maestra-piloto.png')
(out / 'medicion.json').write_text(json.dumps(inf, indent=1), encoding='utf-8')

if '--publicar' in sys.argv:
    bk = P / 'piloto/manifest-antes-del-piloto.json'
    if not bk.exists(): shutil.copy(MAN, bk)
    def publicar(im, nombre, sin_perdida=True):
        buf = io.BytesIO(); im.save(buf, 'WEBP', lossless=sin_perdida, quality=94 if sin_perdida else 90, method=6)
        d = buf.getvalue(); dst = PUB / f'{nombre}.{hashlib.sha256(d).hexdigest()[:12]}.webp'
        if not dst.exists(): dst.write_bytes(d)
        return '/images/muebles/capas-63x48-v5/' + dst.name
    amb['src'] = publicar(u8(fondo), 'v5-ambiente-moderno', False)
    amb['thumb'] = publicar(u8(fondo).resize((240, 160), Image.Resampling.LANCZOS), 'v5-ambiente-moderno-mini', False)
    man['cabinets']['vitelli']['soder']['cerrado']['src'] = publicar(Image.open(out / 'vitelli-soder-cerrado-ia.png'), 'v5-vitelli-soder-cerrado')
    if '--sombra-ia' in sys.argv:
        Image.fromarray((np.clip(sombra, 0, 1) * 255 + .5).astype(np.uint8), 'RGBA').save(out / 'sombra-ia.png')
        amb['shadows']['vitelli'] = publicar(Image.open(out / 'sombra-ia.png'), 'v5-sombra-moderno-vitelli')
        for c in man['cabinets']['vitelli'].values():
            for e in c.values():
                if 'shadow' in e: e['shadow'] = amb['shadows']['vitelli']
    man['basins']['oslo']['src'] = publicar(Image.open(out / 'lavamanos-oslo-ia.png'), 'v5-lavamanos-oslo')
    man['piloto_ia'] = {'fuente': 'ChatGPT Image (maestra + fondo), re-iluminación de capas PBR', 'medicion': inf,
                        'revertir': 'python scripts/mix-match/publicar-capas-v5.py'}
    MAN.write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding='utf-8')
    print('PUBLICADO', amb['src'])
