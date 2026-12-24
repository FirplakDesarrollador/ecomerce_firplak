"""Integra el producto a la luz de un ambiente de noche (Mid-century terracota): sin esto el mueble, el lavamanos y la
grifería se ven como recorte, con la luz pareja del estudio.
  --gradiente: en las copias suaves del ambiente (mueble y lavamanos) la luz cae de arriba hacia abajo, como la de los
    downlights y los apliques (más cálida arriba, más baja abajo) y el costado izquierdo recibe el rebote del plaster.
    Correr después de suavizar-causticas-ambiente-v5.py y antes de agregar-griferia-v5.py (los retoques salen de estas copias).
  --cromo: copias de las griferías metálicas para el ambiente: las caras blancas planas (reflejo del estudio) pasan a
    reflejar la escena (gris de la habitación de noche, con algo del terracota), conservando los brillos finos de los cantos.
    Correr después de agregar-griferia-v5.py. La web toma la copia con deAmbiente(src).
  python scripts/mix-match/integrar-noche-v5.py <ambiente> [--gradiente] [--cromo] [--publicar]"""
import hashlib, io, json, sys
from pathlib import Path
import numpy as np, cv2
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
PUB = ROOT / 'public/images/muebles/capas-63x48-v5'
URL = '/images/muebles/capas-63x48-v5/'
MAN = PUB / 'manifest.json'
man = json.loads(MAN.read_text(encoding='utf-8'))
amb = sys.argv[1]
env = next(e for e in man['environments'] if e['id'] == amb)
cs = env.setdefault('capas_suaves', {})
f = man['product_frame']; K = f['width'] / f['resolution']
PUBLICAR = '--publicar' in sys.argv
CALIDO, REBOTE = np.array([1.05, 1.0, .93]), np.array([1.06, .98, .93])


def leer(u): return np.asarray(Image.open(PUB / Path(u).name).convert('RGBA')).astype(np.float32) / 255


def lin(a): return np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)


def srgb(a): return np.where(a <= .0031308, a * 12.92, 1.055 * np.clip(a, 0, None) ** (1 / 2.4) - .055)


def publicar(arr, nombre):
    b = io.BytesIO(); Image.fromarray(np.clip(arr * 255 + .5, 0, 255).astype(np.uint8), 'RGBA').save(b, 'WEBP', lossless=True, method=6)
    d = f'{nombre}.{hashlib.sha256(b.getvalue()).hexdigest()[:12]}.webp'
    (PUB / d).write_bytes(b.getvalue()); return URL + d


cambios = {}
if '--gradiente' in sys.argv:
    def ganancia(h, w):
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        t = np.clip((f['y'] + yy * K - 520) / (1150 - 520), 0, 1)      # fila en la placa
        caida = 1.05 - .22 * t ** 1.3                                    # luz de arriba
        tinte = CALIDO[None, None] * (1 - t[..., None]) + 1 * t[..., None]
        a_x = np.clip(1 - (f['x'] + xx * K - 560) / 260, 0, 1)[..., None] * .5   # rebote del plaster a la izquierda
        return caida[..., None] * (tinte * (1 - a_x) + REBOTE * a_x * tinte)
    for src, suave in list(cs.items()):
        if '/v5-suave-' not in suave or '/v5-retoque-' in src or '-integ' in suave:
            continue
        a = leer(suave); a[..., :3] = srgb(lin(a[..., :3]) * ganancia(*a.shape[:2]))
        n = 'v5-suave-noche-' + Path(src).name.split('.')[0].removeprefix('v5-') + '-integ'
        cambios[src] = publicar(a, n) if PUBLICAR else None
        if not PUBLICAR: Image.fromarray((a * 255).astype(np.uint8)).save(ROOT / f'assets-fuente/generativo-63x48/ambientes-v5/revision/{n}.png'); break
if '--cromo' in sys.argv:
    pared = np.array([.62, .33, .24])                      # terracota de la pared (lineal aprox.)
    for lav, capas in man['faucets']['layers'].items():
        for acab, c in capas.items():
            if acab == 'negro':
                continue
            a = leer(c['src']); rgb = a[..., :3]; al = a[..., 3]
            hsv = cv2.cvtColor((rgb * 255).astype(np.uint8), cv2.COLOR_RGB2HSV).astype(np.float32) / 255
            plano = (hsv[..., 2] > .80) & (hsv[..., 1] < .18) & (al > .5)
            # brillos finos en cantos (se conservan): donde el gradiente es fuerte
            g = cv2.GaussianBlur(hsv[..., 2], (0, 0), 1)
            borde = np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)) > .5
            w = cv2.GaussianBlur((plano & ~cv2.dilate(borde.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)).astype(np.float32), (0, 0), 1.5)
            ys = np.where(al > .5)[0]; y0, y1 = (ys.min(), ys.max()) if len(ys) else (0, 1)
            tt = np.clip((np.arange(a.shape[0])[:, None] - y0) / max(y1 - y0, 1), 0, 1)
            gris = (.52 - .24 * tt)[..., None] * np.array([.96, .97, 1.0])          # habitación de noche, más oscura abajo
            refl = gris * .8 + pared * (.28 - .18 * tt[..., None]) * .55
            nuevo = srgb(lin(rgb) * (1 - w[..., None]) + refl * w[..., None])
            a[..., :3] = nuevo
            n = Path(c['src']).name.split('.')[0] + f'-{amb}'
            cambios[c['src']] = publicar(a, n) if PUBLICAR else None
            if not PUBLICAR:
                Image.fromarray((a * 255).astype(np.uint8)).save(ROOT / f'assets-fuente/generativo-63x48/ambientes-v5/revision/{n}.png'); break
        if not PUBLICAR: break
if PUBLICAR:
    viejos = {cs.get(k) for k in cambios}
    cs.update(cambios)
    vivos = {v for e in man['environments'] for v in (e.get('capas_suaves') or {}).values()}
    for v in viejos:
        if v and v not in vivos and ('-integ' in v or f'-{amb}.' in v): (PUB / Path(v).name).unlink(missing_ok=True)
    crudo = MAN.read_bytes()
    texto = json.dumps(man, ensure_ascii=False, indent=2 if b'\n  "' in crudo else 1)
    if b'\r\n' in crudo: texto = texto.replace('\n', '\r\n')
    MAN.write_bytes(texto.encode('utf-8') + (b'\n' if crudo.endswith(b'\n') else b''))
print('INTEGRADO', amb, len(cambios), 'publicado' if PUBLICAR else 'prueba')
