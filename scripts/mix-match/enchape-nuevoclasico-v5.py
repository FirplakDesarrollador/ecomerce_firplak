"""Enchape del Nuevo clásico en perspectiva (Opción F, escena v5).

La placa generada traía las juntas horizontales de la cerámica crema y de los azulejos azul marino casi planas,
fuera del punto de fuga de la unión pared-piso, del borde de la bañera y del mueble. Aquí se corrigen con la
misma cámara de las capas de producto:
  - cerámica crema de la pared del fondo (60 x 120 cm): se borran las juntas horizontales generadas y se dibuja
    la junta real a 120 cm del piso; las verticales generadas ya caen en su sitio y se dejan;
  - azulejo azul marino (7,5 x 30 cm, a hueso) de la pared del fondo sobre la bañera y de la pared lateral: se
    rehace la retícula en perspectiva conservando la luz de la placa (sombreado sin juntas) y la mampara.
El faldón de la bañera ya trae sus juntas en su sitio (cada 60 cm) y no se toca.

  python scripts/mix-match/enchape-nuevoclasico-v5.py entrada.png salida.png [--debug carpeta]
"""
import json, math, sys
from pathlib import Path
import numpy as np, cv2
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / 'assets-fuente/generativo-63x48/ambientes-v5'
PUB = ROOT / 'public/images/muebles/capas-63x48-v5'
MAN = PUB / 'manifest.json'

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


def Pv(x, y, z):
    """P vectorizado (arrays que se difunden)."""
    x, y, z = np.broadcast_arrays(np.float64(x), np.float64(y), np.float64(z))
    p = np.stack([x - C[0], y - C[1], z - C[2]], -1) @ R          # = (R.T @ (p - C)) por fila
    cx = W / 2 + (p[..., 0] / -p[..., 2] * FOC - sx) * W
    cy = H / 2 - (p[..., 1] / -p[..., 2] * FOC - sy) * W
    q = np.stack([cx, cy, np.ones_like(cx)], -1) @ G.T
    return q[..., 0] / q[..., 2], q[..., 1] / q[..., 2]


def z_plomo(u_col, plano, HH):
    """Altura z por píxel con verticales a plomo: la columna c es la vertical del mundo en u_col[c] y la fila sale de
    la cámara a lo largo de esa vertical (así las horizontales van a su punto de fuga y coinciden en las esquinas)."""
    zg = np.linspace(-.6, 4, 231)
    _, filas = plano(u_col[None, :], zg[:, None])
    out = np.empty((HH, W), np.float32); rr = np.arange(HH, dtype=np.float64)
    for c in range(W):
        f = filas[:, c]; o = np.argsort(f)
        out[:, c] = np.interp(rr, f[o], zg[o], left=zg[o][0], right=zg[o][-1])
    return out


def inv_pared(px, py):
    q = np.linalg.inv(HM) @ [px, py, 1]; return q[:2] / q[2]


XB, XR, TB, YB = .89, 1.64, .26, -1.75     # bañera: x de XB a XR (pared lateral), y de YB a 0, borde a TB
JUNTA_Z = PISO_Z + 1.20                     # junta horizontal de la cerámica crema (piezas de 60 x 120)
AZ_W, AZ_H = .075, .30                      # azulejo azul marino
OCT, ROMBO = .20, .025                      # piso: octágono de 20 cm y rombo negro (media diagonal 2,5 cm)
# mampara de vidrio sobre el borde de la bañera: plano x = MX, de la pared (y = 0) a MY, tramo recto hasta MZ y
# arco de medio punto; medida en la placa (pies de los perfiles en (1337, 665) y (1667, 890))
MX, MY, MZ, PERFIL = .958, -.785, 1.15, .012


def mapa_plano(fun, HH, u_rng, v_rng):
    """Homografía plano (u, v) -> placa a partir de puntos proyectados; devuelve u, v por píxel."""
    s, d = [], []
    for u in np.linspace(*u_rng, 9):
        for v in np.linspace(*v_rng, 9):
            s.append([u, v]); d.append(fun(u, v))
    Hh, _ = cv2.findHomography(np.float32(d), np.float32(s))
    yy, xx = np.mgrid[0:HH, 0:W].astype(np.float32)
    q = Hh @ np.stack([xx.ravel(), yy.ravel(), np.ones(xx.size)])
    return (q[0] / q[2]).reshape(HH, W), (q[1] / q[2]).reshape(HH, W)


def cobertura(u, du, paso, ancho):
    """Fracción de píxel cubierta por juntas de `ancho` (m) cada `paso` (m); du = tamaño del píxel en m."""
    r = np.abs((u / paso + .5) % 1 - .5) * paso          # distancia en m a la junta más cercana
    return np.clip((ancho / 2 + du / 2 - r) / np.maximum(du, 1e-6), 0, 1)


def poligono(pts, HH):
    m = np.zeros((HH, W), np.uint8); cv2.fillPoly(m, [np.round(np.float32(pts)).astype(np.int32)], 1); return m.astype(bool)


def main():
    ent, sal = sys.argv[1], sys.argv[2]
    dbg = Path(sys.argv[sys.argv.index('--debug') + 1]) if '--debug' in sys.argv else None
    im = np.asarray(Image.open(ent).convert('RGB')).astype(np.float32)
    HH = im.shape[0]
    out = im.copy()
    L = im @ np.float32([.299, .587, .114])

    # ---- pared del fondo (plano y = 0): coordenadas (x, z) por píxel
    q = np.linalg.inv(HM) @ np.stack([*np.mgrid[0:HH, 0:W][::-1].reshape(2, -1).astype(np.float32), np.ones(HH * W, np.float32)])
    wx, wz = (q[0] / q[2]).reshape(HH, W), (q[1] / q[2]).reshape(HH, W)

    # ---- 1. cerámica crema: fuera las juntas horizontales generadas, junta real a JUNTA_Z
    crema = poligono([P(-3, 0, PISO_Z), P(XB, 0, PISO_Z), P(XB, 0, 4), P(-3, 0, 4)], HH)
    sat = im.max(2) - im.min(2)
    crema &= (sat < 110) & (L > 110)              # incluye el halo cálido de las lámparas
    k = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 9))
    resp = cv2.morphologyEx(L, cv2.MORPH_BLACKHAT, k) + cv2.morphologyEx(L, cv2.MORPH_TOPHAT, k)
    lin = ((resp > 10) & crema).astype(np.uint8)
    lin = cv2.dilate(lin, np.ones((3, 1), np.uint8))
    lin = cv2.morphologyEx(lin, cv2.MORPH_OPEN, np.ones((1, 31), np.uint8))   # sólo trazos casi horizontales
    n, lab, st, _ = cv2.connectedComponentsWithStats(lin, 8)
    juntas = np.zeros_like(lin)
    for i in range(1, n):
        x, y, w_, h_, a = st[i]
        if w_ > 200 and a < 9 * w_:
            juntas[lab == i] = 1
    juntas = cv2.dilate(juntas, np.ones((5, 3), np.uint8))
    if juntas.any():
        out = cv2.inpaint(np.clip(out, 0, 255).astype(np.uint8), juntas, 5, cv2.INPAINT_TELEA).astype(np.float32)
    # entre la esquina de la bañera y el perfil de la mampara sólo va crema: se copia la crema vecina de la
    # izquierda siguiendo la fuga de las horizontales
    T0g = .238
    c_xb0, c_mx0 = int(np.floor(P(XB, 0, T0g)[0])) - 2, int(np.ceil(P(MX, 0, T0g)[0])) + 1
    ancho_c = c_mx0 - c_xb0 + 6
    pend = (P(-1, 0, 1)[1] - P(1, 0, 1)[1]) / (P(-1, 0, 1)[0] - P(1, 0, 1)[0])
    yy_, xx_ = np.mgrid[0:HH, 0:W].astype(np.float32)
    cuna = (xx_ >= c_xb0) & (xx_ < c_mx0) & (yy_ < np.interp(xx_, *zip(*[P(x, 0, T0g) for x in np.linspace(.5, 1.2, 30)])) + 1)
    src = cv2.remap(out, (xx_ - ancho_c).astype(np.float32), (yy_ - pend * ancho_c).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    ac = cv2.GaussianBlur(cuna.astype(np.float32), (0, 0), 1.2)[..., None]
    out = out * (1 - ac) + src * ac
    crema |= cuna
    # la junta nueva: perfil de las verticales que ya trae la placa (un poco más oscura, 3 mm)
    dz = np.abs(np.gradient(wz, axis=0)) + 1e-6
    cob = cobertura(wz - JUNTA_Z, dz, 100.0, .003) * crema * (wz < JUNTA_Z + .05)
    out *= 1 - .16 * cob[..., None]

    # ---- 2. azulejo azul marino: pared del fondo sobre la bañera y pared lateral (x = XR)
    lat_y, lat_z = mapa_plano(lambda y, z: P(XR, y, z), HH, (YB, 0), (TB, 2.8))
    fondo = poligono([P(XB - .1, 0, TB), P(XR, 0, TB), P(XR, 0, 4), P(XB - .1, 0, 4)], HH)
    lateral = poligono([P(XR, 0, TB), P(XR, YB, TB), P(XR, YB, 4), P(XR, 0, 4)], HH) & ~fondo
    azul = (im[..., 2] > im[..., 0] + 12) & (L < 120)
    # borde izquierdo del azulejo tal como lo trae la placa (columna donde empieza el azul a media altura)
    filas = slice(int(P(XB, 0, 1.2)[1]), int(P(XB, 0, .5)[1]))
    x_ini = int(np.median([np.argmax(r) for r in (L[filas, 1250:1500] < 105)])) + 1250   # primer píxel no crema
    xb = XB                                        # el azulejo arranca en la esquina de la bañera
    # borde real de la bañera contra la pared del fondo en la placa (algo más bajo que el de la guía)
    def borde(x):
        for z in np.arange(TB + .15, TB - .3, -.004):
            px, py = P(x, 0, z)
            if L[int(py), int(px)] > 135:
                return z
        return TB
    T0 = float(np.median([borde(x) for x in np.linspace(1.05, 1.5, 7)]))
    # Verticales a plomo (como las juntas verticales de la crema, la ventana y el faldón de la placa): cada columna de
    # píxeles es una vertical del mundo, anclada en el borde de la bañera; las horizontales van a su punto de fuga.
    cols = np.arange(W, dtype=np.float32)
    xs = np.linspace(-3, 3, 600); u_fondo = np.interp(cols, [P(x, 0, T0)[0] for x in xs], xs)
    ys = np.linspace(.5, -3, 600); u_lat = -np.interp(cols, [P(XR, y, T0)[0] for y in ys], ys)
    zf = z_plomo(u_fondo, lambda u, z: Pv(u, 0, z), HH)          # pared del fondo
    zl = z_plomo(u_lat, lambda u, z: Pv(XR, -u, z), HH)          # pared lateral
    c_esq = P(XR, 0, T0)[0]
    c_mx = P(MX, 0, T0)[0]                       # eje del perfil de la mampara: el azulejo arranca ahí
    fondo = ((cols >= c_mx) & (cols < c_esq))[None, :] & (zf > T0)
    lateral = (cols >= c_esq)[None, :] & (zl > T0)
    zona = fondo | lateral
    marco = (im.max(2) < 40) & (sat < 10)                       # perfil negro de la mampara: se conserva
    marco = cv2.dilate(marco.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    # color y luz de la placa sin juntas: fuera lo que no es azulejo (bañera, perfil), apertura (quita las juntas
    # claras) y suavizado
    azul_placa = cv2.morphologyEx(azul.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8)).astype(bool)
    val = (zona & azul_placa & ~marco).astype(np.float32)   # color sólo de donde la placa ya era azulejo
    rel = np.broadcast_to(im[val > 0].mean(0), im.shape).copy()
    for s_ in (60, 25, 8):                          # relleno desde el azulejo vecino, de lejos a cerca
        den = cv2.GaussianBlur(val, (0, 0), s_)
        num = cv2.GaussianBlur(im * val[..., None], (0, 0), s_)
        ok = den > .05
        rel[ok] = (num / np.maximum(den, 1e-6)[..., None])[ok]
    im_z = np.where(val[..., None] > 0, im, rel)
    abierto = cv2.morphologyEx(np.clip(im_z, 0, 255).astype(np.uint8), cv2.MORPH_OPEN, np.ones((15, 15), np.uint8)).astype(np.float32)
    abierto = cv2.GaussianBlur(abierto, (0, 0), 2.5)
    base = float(np.median(L[zona & azul]))
    lum = (abierto @ np.float32([.299, .587, .114])) / base
    col_ju = np.float32([214, 212, 206])
    u = np.where(lateral, u_lat[None, :], u_fondo[None, :]); v = np.where(lateral, zl, zf)
    du = np.hypot(*np.gradient(u)) + 1e-6; dv = np.hypot(*np.gradient(v)) + 1e-6
    ch = np.where(v < T0 + .012, 0, cobertura(v - T0, dv, AZ_H, .003))   # sin junta horizontal pegada al borde
    cj = np.maximum(cobertura(u - MX, du, AZ_W, .003), ch)               # las verticales sí llegan al borde
    pid = (np.floor((u - MX) / AZ_W) * 7919 + np.floor((v - T0) / AZ_H) * 104729).astype(np.int64)
    var = 1 + .035 * (((pid * 2654435761) % 1000) / 1000 - .5)
    tile = abierto * var[..., None]
    grout = np.minimum(col_ju[None, None] * np.clip(lum, .3, 1.6)[..., None] ** .8 * .92, 238)
    nuevo = tile * (1 - cj[..., None]) + grout * cj[..., None]
    col_az = abierto[zona & azul].mean(0)
    # contacto con el borde de la bañera: una sombra mínima en la última hilada
    nuevo *= (1 - .10 * np.clip(1 - (v - T0) / .012, 0, 1))[..., None]
    # borde inferior antialiasado (fracción de píxel por encima del borde de la bañera); los lados son columnas
    lado = (((cols >= c_mx) & (cols < c_esq))[None, :] | (cols >= c_esq)[None, :])
    a = (np.clip((v - T0) / dv + .5, 0, 1) * lado)[..., None]
    # el borde de la bañera queda recto: donde la placa dejaba la bañera más abajo que la última hilada, el
    # borde blanco de la bañera sube hasta ella (color del propio borde, columna a columna)
    Lo = cv2.blur(out @ np.float32([.299, .587, .114]), (9, 1))      # sin las juntas verticales finas
    cc = np.arange(int(c_mx) + 2, W); rts, rs, colr = [], [], []
    for c in cc:
        zc_ = zl[:, c] if c >= c_esq else zf[:, c]
        rT = int(np.argmax(zc_ <= T0)); r = rT
        while r < min(rT + 30, HH - 8) and not (Lo[r:r + 5, c] > 150).all():
            r += 1
        rts.append(rT); rs.append(r); colr.append(out[min(r + 2, HH - 6):min(r + 6, HH - 2), c].mean(0))
    rs = np.array(rs, np.float32); colr = np.array(colr, np.float32)
    # bordes y color suavizados a lo largo de la bañera: sin dientes ni bloques
    rs = np.maximum.reduce([np.roll(rs, k) for k in range(-6, 7)])
    colr = cv2.GaussianBlur(colr[None], (0, 0), 6)[0]
    for c, rT, r, col in zip(cc, rts, rs, colr):
        r = int(min(r, rT + 30))
        if r > rT - 2:
            out[max(rT - 2, 0):r, c] = col
    out = out * (1 - a) + nuevo * a
    # ---- 3. mampara: fuera el perfil generado (a plomo) y perfil nuevo en perspectiva, al mismo punto de fuga
    caja = poligono([(1240, 0), (1780, 0), (1780, 960), (1240, 960)], HH)
    Lm = cv2.medianBlur(np.clip(L, 0, 255).astype(np.uint8), 15).astype(np.float32)
    viejo = (marco | ((L < Lm - 35) & (sat < 25))) & caja & ~zona
    if viejo.any():
        out = cv2.inpaint(np.clip(out, 0, 255).astype(np.uint8), cv2.dilate(viejo.astype(np.uint8), np.ones((3, 3), np.uint8)),
                          4, cv2.INPAINT_TELEA).astype(np.float32)
    r = -MY / 2
    pts = [(MX, 0, z) for z in np.linspace(T0, MZ, 40)]
    pts += [(MX, -r + r * math.cos(a), MZ + r * math.sin(a)) for a in np.linspace(0, math.pi, 120)]
    pts = [(MX, y, z) if False else (MX, y, z) for _, y, z in pts]
    pts += [(MX, MY, z) for z in np.linspace(MZ, T0, 40)]
    pts += [(MX, y, T0) for y in np.linspace(MY, 0, 60)]          # perfil de la base, sobre el borde de la bañera
    SS = 4
    lienzo = np.zeros((HH * SS, W * SS), np.uint8)
    xy = np.array([[P(X, Y, T0)[0], P(X, Y, Z)[1]] for X, Y, Z in pts]) * SS   # perfiles a plomo
    grosor = PERFIL * float(np.linalg.norm(P(MX, 0, 1) - P(MX, 0, 1 + 1))) * SS
    cv2.polylines(lienzo, [np.round(xy).astype(np.int32)], True, 255, max(1, int(round(grosor))), cv2.LINE_8)
    perfil = cv2.resize(lienzo, (W, HH), interpolation=cv2.INTER_AREA).astype(np.float32)[..., None] / 255
    out = out * (1 - perfil) + np.float32([20, 20, 22]) * perfil
    # ---- 4. piso: octágonos blancos con rombo negro, alineados con las paredes y a sus puntos de fuga
    s_, d_ = [], []
    for x in np.linspace(-2, XB, 10):
        for y in np.linspace(-2.2, 0, 8):
            s_.append([x, y]); d_.append(P(x, y, PISO_Z))
    Hf, _ = cv2.findHomography(np.float32(d_), np.float32(s_))
    qf = Hf @ np.stack([*np.mgrid[0:HH, 0:W][::-1].reshape(2, -1).astype(np.float32), np.ones(HH * W, np.float32)])
    fx, fy = (qf[0] / qf[2]).reshape(HH, W), (qf[1] / qf[2]).reshape(HH, W)
    piso = (wz < PISO_Z) & (fx < XB) & (fy < 0) & (fy > -6)
    # luz de la placa sin el dibujo generado: fuera rombos (inpaint) y juntas (mediana)
    oscuro = cv2.dilate(((L < 95) & piso).astype(np.uint8), np.ones((7, 7), np.uint8))
    limpio = cv2.inpaint(np.clip(im, 0, 255).astype(np.uint8), oscuro, 7, cv2.INPAINT_TELEA)
    limpio = cv2.medianBlur(limpio, 7).astype(np.float32)
    du_ = np.hypot(*np.gradient(fx)) + 1e-6
    a_ = fx / OCT; b_ = fy / OCT
    ra, rb = (a_ - np.round(a_)) * OCT, (b_ - np.round(b_)) * OCT       # m al nodo más cercano
    d_rombo = np.abs(ra) + np.abs(rb) - ROMBO
    d_lin = np.minimum(np.abs(ra), np.abs(rb))
    junta = np.clip((.0015 + du_ / 2 - np.where(d_rombo > 0, np.minimum(d_lin, d_rombo / 1.414), 9)) / du_, 0, 1)
    rombo = np.clip((-d_rombo / 1.414) / du_ + .5, 0, 1)
    Lp = limpio @ np.float32([.299, .587, .114])
    ref = np.percentile(Lp[piso], 60)
    negro = np.float32([30, 30, 33])[None, None] * np.clip(Lp / ref, .5, 1.8)[..., None] ** 1.2
    piso_rgb = limpio * (1 - .14 * junta[..., None])
    piso_rgb = piso_rgb * (1 - rombo[..., None]) + negro * rombo[..., None]
    dzw = np.abs(np.gradient(wz, axis=0)) + 1e-6; dfx = np.hypot(*np.gradient(fx)) + 1e-6
    ap = (np.clip((PISO_Z - wz) / dzw + .5, 0, 1) * np.clip((XB - fx) / dfx + .5, 0, 1) * (fy < 0) * (fy > -6))[..., None]
    out = out * (1 - ap) + piso_rgb * ap
    # ---- 5. pie del faldón y de la pared: llegan hasta su línea con el piso (fuera la franja de piso viejo y la
    # doble línea); se prolongan copiando a plomo desde arriba y llevan una sombra de contacto mínima
    def pie(c0, c1, linea, K):
        for c in range(max(c0, 0), min(c1, W)):
            rl = linea(c)
            r1 = int(math.floor(rl)); r0 = r1 - K
            if r0 - K < 0 or r1 >= HH:
                continue
            seg = out[r0 - K:r0, c].copy()
            n_ = r1 - r0; f = 6
            mezcla = np.clip(np.arange(n_) / f, 0, 1)[:, None]          # costura suave arriba
            out[r0:r1, c] = out[r0:r1, c] * (1 - mezcla) + seg[-n_:] * mezcla
            d = rl - np.arange(r1 - 8, r1 + 1)
            out[r1 - 8:r1 + 1, c] *= (1 - .16 * np.clip(1 - d / 8, 0, 1))[:, None]
    lf = [P(XB, y, PISO_Z) for y in np.linspace(.2, -3, 60)]
    lx, ly = np.array(lf).T
    c_pie = int(P(XB, 0, PISO_Z)[0])
    pie(c_pie, W, lambda c: np.interp(c, lx, ly), 40)
    lw = [P(x, 0, PISO_Z) for x in np.linspace(-3, XB, 60)]
    wx_, wy_ = np.array(lw).T
    pie(0, c_pie, lambda c: np.interp(c, wx_, wy_), 30)
    Image.fromarray(np.clip(out, 0, 255).round().astype(np.uint8)).save(sal)
    if dbg:
        dbg.mkdir(parents=True, exist_ok=True)
        Image.fromarray((juntas * 255).astype(np.uint8)).save(dbg / 'juntas-borradas.png')
        Image.fromarray((zona * 255).astype(np.uint8)).save(dbg / 'zona-azul.png')
    print('borde bañera z', round(T0, 3), '| juntas crema borradas px', int(juntas.sum()), '| azul base', round(float(base), 1), col_az.round(0))


if __name__ == '__main__':
    main()
