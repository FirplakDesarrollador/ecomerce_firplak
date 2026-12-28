"""Sombras de día (Opción F, escena v5), iguales en los tres ambientes y coherentes con la luz del mueble.

Las sombras publicadas venían del render del Moderno original, que tenía decoración receptora (toalla, toallero,
matera, ramas): su huella quedaba horneada en la pared (p. ej. el rectángulo de la toalla a la derecha del mueble).
Aquí la sombra se calcula por trazado contra la caja del mueble (ancho y fondo de su medida, alto medido en su
silueta) con EL MISMO SOL de las capas de producto (greybox-moderno.blend: dirección (0.797, 0.290, -0.530),
diámetro 4°), sobre una pared y un piso planos: sombra arrojada nítida con penumbra que crece con la distancia,
más oclusión de contacto. Respeta la máscara de decoración del ambiente.

  python scripts/mix-match/sombra-dia-v5.py <ambiente|todos> [--solo <mueble,...>] [--publicar]
Correr después de agregar-ambiente-ia-v5.py (y de --solo-sombras de los muebles a piso).
"""
import hashlib, io, json, math, sys
from pathlib import Path
import numpy as np, cv2
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / 'assets-fuente/generativo-63x48/ambientes-v5'
PUB = ROOT / 'public/images/muebles/capas-63x48-v5'
MAN = PUB / 'manifest.json'
man = json.loads(MAN.read_text(encoding='utf-8'))
f = man['product_frame']; K = f['width'] / f['resolution']; X0, Y0 = round(f['x']), round(f['y'])

# cámara v5 (la misma de las guías de fondo)
W, H = 1800, 1200; PISO_Z = -.29
e = json.loads((A / 'encuadre-v5.json').read_text(encoding='utf-8'))
(rx, _, rz), C = e['camera_rotation'], np.array(e['camera_position']); FOC, (sx, sy) = e['environment_lens_mm'] / 36, e['environment_shift']
R = (np.array([[math.cos(rz), -math.sin(rz), 0], [math.sin(rz), math.cos(rz), 0], [0, 0, 1]])
     @ np.array([[1, 0, 0], [0, math.cos(rx), -math.sin(rx)], [0, math.sin(rx), math.cos(rx)]]))


def camara(x, y, z):
    p = R.T @ (np.array([x, y, z]) - C); return np.array([W / 2 + (p[0] / -p[2] * FOC - sx) * W, H / 2 - (p[1] / -p[2] * FOC - sy) * W])


def proy(x, z): return camara(x, 0, z)


UNION = ((879 - 1166) / 980, 1166 + 560 * (1166 - 879) / 980)


def suelo(x):
    px = proy(x, PISO_Z)[0]; return np.array([px, UNION[0] * px + UNION[1]])


HM = cv2.getPerspectiveTransform(np.float32([[-1, PISO_Z], [1.2, PISO_Z], [-1, 1.3], [1.2, 1.3]]),
                                 np.float32([suelo(-1), suelo(1.2), proy(-1, 1.3), proy(1.2, 1.3)]))
_s, _d = [], []
for _x in np.linspace(-1.2, 1.6, 12):
    for _z in np.linspace(PISO_Z, 1.5, 8):
        _s.append(camara(_x, 0, _z)); _v = HM @ [_x, _z, 1]; _d.append(_v[:2] / _v[2])
G, _ = cv2.findHomography(np.float32(_s), np.float32(_d))


def P(x, y, z):
    v = G @ [*camara(x, y, z), 1]; return v[:2] / v[2]


def inv_pared(px, py):
    q = np.linalg.inv(HM) @ [px, py, 1]; return q[:2] / q[2]


def Pv(x, y, z):
    """P vectorizado."""
    x, y, z = np.broadcast_arrays(np.float64(x), np.float64(y), np.float64(z))
    p = np.stack([x - C[0], y - C[1], z - C[2]], -1) @ R
    cx = W / 2 + (p[..., 0] / -p[..., 2] * FOC - sx) * W
    cy = H / 2 - (p[..., 1] / -p[..., 2] * FOC - sy) * W
    q = np.stack([cx, cy, np.ones_like(cx)], -1) @ G.T
    return q[..., 0] / q[..., 2], q[..., 1] / q[..., 2]


def tono_sombra(env, HH):
    """Color de la sombra: el mismo fondo, más oscuro y apenas más cálido (oscurece la crema sin volverla gris)."""
    bg = np.asarray(Image.open(PUB / Path(env['src']).name).convert('RGB')).astype(np.float32) / 255
    import os
    if os.environ.get('FONDO_' + env['id']):   # revisar un fondo nuevo antes de publicarlo (placa + franja)
        bg = np.asarray(Image.open(os.environ['FONDO_' + env['id']]).convert('RGB')).astype(np.float32) / 255
    elif HH > bg.shape[0] and env.get('extension'):
        ext = np.asarray(Image.open(PUB / Path(env['extension']['src']).name).convert('RGB')).astype(np.float32) / 255
        bg = np.vstack([bg, ext])
    bg = bg[:HH]
    if bg.shape[0] < HH:
        bg = np.pad(bg, ((0, HH - bg.shape[0]), (0, 0), (0, 0)), mode='edge')
    # la pared sin las manchas de sol (mínimo local): en la sombra no queda sol moteado, sólo la luz del cielo
    # (factor de luz por píxel: conserva juntas, rombos y textura; apaga sólo las manchas de sol)
    L = cv2.medianBlur(np.clip(bg @ np.float32([.299, .587, .114]) * 255, 0, 255).astype(np.uint8), 21).astype(np.float32) / 255
    Lmin = cv2.GaussianBlur(cv2.erode(L, np.ones((31, 31), np.uint8)), (0, 0), 14)
    Lloc = cv2.GaussianBlur(L, (0, 0), 4)
    f = np.clip(Lmin / np.maximum(Lloc, 1e-3), .3, 1) * .78
    return np.clip(bg * f[..., None] * np.float32([1.0, .99, .97]), 0, 1)


def volumen(sil, caja, wz):
    """Lo sólido del mueble dentro de su caja. Cerrado: la caja entera. Abierto (estructura con patas): se mira
    el hueco de la silueta contra el muro y quedan el cajón de arriba, la repisa de abajo y cuatro patas."""
    m = (sil > .5).astype(np.uint8)
    hull = np.zeros_like(m); cv2.fillPoly(hull, [cv2.convexHull(cv2.findNonZero(m))], 1)
    hueco = cv2.morphologyEx(hull & (1 - m), cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    (x0, x1), (y0, y1), (z0, z1) = caja
    if hueco.sum() < .04 * hull.sum():
        return lambda X, Y, Z: np.ones_like(X), None
    n, lab, st, _ = cv2.connectedComponentsWithStats(hueco, 8)
    k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    zh = wz[lab == k]
    zd, zs = float(np.percentile(zh, 98)), float(np.percentile(zh, 2))     # bajo del cajón / sobre la repisa
    if zd - zs < .25:                     # sólo el hueco del lavamanos arriba: mueble cerrado
        return lambda X, Y, Z: np.ones_like(X), None
    pata = .035
    def ocupa(X, Y, Z):
        cajon = Z >= zd
        repisa = (Z <= zs) & (Z >= zs - .03)
        patas = ((X <= x0 + pata) | (X >= x1 - pata)) & ((Y >= y1 - pata) | (Y <= y0 + pata))
        return (cajon | repisa | patas).astype(np.float64)
    return ocupa, (zd, zs)


def sombra_rayos(ocupa, caja, HH, wx, wz, fx, fy, paso=3, n=28):
    """Sombra del sol trazada en 3D: desde cada punto del muro (y = 0) o del piso se sigue el rayo hacia el sol y
    se mira si cruza lo sólido del mueble (así pasa la luz entre las patas y bajo el cajón). Devuelve la oclusión
    ponderada por distancia y la distancia al mueble, a 1/paso de resolución."""
    wx_, wz_, fx_, fy_ = (a[::paso, ::paso].astype(np.float64) for a in (wx, wz, fx, fy))
    piso = wz_ < PISO_Z
    X = np.where(piso, fx_, wx_); Y = np.where(piso, fy_, 0.); Z = np.where(piso, PISO_Z, wz_)
    d = -SOL                                            # hacia el sol
    t0 = np.zeros_like(X); t1 = np.full_like(X, 9.)
    for p, di, (a, b) in ((X, d[0], caja[0]), (Y, d[1], caja[1]), (Z, d[2], caja[2])):
        ta, tb = (a - p) / di, (b - p) / di
        t0 = np.maximum(t0, np.minimum(ta, tb)); t1 = np.minimum(t1, np.maximum(ta, tb))
    hit = t1 > t0
    occ = np.zeros_like(X); tt = np.full_like(X, 9.)
    for k in range(n):
        t = t0 + (t1 - t0) * (k + .5) / n
        val = ocupa(X + d[0] * t, Y + d[1] * t, Z + d[2] * t) * hit
        tt = np.where((val > .5) & (t < tt), t, tt)
        occ = np.maximum(occ, val * np.exp(-t / 1.6))        # luz difusa: la sombra se aclara al alejarse
    return occ.astype(np.float32), np.where(tt < 9, tt, 0).astype(np.float32)


def silueta(src, HH):
    im = Image.open(PUB / Path(src).name).convert('RGBA')
    w, h = round(im.size[0] * K), round(im.size[1] * K)
    a = np.asarray(im.resize((w, h), Image.LANCZOS))[..., 3] / 255.
    out = np.zeros((HH, W)); hh = min(h, HH - Y0); out[Y0:Y0 + hh, X0:X0 + w] = a[:hh, :w]
    return out


def poligono(pts, HH):
    m = np.zeros((HH, W), np.float32); cv2.fillPoly(m, [np.int32([P(*p) for p in pts])], 1.0, cv2.LINE_AA); return m



SOL = np.array([0.7969, 0.29, -0.5299]); SOL /= np.linalg.norm(SOL)
LARGO = .45                      # fracción del largo físico de la sombra
ANG = 0.0698                     # diámetro angular del sol (rad)
OSC = .80                        # oscurecimiento de la sombra arrojada (luz del sol frente a la del cielo)
yy_, xx_ = None, None


def mapa_piso(HH):
    """Para cada píxel, el punto del piso (x, y) que se ve ahí (homografía de P en z = PISO_Z)."""
    s, d = [], []
    for x in np.linspace(-1.5, 2, 10):
        for y in np.linspace(-1.6, 0, 8):
            s.append([x, y]); d.append(P(x, y, PISO_Z))
    Hf, _ = cv2.findHomography(np.float32(d), np.float32(s))
    yy, xx = np.mgrid[0:HH, 0:W].astype(np.float32)
    q = Hf @ np.stack([xx.ravel(), yy.ravel(), np.ones(xx.size)])
    return (q[0] / q[2]).reshape(HH, W), (q[1] / q[2]).reshape(HH, W)


def mapa_pared(HH):
    yy, xx = np.mgrid[0:HH, 0:W].astype(np.float32)
    q = np.linalg.inv(HM) @ np.stack([xx.ravel(), yy.ravel(), np.ones(xx.size)])
    return (q[0] / q[2]).reshape(HH, W), (q[1] / q[2]).reshape(HH, W)


def golpe(px, py, pz, caja):
    """Distancia hacia el sol a la que el rayo desde (px,py,pz) entra en la caja (inf si no la toca)."""
    (x0, x1), (y0, y1), (z0, z1) = caja
    t0 = np.zeros_like(px); t1 = np.full_like(px, 1e9)
    for p, d, a, b in ((px, -SOL[0], x0, x1), (py, -SOL[1], y0, y1), (pz, -SOL[2], z0, z1)):
        ta, tb = (a - p) / d, (b - p) / d
        t0 = np.maximum(t0, np.minimum(ta, tb)); t1 = np.minimum(t1, np.maximum(ta, tb))
    return np.where(t1 > np.maximum(t0, 0), t0, np.inf)


def penumbra(dist_m, m, px_por_m):
    """Sombra con penumbra que crece con la distancia al mueble: mezcla de tres desenfoques."""
    out = np.zeros_like(m)
    dd = np.where(np.isfinite(dist_m), dist_m, 0)
    for lo, hi in ((0, .25), (.25, .7), (.7, 9)):
        sel = m * ((dd >= lo) & (dd < hi))
        s = max(.6, (lo + hi) / 2 * ANG / 2 * px_por_m) if hi < 9 else max(.6, 1.2 * ANG / 2 * px_por_m)
        out += cv2.GaussianBlur(sel, (0, 0), s)
    return np.clip(out, 0, 1)


def medida_lavamanos(lid):
    return lid.rsplit('-', 1)[1] if lid.endswith(('-40x30', '-48x38', '-48x43')) else '63x48'


def espejo(env, mid, HH, wx, wz, placa):
    """Espejo de arco que baja hasta el mesón (Nuevo clásico): ancho del mueble, base en el borde trasero del
    lavamanos más bajo de su medida (el espejo sigue por detrás de los más altos), marco negro mate de 1,2 cm
    como el perfil de la mampara. Devuelve RGBA (float 0..1) en el lienzo del ambiente, o None."""
    cfg = env.get('espejo')
    if not cfg:
        return None
    info = man['cabinet_info'][mid]; ancho = int(info['medida'].split('x')[0]) / 100
    sube = int(round(info.get('elevacion_px', 0)))
    zs = []
    for lid, b in man['basins'].items():
        if medida_lavamanos(lid) != info['medida']:
            continue
        s = silueta(b['src'], HH)
        if sube:
            s = np.roll(s, -sube, axis=0)
        # borde trasero del lavamanos en todo el ancho del espejo: el perfil inferior se apoya encima, completo
        cols = np.where(s.max(0) > .5)[0]
        c0, c1 = cols[0] + (cols[-1] - cols[0]) * .12, cols[0] + (cols[-1] - cols[0]) * .88
        tops = [(c, int(np.argmax(s[:, c] > .5))) for c in range(int(c0), int(c1), 4)]
        zs.append(float(np.percentile([wz[r, c] for c, r in tops], 92)))
    print('  espejo', mid, 'bordes', [round(z, 3) for z in zs])
    zb = max(zs) + .004
    w = ancho - .04; r = w / 2; zc = zb + cfg.get('alto', .95) - r
    # lados a plomo, como las demás verticales del fondo (cada columna, anclada en el mesón)
    xs = np.linspace(-2, 2, 400); ux = np.interp(np.arange(W, dtype=np.float32), [P(x, 0, zb)[0] for x in xs], xs)
    wx = np.broadcast_to(ux[None, :], wz.shape)
    dx = np.abs(wx); dz = wz - zc
    # distancia con signo al contorno (negativa dentro): rectángulo abajo, semicírculo arriba
    d_rect = np.maximum(dx - r, zb - wz)
    d_arco = np.hypot(dx, np.maximum(dz, 0)) - r
    d = np.where(wz > zc, d_arco, d_rect)
    px_m = float(np.linalg.norm(P(1, 0, zb) - P(0, 0, zb)))
    dentro = np.clip(.5 - d * px_m, 0, 1)
    vidrio = np.clip(.5 - (d + .012) * px_m, 0, 1)
    # reflejo: la pared crema de enfrente en penumbra, un poco más fría (vidrio), con degradé y dos brillos anchos
    crema = np.float32(cfg.get('reflejo', [196, 188, 176])) / 255
    t_ = np.clip((wz - zb) / (zc + r - zb), 0, 1)
    u_ = (wx + .35 * (wz - zb)) / max(w, .1)
    brillo = .06 * np.exp(-((u_ - .15) / .09) ** 2) + .04 * np.exp(-((u_ - .45) / .05) ** 2)
    ref = crema[None, None] * (.86 + .10 * t_)[..., None] + brillo[..., None]
    ref = ref * np.float32([.97, .99, 1.0]) + np.float32([0, .005, .012])
    marco = np.float32([.09, .09, .095])
    rgb = ref * vidrio[..., None] + marco * (dentro - vidrio)[..., None] / np.maximum(dentro, 1e-6)[..., None] * (dentro > 0)[..., None]
    rgb = np.where(vidrio[..., None] > 0, rgb / np.maximum(dentro, 1e-6)[..., None], rgb)
    # lo que cuelga delante de la pared (lámparas) queda delante del espejo
    if placa is not None:
        delante = cfg.get('delante')
        if delante:
            dm = (np.asarray(Image.open(A / delante).convert('L'))[:HH] > 127).astype(np.float32)
            dm = np.pad(dm, ((0, HH - dm.shape[0]), (0, 0)))
            dentro = dentro * (1 - dm)
    # sombrita suave del marco sobre la pared (mismo sol, 1,5 cm)
    off = (P(SOL[0] / SOL[1] * .015, 0, SOL[2] / SOL[1] * .015) - P(0, 0, 0))
    sh = cv2.warpAffine(dentro.astype(np.float32), np.float32([[1, 0, off[0]], [0, 1, off[1]]]), (W, HH))
    sh = .22 * cv2.GaussianBlur(sh, (0, 0), 4) * (1 - dentro)
    return np.clip(rgb, 0, 1), dentro, sh


# --solo a,b: recalcula solo esas sombras (muebles nuevos); las demás quedan como están
SOLO = set(sys.argv[sys.argv.index('--solo') + 1].split(',')) if '--solo' in sys.argv else None
ambientes = [e for e in man['environments'] if sys.argv[1] in ('todos', e['id'])]
for env in ambientes:
    amb = env['id']
    deco = A / f'mascaras/{amb}-decoracion.png'
    deco = (np.asarray(Image.open(deco).convert('L')) > 127).astype(np.float32) if deco.exists() else None
    cache = {}
    nuevas = {}
    for mid, src in env['shadows'].items():
        if mid not in man['cabinets'] or (SOLO and mid not in SOLO):
            continue
        HH = Image.open(PUB / Path(src).name).size[1]
        if HH not in cache:
            cache[HH] = (mapa_pared(HH), mapa_piso(HH))
        (wx, wz), (fx, fy) = cache[HH]
        info = man['cabinet_info'][mid]; ancho, fondo = (int(v) / 100 for v in info['medida'].split('x'))
        ac = next(iter(man['cabinets'][mid].values()))
        sil = np.maximum.reduce([silueta(v['src'], HH) for v in ac.values() if isinstance(v, dict) and 'src' in v])
        m = (sil > .5).astype(np.uint8)
        a_piso = 'elevacion_px' in info
        cols = np.where(m.any(0))[0]; xl = cols[0] + 4
        zb = PISO_Z if a_piso else float(inv_pared(xl, np.where(m[:, xl])[0].max())[1])
        # cubierta a 80 cm del piso (más la elevación de los muebles a piso); el lavamanos suma unos 4 cm
        v_px = float(np.linalg.norm(P(0, 0, 1) - P(0, 0, 0)))
        zt = PISO_Z + .80 + info.get('elevacion_px', 0) / v_px + .04
        # Sombra suave y dilatada (2026-12-23, revisión del usuario): la silueta real del mueble (con su lavamanos
        # encima y la luz que pasa entre las patas) se barre en la dirección del sol, recortada al 45 % del largo
        # físico (la luz de la ventana es difusa), y se desenfoca más cuanto más lejos cae. Una sola sombra: sin halo
        # alrededor de la silueta (el mueble va contra el muro) ni huella aparte.
        caja = ((-ancho / 2, ancho / 2), (-fondo, 0.), (zb, zt))
        ocupa, partes = volumen(sil, caja, wz)
        if partes: print('  abierto', mid, 'cajón desde z', round(partes[0], 2), 'repisa z', round(partes[1], 2))
        occ, dist = sombra_rayos(ocupa, caja, HH, wx, wz, fx, fy)
        # penumbra que crece con la distancia al mueble (como las manchas de hojas: suave cerca, difusa lejos)
        cerca = cv2.GaussianBlur(occ, (0, 0), 5); lejos = cv2.GaussianBlur(occ, (0, 0), 16)
        dl = cv2.GaussianBlur(dist, (0, 0), 4)
        mz = np.clip(dl / .7, 0, 1)
        acum = cv2.resize(cerca * (1 - mz) + lejos * mz, (W, HH), interpolation=cv2.INTER_LINEAR)
        # el sol viene de arriba: en el muro la sombra no puede subir por encima de la cubierta (sin franja sobre el mueble)
        a_s = OSC * acum * (1 - m)
        # Apoyo en el piso: la huella del mueble en el piso, apretada en la base de los muebles a piso (contacto)
        # y amplia y tenue bajo los suspendidos. Sólo en el piso: nada de halo contra el muro.
        esq = np.float32([P(x, y, PISO_Z)[:2] for x, y in ((-ancho / 2, 0), (ancho / 2, 0), (ancho / 2, -fondo), (-ancho / 2, -fondo))])
        huella = np.zeros((HH, W), np.float32); cv2.fillPoly(huella, [np.round(esq).astype(np.int32)], 1)
        alto = zb - PISO_Z
        if a_piso:
            a_f = .22 * cv2.GaussianBlur(huella, (0, 0), 5) + .14 * cv2.GaussianBlur(huella, (0, 0), 28)
        else:
            a_f = .26 * np.exp(-alto / 1.0) * cv2.GaussianBlur(huella, (0, 0), 14 + 60 * alto)
        a_f = a_f * (1 - m)
        alfa = np.maximum(a_s, a_f)
        # Silueta rellena (2026-12-24, revisión del usuario): bajo el mueble la sombra no se ve, pero si queda un
        # hueco con su forma, al cambiar de mueble (o si la capa se escala distinto) asoma como un recorte claro.
        # Se rellena por convolución normalizada desde el borde: la placa queda continua y se funde sin contorno.
        # solo dentro de la silueta (+2 px de antialias): fuera de ella, y entre barras de las estructuras abiertas, nada cambia
        dentro_m = cv2.dilate(m, np.ones((5, 5), np.uint8)).astype(np.float32)
        fuera = 1 - dentro_m
        # relleno armónico (inpaint a 1/4 de resolución): continuo, sin escalones ni contorno; el promedio a 1/4
        # excluye el hueco, así el valor junto al borde es el de la sombra de al lado
        h4, w4 = alfa.shape[0] // 4, alfa.shape[1] // 4
        f4 = cv2.resize(fuera, (w4, h4), interpolation=cv2.INTER_AREA)
        a4 = cv2.resize(alfa * fuera, (w4, h4), interpolation=cv2.INTER_AREA) / np.maximum(f4, 1e-6)
        m4 = (f4 < .999).astype(np.uint8)
        r4 = cv2.inpaint(np.clip(a4 * 255, 0, 255).astype(np.uint8), m4, 25, cv2.INPAINT_NS).astype(np.float32) / 255
        r4 = np.where(m4 > 0, cv2.GaussianBlur(r4, (0, 0), 3), r4)
        relleno = cv2.resize(r4, (alfa.shape[1], alfa.shape[0]), interpolation=cv2.INTER_LINEAR)
        fuera = 1 - cv2.GaussianBlur(dentro_m, (0, 0), 1.2) * dentro_m   # borde de 1-2 px, siempre dentro de la silueta
        alfa = alfa * fuera + relleno * (1 - fuera)
        # sin corte recto abajo: se apaga antes del borde inferior de la capa
        if not a_piso:
            alfa *= np.clip((HH - 1 - np.arange(HH, dtype=np.float32))[:, None] / 90, 0, 1)
        if deco is not None:
            dd = deco[:HH] if deco.shape[0] >= HH else np.pad(deco, ((0, HH - deco.shape[0]), (0, 0)))
            alfa *= 1 - .5 * cv2.GaussianBlur(dd, (0, 0), 15)   # suave: sin cortes en la bañera
        rgb = tono_sombra(env, HH)
        esp = espejo(env, mid, HH, wx, wz, True)
        if esp is not None:
            e_rgb, e_a, e_sh = esp
            alfa = np.maximum(alfa, e_sh)
            a_tot = e_a + alfa * (1 - e_a)
            rgb = (e_rgb * e_a[..., None] + rgb * (alfa * (1 - e_a))[..., None]) / np.maximum(a_tot, 1e-6)[..., None]
            alfa = a_tot
        rgba = np.dstack([np.clip(rgb * 255 + .5, 0, 255).astype(np.uint8), np.clip(alfa * 255, 0, 255).astype(np.uint8)])
        nuevas[mid] = Image.fromarray(rgba, 'RGBA')
        print(amb, mid, f'caja z {zb:.2f}..{zt:.2f}, fondo {fondo:.2f}, alfa máx {alfa.max():.2f}', flush=True)
    if '--publicar' not in sys.argv:
        for mid, im in nuevas.items():
            im.save(A / f'revision/sombra-dia-{amb}-{mid}.png')
        continue
    for mid, im in nuevas.items():
        buf = io.BytesIO(); im.save(buf, 'WEBP', lossless=True, method=6); dat = buf.getvalue()
        dst = f'v5-sombra-{amb}-{mid}.{hashlib.sha256(dat).hexdigest()[:12]}.webp'
        (PUB / dst).write_bytes(dat)
        env['shadows'][mid] = '/images/muebles/capas-63x48-v5/' + dst
    env['sombras'] = {'tipo': 'dia', 'script': 'scripts/mix-match/sombra-dia-v5.py'}
if '--publicar' in sys.argv:
    crudo = MAN.read_bytes()
    texto = json.dumps(man, ensure_ascii=False, indent=2 if b'\n  "' in crudo else 1)
    if b'\r\n' in crudo:
        texto = texto.replace('\n', '\r\n')
    MAN.write_bytes(texto.encode('utf-8') + (b'\n' if crudo.endswith(b'\n') else b''))
    print('PUBLICADO', [e['id'] for e in ambientes])
