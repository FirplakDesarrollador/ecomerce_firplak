"""Publica en la Opción F (escena v5) muebles 48x38 con luz prestada (luz-prestada-v5.py), sin tocar las demás capas.

Por cada mueble y acabado: capa lossless (v5-<mueble>-<acabado>-cerrado.<hash>.webp), su copia suave compartida por
los tres ambientes (mismo filtro que suavizar-causticas-ambiente-v5.py --fuerza 0.4 --desde-render, aplicado solo
a las capas nuevas), cabinets, cabinet_info y combinaciones verificadas con los lavamanos ya publicados. Las
sombras de día se calculan después con sombra-dia-v5.py todos --solo <ids> --publicar, y el costado con
contraste-lateral-v5.py contraste --solo <ids> --publicar.

  python scripts/mix-match/publicar-48x38-v5.py <mueble>[,<mueble>...] [--publicar]
  python scripts/mix-match/publicar-48x38-v5.py --lavamanos eco-48x38      (publica el lavamanos y sus cruces)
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
man = json.loads(MAN.read_text(encoding='utf-8'))
FUERZA, W3 = .4, np.float32([.2126, .7152, .0722])
URL = '/images/muebles/capas-63x48-v5/'


def caja(x, r): return cv2.blur(x, (2 * r + 1, 2 * r + 1))


def guiado(I, p, r, eps, w):
    n = caja(w, r) + 1e-6
    mI, mp = caja(I * w, r) / n, caja(p * w, r) / n
    a = (caja(I * p * w, r) / n - mI * mp) / (caja(I * I * w, r) / n - mI * mI + eps)
    b = mp - a * mI
    return caja(a * w, r) / n * I + caja(b * w, r) / n


def lin_de(rgba):
    rgb = rgba[..., :3].astype(np.float32) / 255
    return np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)


def suave(rgba, ren):
    """Copia de suavizar-causticas-ambiente-v5.py (noche/desde-render): suaviza la luz capa/render, no la veta."""
    w = ((rgba[..., 3] > 127) & (ren[..., 3] > 127)).astype(np.float32)
    lp, lr = lin_de(rgba), lin_de(ren)
    G = np.log(lr @ W3 + 1e-3)
    logM0 = np.log((lp + 2e-3) / (lr + 2e-3))
    w = w * (np.abs(logM0 @ W3) < 1.0)
    w = cv2.erode(w, np.ones((5, 5), np.uint8))
    logM = np.clip(logM0, -1.5, 1.5)
    lis = np.dstack([guiado(G, logM[..., c], 45, .08, w) for c in range(3)])
    lin = lr * np.exp(lis + (1 - FUERZA) * (logM - lis))
    lin = np.where(w[..., None] > 0, lin, lp)
    srgb = np.where(lin <= .0031308, lin * 12.92, 1.055 * np.clip(lin, 0, None) ** (1 / 2.4) - .055)
    out = rgba.copy(); out[..., :3] = np.clip(srgb * 255 + .5, 0, 255).astype(np.uint8)
    return out


def webp(arr, nombre):
    buf = io.BytesIO(); Image.fromarray(arr, 'RGBA').save(buf, 'WEBP', lossless=True, method=6); dat = buf.getvalue()
    dst = f'{nombre}.{hashlib.sha256(dat).hexdigest()[:12]}.webp'
    if not (PUB / dst).exists():
        (PUB / dst).write_bytes(dat)
    return URL + dst


ids = sys.argv[1].split(',')
if sys.argv[1] == '--lavamanos':   # lavamanos con luz prestada (grifería negra incluida); luego separar-griferia-v5.py
    lid = sys.argv[2]
    lav = next(x for x in CAT['lavamanos'] if x['id'] == lid)
    capa = np.asarray(Image.open(A / f'generados/luz-prestada/lavamanos-{lid}.png').convert('RGBA'))
    src = webp(capa, f'v5-lavamanos-{lid}')
    man['basins'][lid] = {'src': src, 'nombre': lav['nombre'], 'forma': lav['forma'], 'faucet': 'Negro',
                          'bounds': list(Image.fromarray(capa).getbbox()), 'medida': lav['medida'],
                          'luz': 'prestada de oslo-48x38 (luz-prestada-v5.py --sigma-luz 30, sin IA)'}
    claves = {(v['mueble'], v['lavamanos'], v['acabado']) for v in man['verified_combinations']}
    for c in CAT['cruces']:
        if c['lavamanos'] == lid and 'v5' in c.get('escenas', []) and c['acabado'] in man['cabinets'].get(c['mueble'], {}) \
                and (c['mueble'], lid, c['acabado']) not in claves:
            man['verified_combinations'].append({k: c[k] for k in ('mueble', 'lavamanos', 'acabado', 'estado', 'fuente')})
    ids = []
PUBLICAR = '--publicar' in sys.argv
lav_pub = set(man['basins'])
for mid in ids:
    m = next(x for x in CAT['muebles'] if x['id'] == mid and 'v5' in x['escenas'])
    viejas = {e['src'] for est in man['cabinets'].get(mid, {}).values() for e in est.values() if isinstance(e, dict)}
    cab = {}
    for ac in m['acabados']:
        capa = np.asarray(Image.open(A / f'generados/luz-prestada/{mid}-{ac}-cerrado.png').convert('RGBA'))
        ren = np.asarray(Image.open(A / f'capas/{mid}-{ac}-cerrado.png').convert('RGBA'))
        ys, xs = np.where(capa[..., 3] > 0)
        e = {'src': None, 'bounds': [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]}
        if capa.shape[0] != capa.shape[1]:
            e['resolution_y'] = capa.shape[0]
        e['luz'] = 'prestada (luz-prestada-v5.py, sin IA)'
        if PUBLICAR:
            e['src'] = webp(capa, f'v5-{mid}-{ac}-cerrado')
            s = webp(suave(capa, ren), f'v5-suave-{FUERZA:.2f}r-{mid}-{ac}-cerrado')
            for env in man['environments']:
                env.setdefault('capas_suaves', {})
                for v in viejas:
                    env['capas_suaves'].pop(v, None)
                env['capas_suaves'][e['src']] = s
        cab[ac] = {'cerrado': e}
        print(mid, ac, e['bounds'], e['src'])
    if PUBLICAR:
        man['cabinets'][mid] = cab
        info = {'nombre': m['nombre'], 'descripcion': m['descripcion'], 'medida': m['medida']}
        if m.get('a_piso_mm'):
            info['elevacion_px'] = round((m['a_piso_mm'] - 800) * 37.32 / 60, 2)
        man['cabinet_info'].setdefault(mid, {}).update(info)
        claves = {(v['mueble'], v['lavamanos'], v['acabado']) for v in man['verified_combinations']}
        for c in CAT['cruces']:
            if c['mueble'] == mid and 'v5' in c.get('escenas', []) and c['lavamanos'] in lav_pub \
                    and (mid, c['lavamanos'], c['acabado']) not in claves:
                man['verified_combinations'].append({k: c[k] for k in ('mueble', 'lavamanos', 'acabado', 'estado', 'fuente')})
        for env in man['environments']:   # sombra provisional hasta sombra-dia-v5.py: la registra para que la calcule
            # el alto de la capa de sombra lo da la provisional: 1350 para los muebles a piso, 1200 para los elevados
            env['shadows'].setdefault(mid, env['shadows'].get('da-vinci-piso-48x43' if m.get('a_piso_mm') else 'basico-elevado-48x38'))
        for v in viejas - {e['cerrado']['src'] for e in cab.values()}:
            if not any(v in json.dumps(x) for x in (man,)):
                (PUB / Path(v).name).unlink(missing_ok=True)
if PUBLICAR or (len(sys.argv) > 1 and sys.argv[1] == '--lavamanos'):
    crudo = MAN.read_bytes()
    texto = json.dumps(man, ensure_ascii=False, indent=2 if b'\n  "' in crudo else 1)
    if b'\r\n' in crudo:
        texto = texto.replace('\n', '\r\n')
    MAN.write_bytes(texto.encode('utf-8') + (b'\n' if crudo.endswith(b'\n') else b''))
    print('PUBLICADO', ids)
