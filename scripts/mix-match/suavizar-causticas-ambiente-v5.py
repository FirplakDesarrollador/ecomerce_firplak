"""Cáusticas más suaves sobre el producto en UN ambiente de la Opción F (escena v5), sin tocar los demás.

Las manchas de sol (cáusticas de las plantas) vienen dentro de las capas de lavamanos y muebles, que comparten
todos los ambientes. Este script hace una copia suavizada de cada capa solo para el ambiente pedido y la anota
en `environments[<ambiente>].capas_suaves` ({capa original: capa suave}); la web la usa solo en ese ambiente.

Cómo suaviza: en logaritmo de la luminancia lineal separa la banda de las manchas (filtro guiado fino σ≈r3
menos filtro guiado amplio r28, que respeta cantos, juntas y manijas) y le quita la fracción --fuerza.
Veta, cantos, color y sombra de la geometría quedan; la grifería no se toca (sus brillos son del metal).

  python scripts/mix-match/suavizar-causticas-ambiente-v5.py midcentury [--fuerza 0.6] [--publicar]

Sin --publicar deja una hoja de comparación en generados/<ambiente>/causticas-suaves/.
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
AMB = sys.argv[1]
FUERZA = float(sys.argv[sys.argv.index('--fuerza') + 1]) if '--fuerza' in sys.argv else .6
# --noche: sin sol, el filtro amplio deja de respetar los saltos fuertes (las manchas de luz son grandes y contrastadas)
RADIO, EPS = (40, .6) if '--noche' in sys.argv else (28, .04)
# --desde-render (y --noche): la luz se separa del render 3D real y solo se suaviza esa luz; queda (1 - fuerza) de las manchas
DESDE_RENDER = '--noche' in sys.argv or '--desde-render' in sys.argv
if DESDE_RENDER:   # las capas sin render alineado (lavamanos) usan el filtro amplio de noche, con la misma fuerza
    RADIO, EPS = 40, .6


def caja(x, r):
    return cv2.blur(x, (2 * r + 1, 2 * r + 1))


def guiado(I, p, r, eps, w):
    """Filtro guiado (He et al.) ponderado por la máscara w, para no mezclar con el fondo transparente."""
    n = caja(w, r) + 1e-6
    mI, mp = caja(I * w, r) / n, caja(p * w, r) / n
    a = (caja(I * p * w, r) / n - mI * mp) / (caja(I * I * w, r) / n - mI * mI + eps)
    b = mp - a * mI
    return caja(a * w, r) / n * I + caja(b * w, r) / n


def suavizar(rgba):
    rgb = rgba[..., :3].astype(np.float32) / 255
    lin = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)
    L = np.log(lin @ np.float32([.2126, .7152, .0722]) + 1e-3)
    w = (rgba[..., 3] > 127).astype(np.float32)
    fino = guiado(L, L, 6, .03, w) if RADIO != 28 else guiado(L, L, 3, 1e-4, w)   # de noche el fino no lleva la veta
    amplio = guiado(fino, fino, RADIO, EPS, w)
    banda = np.clip(fino - amplio, -2.5, 2.5) if RADIO != 28 else np.clip(fino - amplio, -1.2, 1.2)
    lin = lin * np.exp(-FUERZA * banda)[..., None]
    srgb = np.where(lin <= .0031308, lin * 12.92, 1.055 * np.clip(lin, 0, None) ** (1 / 2.4) - .055)
    out = rgba.copy()
    out[..., :3] = np.clip(srgb * 255 + .5, 0, 255).astype(np.uint8)
    return out, float(np.abs(banda[w > 0]).mean())


def lin_de(rgba):
    rgb = rgba[..., :3].astype(np.float32) / 255
    return np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)


def noche(rgba, ren):
    """De noche no hay sol: la luz de la capa (capa / render 3D) se suaviza guiada por el render, que no tiene
    manchas de sol; quedan el sombreado por cara, cantos y manijas, y la veta y el color salen del render real."""
    w = ((rgba[..., 3] > 127) & (ren[..., 3] > 127)).astype(np.float32)
    lp, lr = lin_de(rgba), lin_de(ren)
    G = np.log(lr @ np.float32([.2126, .7152, .0722]) + 1e-3)
    logM0 = np.log((lp + 2e-3) / (lr + 2e-3))
    # donde la capa y el render no son el mismo objeto (la grifería que trae el render del lavamanos) manda la capa
    w = w * (np.abs(logM0 @ np.float32([.2126, .7152, .0722])) < 1.0)
    w = cv2.erode(w, np.ones((5, 5), np.uint8))
    logM = np.clip(logM0, -1.5, 1.5)
    lis = np.dstack([guiado(G, logM[..., c], 45, .08, w) for c in range(3)])
    banda = (logM - lis) @ np.float32([.2126, .7152, .0722])
    lin = lr * np.exp(lis + (1 - FUERZA) * (logM - lis))
    lin = np.where(w[..., None] > 0, lin, lp)
    srgb = np.where(lin <= .0031308, lin * 12.92, 1.055 * np.clip(lin, 0, None) ** (1 / 2.4) - .055)
    out = rgba.copy()
    out[..., :3] = np.clip(srgb * 255 + .5, 0, 255).astype(np.uint8)
    return out, float(np.abs(banda[w > 0]).mean())


man = json.loads(MAN.read_text(encoding='utf-8'))
env = next(e for e in man['environments'] if e['id'] == AMB)
capas = sorted({b['src'] for b in man['basins'].values()} |
               {e['src'] for acs in man['cabinets'].values() for est in acs.values() for e in est.values() if isinstance(e, dict) and 'src' in e})
D = A / 'generados' / AMB / 'causticas-suaves'
D.mkdir(parents=True, exist_ok=True)
RENDER = {b['src']: A / f'capas/lavamanos-{k}.png' for k, b in man['basins'].items()}
RENDER.update({e['src']: A / f'capas/{m}-{ac}-{est}.png' for m, acs in man['cabinets'].items() for ac, ests in acs.items()
               for est, e in ests.items() if isinstance(e, dict) and 'src' in e})
nuevas, hoja = {}, []
for src in capas:
    im = np.asarray(Image.open(ROOT / 'public' / src.lstrip('/')).convert('RGBA'))
    ren = None
    if DESDE_RENDER and RENDER.get(src) and RENDER[src].exists():
        ren = np.asarray(Image.open(RENDER[src]).convert('RGBA'))
        a1 = im[..., 3] > 127
        a2 = ren[..., 3] > 127 if ren.shape == im.shape else None
        if a2 is None or (a1 & a2).sum() / max(a1.sum(), 1) < .985:   # el render del lavamanos trae la grifería: se mide sobre la capa
            ren = None
    out, banda = noche(im, ren) if ren is not None else suavizar(im)
    if DESDE_RENDER:
        print('  desde render' if ren is not None else '  sin render alineado: filtro de noche')
    nombre = Path(src).name.split('.')[0]
    if '--publicar' in sys.argv:
        buf = io.BytesIO()
        Image.fromarray(out).save(buf, 'WEBP', lossless=True, quality=94, method=6)
        dat = buf.getvalue()
        dst = PUB / f'v5-suave-{FUERZA:.2f}{"n" if '--noche' in sys.argv else "r" if DESDE_RENDER else ""}-{nombre[3:]}.{hashlib.sha256(dat).hexdigest()[:12]}.webp'   # compartida entre ambientes con la misma fuerza
        if not dst.exists():
            dst.write_bytes(dat)
        nuevas[src] = '/images/muebles/capas-63x48-v5/' + dst.name
    elif len(hoja) < 6 and (RADIO == 28 or 'lavamanos' in src or len(hoja) < 2):
        fondo = np.full(im.shape[:2] + (3,), 120, np.float32)
        sobre = lambda x: (x[..., :3] * (x[..., 3:] / 255) + fondo * (1 - x[..., 3:] / 255)).astype(np.uint8)
        hoja.append(np.hstack([sobre(im), sobre(out)]))
    print(f'{nombre}: banda media {banda:.3f}')

if '--publicar' in sys.argv:
    viejas = set((env.get('capas_suaves') or {}).values()) - set(nuevas.values())
    env['capas_suaves'] = nuevas
    env['causticas_suaves'] = {'fuerza': FUERZA, 'noche': '--noche' in sys.argv, 'desde_render': DESDE_RENDER, 'script': 'scripts/mix-match/suavizar-causticas-ambiente-v5.py'}
    MAN.write_text(json.dumps(man, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    en_uso = MAN.read_text(encoding='utf-8')
    for v in viejas:
        if Path(v).name not in en_uso:
            (PUB / Path(v).name).unlink(missing_ok=True)
    print('PUBLICADO', len(nuevas), 'capas suaves en', AMB)
else:
    Image.fromarray(np.vstack([cv2.resize(h, (1600, 800)) for h in hoja])).save(D / 'comparacion.png')
    print('HOJA', D / 'comparacion.png')
