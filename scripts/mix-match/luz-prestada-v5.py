"""Luz de la escena v5 (Opción F) para un mueble nuevo SIN pase IA, prestada de un mueble ya publicado.

La capa publicada de un mueble es su render 3D por un mapa de luz que vino de la IA (ver heredar-luz-acabado-v5.py).
Ese mapa depende sobre todo del sitio de la escena (manchas de la ventana, calidez), no del mueble: los muebles de
la misma medida ocupan el mismo sitio del encuadre. Aquí se recupera el mapa de un DONANTE (capa publicada / su
render 3D, en lineal), se suaviza (luminancia σ3, color σ12), se extiende por convolución normalizada a las zonas
que el donante no cubre (nichos, patas) y se aplica al render 3D del mueble nuevo. 0 créditos. La sombra no se toca.

  python scripts/mix-match/luz-prestada-v5.py <mueble> --acabado tauari --donante basico-elevado-48x38:soder
         [--render-donante <png>] [--salida <png>] [--color-luz-max 0.04] [--sigma-luz 3]
         [--capa-donante <webp>] [--render-actual-donante <png>]   (si el donante cambió de manija: excluye la zona que cambió)

Si el donante es el mismo mueble (cambio de manija), --render-donante apunta al render anterior. Escribe la capa
nueva en generados/luz-prestada/<mueble>-<acabado>-cerrado.png; publicar-48x38-v5.py la sube al manifiesto.
"""
import json, sys
from pathlib import Path
import numpy as np, cv2
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / 'assets-fuente/generativo-63x48/ambientes-v5'
MAN = json.loads((ROOT / 'public/images/muebles/capas-63x48-v5/manifest.json').read_text(encoding='utf-8'))
W3 = np.array([.2126, .7152, .0722], np.float32)
def arg(n, d=None): return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
def lin(x): return np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)
def srgb(x): x = np.clip(x, 0, 1); return np.where(x <= .0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - .055)
def leer(p): return np.asarray(Image.open(p).convert('RGBA'), np.float32) / 255
EXCLUIR = None
COLOR_MAX = float(arg('--color-luz-max', .04))
def gb(x, s): return cv2.GaussianBlur(x, (0, 0), s).reshape(x.shape)


def mapa_donante(pub, ren, alto):
    """Mapa de luz lineal (alto x 1600 x 3) recuperado del donante y extendido a todo el lienzo."""
    m = ((pub[..., 3] > .5) & (ren[..., 3] > .5)).astype(np.uint8)
    m = cv2.erode(m, np.ones((7, 7), np.uint8)).astype(np.float32)
    a, b = lin(pub[..., :3]), lin(ren[..., :3])
    # fuera de la zona común (manijas que cambiaron, grifería) el cociente no es luz: se descarta lo extremo
    r0 = (a @ W3 + 1e-4) / (b @ W3 + 1e-4)
    m *= (r0 > .4) & (r0 < 2.5)
    if EXCLUIR is not None:   # la manija vieja del donante (y la nueva) no son luz: fuera, y se rellenan alrededor
        m *= 1 - EXCLUIR[:m.shape[0]]
    def coc(s, canal):
        den = gb(m, s) + 1e-6
        x, y = (a, b) if canal else ((a @ W3)[..., None], (b @ W3)[..., None])
        mm = m[..., None]
        return (gb(x * mm, s) / den[..., None] + 1e-4) / (gb(y * mm, s) / den[..., None] + 1e-4)
    r_lum = coc(float(arg('--sigma-luz', 3)), False)   # lavamanos de otra forma: sigma grande (solo la luz del sitio)
    r_col = coc(12, True); r_col = r_col / ((r_col * W3).sum(2, keepdims=True) + 1e-6)
    # color de la luz acotado (como --color-luz-max 0.04 del pase IA de los 48x43): sin manchas naranja ni lila
    r_col = np.clip(r_col, 1 - COLOR_MAX, 1 + COLOR_MAX)
    r = np.clip(r_lum * r_col, .55, 1.8)
    # extensión: convolución normalizada en log, con radio creciente, solo donde el donante no tiene dato
    lr = np.log(r) * m[..., None]
    # (2026-12-24) las escalas se suman en vez de asignarse por tramos: los tramos dejaban bordes duros (la marca
    # clara del costado del Básico elevado 48x38)
    num, den = np.zeros_like(lr), np.zeros(m.shape, np.float32)
    for s in (6, 14, 30, 60):
        num += gb(lr, s); den += gb(m, s)
    ext = num / (den[..., None] + 1e-6)
    lr = np.where(m[..., None] > 0, lr / np.maximum(m[..., None], 1e-6), ext)
    lr[(den < .02) & (m < .5)] = 0
    # los pixeles sueltos con dato dentro de la zona extendida tampoco deben dejar borde
    suelto = 1 - cv2.erode(cv2.dilate(m, np.ones((9, 9), np.uint8)), np.ones((25, 25), np.uint8))
    suelto = np.clip(gb(suelto.astype(np.float32), 8) * 1.5, 0, 1)
    lr = lr * (1 - suelto[..., None]) + ext * suelto[..., None]
    if lr.shape[0] < alto:   # mueble a piso con donante elevado: se repite la última fila
        lr = np.vstack([lr, np.repeat(lr[-1:], alto - lr.shape[0], 0)])
    return np.exp(lr[:alto])


def principal():
    global EXCLUIR
    MID, AC = sys.argv[1], arg('--acabado')
    dmid, dac = arg('--donante').split(':')
    # --capa-donante: la capa publicada del donante tal como era antes (si ya se republicó con esta misma luz)
    pub = leer(arg('--capa-donante') or ROOT / 'public' / MAN['cabinets'][dmid][dac]['cerrado']['src'].lstrip('/'))
    ren = leer(arg('--render-donante', A / f'capas/{dmid}-{dac}-cerrado.png'))
    nuevo = leer(arg('--nuevo') or A / f'capas/{MID}-{AC}-cerrado.png')   # --nuevo: otra capa (p. ej. un lavamanos)
    if pub.shape[0] < nuevo.shape[0]:
        pad = ((0, nuevo.shape[0] - pub.shape[0]), (0, 0), (0, 0))
        pub, ren = np.pad(pub, pad), np.pad(ren, pad)
    if arg('--render-actual-donante'):   # render 3D actual del donante (manija nueva): lo que cambió respecto al viejo
        act = leer(arg('--render-actual-donante'))
        # diferencia de bulto (σ4): la manija nueva cuenta, el cambio de veta o de costado no (2026-12-24: el costado
        # nuevo dejaba zonas excluidas de borde irregular que salían como manchas claras)
        d = (np.abs(gb(act[..., :3], 4) - gb(ren[..., :3], 4)).max(2) > .08).astype(np.uint8)
        EXCLUIR = cv2.dilate(d, np.ones((45, 45), np.uint8)).astype(np.float32)
    r = mapa_donante(pub, ren, nuevo.shape[0])
    out = nuevo.copy()
    out[..., :3] = srgb(lin(nuevo[..., :3]) * r)
    sal = Path(arg('--salida', A / f'generados/luz-prestada/{MID}-{AC}-cerrado.png'))
    sal.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray((np.clip(out, 0, 1) * 255 + .5).astype(np.uint8), 'RGBA').save(sal)
    vis = nuevo[..., 3] > .5
    print(MID, AC, 'de', dmid, dac, '-> mapa medio', np.round((r[vis] * W3).sum(1).mean(), 3), sal.name)


if __name__ == "__main__":
    principal()
