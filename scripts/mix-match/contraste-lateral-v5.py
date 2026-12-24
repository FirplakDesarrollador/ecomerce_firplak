"""Ajustes de textura sobre las capas de mueble YA publicadas de la Opción F (escena v5), sin tocar luz, sombras,
lavamanos ni ambientes. Revisión del usuario del 2026-12-23: «cuando tengas dos puertas que las vetas no sean
simétricas sino que tengan un desplazamiento, el lateral se ve un poco juagado la textura podemos darle un grado
más de contraste, sin que se pierda el efecto de luz».

  veta <mueble> <carpeta-renders-viejos>
      El mueble cambió solo de veta (p. ej. `puertas_veta_independiente`): la luz publicada se mide contra el
      render 3D con el que se hizo (capa publicada / render viejo, píxel a píxel; misma forma) y se aplica al
      render nuevo de capas/. Vale igual para las copias `capas_suaves` de cada ambiente. No gasta créditos.

  contraste [--k 1.3] [--solo a,b]
      Más contraste de veta en los costados (caras con normal en X, máscara de render-capas-v4.py con
      MASCARA_LATERAL=1 --prueba, copiada en assets-fuente/.../ambientes-v5/mascaras/lateral-<mueble>.png).
      Solo se amplifica el detalle fino del log de la luminancia (veta); la base, separada con un filtro guiado
      que respeta los bordes de las manchas de sol, queda igual: la luz no cambia.

Sin --publicar deja una hoja de comparación en generados/contraste-lateral/. Con --publicar escribe webp nuevos y
cambia sus rutas en manifest.json (capa y copias suaves de cada ambiente).
"""
import hashlib, io, json, sys
sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path
import numpy as np, cv2
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / 'assets-fuente/generativo-63x48/ambientes-v5'
PUB = ROOT / 'public/images/muebles/capas-63x48-v5'
URL = '/images/muebles/capas-63x48-v5/'
MAN = PUB / 'manifest.json'
OUT = A / 'generados/contraste-lateral'; OUT.mkdir(parents=True, exist_ok=True)
man = json.loads(MAN.read_text(encoding='utf-8'))
PUBLICAR = '--publicar' in sys.argv
W3 = np.array([.2126, .7152, .0722], np.float32)


def arg(n, d):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


def leer(url):
    return np.asarray(Image.open(PUB / Path(url).name).convert('RGBA'), np.float32) / 255


def caja(x, r):
    return cv2.blur(x, (2 * r + 1, 2 * r + 1))


def guiado(I, r, eps):
    m = caja(I, r); v = caja(I * I, r) - m * m
    a = v / (v + eps); b = m - a * m
    return caja(a, r) * I + caja(b, r)


def grano(L, r):
    """Veta: media del detalle fino (log de la luminancia menos su desenfoque σ3) en la región r."""
    return float(np.abs(L - cv2.GaussianBlur(L, (0, 0), 3))[r].mean())


def webp(x, prefijo):
    buf = io.BytesIO(); Image.fromarray((np.clip(x, 0, 1) * 255 + .5).astype(np.uint8)).save(buf, 'WEBP', lossless=True, quality=94, method=6)
    dat = buf.getvalue(); dst = PUB / f'{prefijo}.{hashlib.sha256(dat).hexdigest()[:12]}.webp'
    if not dst.exists(): dst.write_bytes(dat)
    return URL + dst.name


def capas(mid):
    """(acabado, url de la capa, {ambiente: url suave})"""
    for ac, v in man['cabinets'][mid].items():
        src = v['cerrado']['src']
        yield ac, src, {e['id']: e.get('capas_suaves', {}).get(src) for e in man['environments'] if e.get('capas_suaves', {}).get(src)}


def suave_prefijo(url):
    n = Path(url).name
    return n[:n.rindex('.', 0, n.rindex('.'))]


cambios = {}  # url vieja -> url nueva (capas y copias suaves)
hojas = []
modo = sys.argv[1]
if modo == 'veta':
    mid, viejos = sys.argv[2], Path(sys.argv[3])
    for ac, src, suaves in capas(mid):
        viejo = np.asarray(Image.open(viejos / f'{mid}-{ac}-cerrado.png').convert('RGBA'), np.float32) / 255
        nuevo = np.asarray(Image.open(A / f'capas/{mid}-{ac}-cerrado.png').convert('RGBA'), np.float32) / 255
        assert viejo.shape == nuevo.shape and (np.abs(viejo[..., 3] - nuevo[..., 3]) > .02).sum() < 50, f'{mid}-{ac}: cambió la forma'
        for url in [src] + list(suaves.values()):
            p = leer(url)
            ok = (viejo[..., :3] > 3 / 255).all(-1) & (viejo[..., 3] > .5)
            k = np.where(ok[..., None], p[..., :3] / np.maximum(viejo[..., :3], 1e-4), 1)
            out = p.copy()
            out[..., :3] = np.where(ok[..., None], nuevo[..., :3] * k, p[..., :3])
            if url == src:
                hojas.append((f'{mid}-{ac}', p, out))
            if PUBLICAR:
                cambios[url] = webp(out, suave_prefijo(url))
elif modo == 'contraste':
    TONO, CROMA, VETA = float(arg('--tono', 1.2)), float(arg('--croma', .9)), float(arg('--veta', .95))
    med = {}
    solo = arg('--solo', '').split(',') if '--solo' in sys.argv else list(man['cabinets'])
    for mid in solo:
        mk = Image.open(A / f'mascaras/lateral-{mid}.png').convert('LA')
        for ac, src, suaves in capas(mid):
            for url in [src] + list(suaves.values()):
                p = leer(url)
                H, W = p.shape[:2]
                m = np.asarray(mk.resize((W, H), Image.Resampling.LANCZOS), np.float32) / 255
                m = (m[..., 0] * m[..., 1] > .3).astype(np.float32)
                m = cv2.erode(m, np.ones((5, 5), np.uint8))          # fuera de cantos y aristas
                m = cv2.GaussianBlur(m, (0, 0), 1.5) * (p[..., 3] > .99)
                lum = p[..., :3] @ W3
                L = np.log(np.maximum(lum, 1e-3))
                base = guiado(L, 6, .004)                               # luz y manchas de sol, con sus bordes
                det = np.clip(L - base, -.35, .35)                       # veta
                # Medidas del costado y del frente (lejos de cantos, juntas y manijas) para igualarlos en parte
                ad = np.abs(det)
                lat = cv2.erode((m > .99).astype(np.uint8), np.ones((15, 15), np.uint8)) > 0
                fr = (p[..., 3] > .99) & ~(cv2.dilate((m > .01).astype(np.uint8), np.ones((25, 25), np.uint8)) > 0)
                fr &= cv2.erode((p[..., 3] > .99).astype(np.uint8), np.ones((15, 15), np.uint8)) > 0
                sat = lambda r: float(np.abs(p[..., :3][r] - lum[r][:, None]).mean() / max(lum[r].mean(), 1e-3))
                if url == src or mid not in med:  # la copia suave usa las medidas de su capa, igual en todos los ambientes
                    med[mid, ac] = dict(
                        tono=float(np.clip(TONO * lum[fr].mean() / lum[lat].mean(), .8, 1)),
                        croma=float(np.clip(CROMA * sat(fr) / max(sat(lat), 1e-3), 1, 1.8)),
                        veta=float(np.clip(VETA * grano(L, fr) / max(grano(L, lat), 1e-4), 1, 3.5)))
                q = med[mid, ac]
                rgb = p[..., :3] * np.exp((q['veta'] - 1) * det * m)[..., None]
                l2 = rgb @ W3
                rgb = l2[..., None] + (rgb - l2[..., None]) * (1 + (q['croma'] - 1) * m)[..., None]
                rgb = rgb * (1 + (q['tono'] - 1) * m)[..., None]
                out = p.copy(); out[..., :3] = rgb
                if url == src:
                    hojas.append((f'{mid}-{ac}', p, out))
                if PUBLICAR:
                    cambios[url] = webp(out, suave_prefijo(url))
else:
    sys.exit(f'modo desconocido: {modo}')

# Hoja: antes | después, recortado al mueble
for nombre, a, b in hojas:
    x0, y0, x1, y1 = Image.fromarray((a[..., 3] * 255).astype(np.uint8)).getbbox()
    t = [Image.fromarray((np.clip(z[y0:y1, x0:x1], 0, 1) * 255).astype(np.uint8)) for z in (a, b)]
    h = Image.new('RGB', (t[0].width * 2 + 10, t[0].height), 'white')
    for i, z in enumerate(t): h.paste(z, (i * (z.width + 10), 0), z)
    h.save(OUT / f'{modo}-{nombre}.png')
print('HOJAS', len(hojas), OUT)
if modo == 'contraste':
    for k, v in med.items(): print('MEDIDAS', *k, {a: round(b, 3) for a, b in v.items()})

if PUBLICAR:
    txt = MAN.read_text(encoding='utf-8')
    for v, n in cambios.items():
        assert txt.count(v) >= 1, v
        txt = txt.replace(v, n)
    json.loads(txt)
    MAN.write_text(txt, encoding='utf-8')
    for v in cambios:  # los webp viejos ya no los nombra nadie
        if v not in txt:
            (PUB / Path(v).name).unlink(missing_ok=True)
    print('PUBLICADO', len(cambios), 'capas')
