"""Mueble empotrado a la pared (Opción F, escena v5): la sombra del mueble no debe asomar a la izquierda ni por
encima del canto trasero del lavamanos, porque la luz viene de la ventana (izquierda/arriba) y una banda ancha ahí
hace ver el mueble separado de la pared, flotando. En esa zona la sombra se recorta a una oclusión de contacto
corta que nace en el borde (alfa ≤ CONTACTO·e^(−d/DECAE)); a la derecha y debajo la sombra queda igual.

  python scripts/mix-match/contacto-sombra-v5.py <ambiente|todos> [--publicar]

Correr después de agregar-ambiente-ia-v5.py (que regenera las sombras).
"""
import hashlib, io, json, sys
from pathlib import Path
import numpy as np, cv2
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
PUB = ROOT / 'public/images/muebles/capas-63x48-v5'
MAN = PUB / 'manifest.json'
CONTACTO, DECAE = 120, 5.0
man = json.loads(MAN.read_text(encoding='utf-8'))
f = man['product_frame']; K = f['width'] / f['resolution']; X0, Y0 = round(f['x']), round(f['y'])
amb_sel = sys.argv[1]


def silueta(src, H, W):
    im = Image.open(PUB / Path(src).name).convert('RGBA')
    w, h = round(im.size[0] * K), round(im.size[1] * K)
    a = np.asarray(im.resize((w, h), Image.LANCZOS))[..., 3] / 255.
    out = np.zeros((H, W)); hh, ww = min(h, H - Y0), min(w, W - X0)
    out[Y0:Y0 + hh, X0:X0 + ww] = a[:hh, :ww]
    return out


cache = {}
for env in man['environments']:
    if amb_sel not in ('todos', env['id']):
        continue
    for mid, src in list(env['shadows'].items()):
        if mid not in man['cabinets']:
            continue
        sh = np.asarray(Image.open(PUB / Path(src).name).convert('RGBA')).copy()
        H, W = sh.shape[:2]
        if (mid, H) not in cache:
            ac = next(iter(man['cabinets'][mid].values()))
            # solo el mueble: los lavamanos cambian de ancho y van encima de la sombra
            A = np.maximum.reduce([silueta(e['src'], H, W) for e in ac.values() if isinstance(e, dict) and 'src' in e])
            m = (A > .5).astype(np.uint8)
            d = cv2.distanceTransform(1 - m, cv2.DIST_L2, 5)
            filas, cols = m.any(1), m.any(0)
            izq = np.where(filas, m.argmax(1), W)[:, None]
            arr = np.where(cols, m.argmax(0), H)[None, :]
            xx, yy = np.mgrid[0:H, 0:W][1], np.mgrid[0:H, 0:W][0]
            # zona hacia la luz: a la izquierda del borde izquierdo o por encima del canto superior (con transición suave)
            z = np.maximum(np.clip((izq - xx + 3) / 6, 0, 1) * filas[:, None], np.clip((arr - yy + 3) / 6, 0, 1) * cols[None, :])
            z = cv2.GaussianBlur(z.astype(np.float32), (0, 0), 6) * (1 - m)
            tope = CONTACTO * np.exp(-d / DECAE)
            cache[(mid, H)] = (z, tope)
        z, tope = cache[(mid, H)]
        a = sh[..., 3].astype(np.float32)
        sh[..., 3] = np.clip(a * (1 - z) + np.minimum(a, tope) * z, 0, 255).astype(np.uint8)
        if '--publicar' in sys.argv:
            buf = io.BytesIO(); Image.fromarray(sh).save(buf, 'WEBP', lossless=True, method=6); dat = buf.getvalue()
            base = Path(src).name.split('.')[0]
            dst = PUB / f'{base}.{hashlib.sha256(dat).hexdigest()[:12]}.webp'
            dst.write_bytes(dat)
            env['shadows'][mid] = '/images/muebles/capas-63x48-v5/' + dst.name
            if dst.name != Path(src).name:
                (PUB / Path(src).name).unlink(missing_ok=True)
        else:
            Image.fromarray(sh).save(ROOT / f'assets-fuente/generativo-63x48/ambientes-v5/revision/contacto-{env["id"]}-{mid}.png')
        print(env['id'], mid, 'listo')
if '--publicar' in sys.argv:
    MAN.write_text(json.dumps(man, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('PUBLICADO')
