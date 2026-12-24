"""Sombras de noche (Opción F, escena v5): de noche la luz viene de los downlights del techo y de los apliques sobre el
espejo, no de la ventana. Cada sombra se arma desde la geometría del mueble (ancho y fondo de su medida, alto medido en
su silueta) con la cámara v5: huella en el piso bajo el mueble, más difusa cuanto más alto cuelga; oclusión suave de la
pared bajo el mueble y alrededor de la silueta; contacto fino en el borde. Sin bandas laterales: el mueble queda empotrado.
Reemplaza las sombras de muebles del ambiente (las del sol del Moderno) y respeta la máscara de decoración (bañera).

  python scripts/mix-match/sombra-noche-v5.py <ambiente> [--publicar]
Correr después de agregar-ambiente-ia-v5.py (y de --solo-sombras de los muebles a piso); no hace falta contacto-sombra.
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
amb = sys.argv[1]
env = next(e for e in man['environments'] if e['id'] == amb)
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


def silueta(src, HH):
    im = Image.open(PUB / Path(src).name).convert('RGBA')
    w, h = round(im.size[0] * K), round(im.size[1] * K)
    a = np.asarray(im.resize((w, h), Image.LANCZOS))[..., 3] / 255.
    out = np.zeros((HH, W)); hh = min(h, HH - Y0); out[Y0:Y0 + hh, X0:X0 + w] = a[:hh, :w]
    return out


def poligono(pts, HH):
    m = np.zeros((HH, W), np.float32); cv2.fillPoly(m, [np.int32([P(*p) for p in pts])], 1.0, cv2.LINE_AA); return m


deco = A / f'mascaras/{amb}-decoracion.png'
deco = (np.asarray(Image.open(deco).convert('L')) > 127).astype(np.float32) if deco.exists() else None
nuevas = {}
for mid, src in env['shadows'].items():
    if mid not in man['cabinets']:
        continue
    HH = Image.open(PUB / Path(src).name).size[1]
    info = man['cabinet_info'][mid]; ancho, fondo = (int(v) / 100 for v in info['medida'].split('x'))
    ac = next(iter(man['cabinets'][mid].values()))
    sil = np.maximum.reduce([silueta(v['src'], HH) for v in ac.values() if isinstance(v, dict) and 'src' in v])
    m = (sil > .5).astype(np.uint8)
    a_piso = 'elevacion_px' in info
    if a_piso:
        zb = PISO_Z
    else:  # canto inferior trasero izquierdo: punto más bajo de la silueta en su borde izquierdo (sobre la pared)
        cols = np.where(m.any(0))[0]; xl = cols[0] + 4
        zb = float(inv_pared(xl, np.where(m[:, xl])[0].max())[1])
    alto = zb - PISO_Z
    hpx = float(np.linalg.norm(P(0, -fondo / 2, zb) - P(0, -fondo / 2, PISO_Z)))
    # huella en el piso, bajo el mueble: los downlights están arriba y un poco al frente (sale un poco hacia delante)
    hu = poligono([(-ancho / 2, 0, PISO_Z), (ancho / 2, 0, PISO_Z), (ancho / 2, -fondo - .03, PISO_Z), (-ancho / 2, -fondo - .03, PISO_Z)], HH)
    s_h = 4 + .09 * hpx
    a_h = (.62 if a_piso else .55 * math.exp(-alto / 1.5)) * cv2.GaussianBlur(hu, (0, 0), s_h)
    a_h2 = (.25 if a_piso else .18) * cv2.GaussianBlur(hu, (0, 0), 3 * s_h + 10)
    # pared bajo el mueble: oclusión que se apaga hacia el piso
    a_p = np.zeros((HH, W), np.float32)
    if alto > .02:
        pa = poligono([(-ancho / 2 + .01, 0, zb), (ancho / 2 - .01, 0, zb), (ancho / 2 - .01, 0, PISO_Z), (-ancho / 2 + .01, 0, PISO_Z)], HH)
        yy = np.mgrid[0:HH, 0:W][0].astype(np.float32)
        y_top = P(0, 0, zb)[1]
        a_p = .38 * cv2.GaussianBlur(pa * np.clip(1 - (yy - y_top) / (hpx * 1.1), 0, 1), (0, 0), 10)
    # oclusión ambiental alrededor de la silueta y contacto fino en el borde
    d = cv2.distanceTransform(1 - m, cv2.DIST_L2, 5)
    a_ao = .16 * cv2.GaussianBlur(sil.astype(np.float32), (0, 0), 16)
    a_c = .45 * np.exp(-d / 3.0) * (1 - m)
    alfa = 1 - (1 - a_h) * (1 - a_h2) * (1 - a_p) * (1 - a_ao) * (1 - a_c)
    if deco is not None:
        dd = deco[:HH] if deco.shape[0] >= HH else np.pad(deco, ((0, HH - deco.shape[0]), (0, 0)))
        alfa *= 1 - cv2.GaussianBlur(dd, (0, 0), 1)
    rgba = np.dstack([np.full((HH, W, 3), (18, 14, 12), np.uint8), np.clip(alfa * 255, 0, 255).astype(np.uint8)])
    nuevas[mid] = Image.fromarray(rgba, 'RGBA')
    print(mid, f'alto {alto:.2f} m, caída {hpx:.0f} px, alfa máx {alfa.max():.2f}')

if '--publicar' in sys.argv:
    for mid, im in nuevas.items():
        buf = io.BytesIO(); im.save(buf, 'WEBP', lossless=True, method=6); dat = buf.getvalue()
        dst = f'v5-sombra-{amb}-{mid}.{hashlib.sha256(dat).hexdigest()[:12]}.webp'
        (PUB / dst).write_bytes(dat)
        viejo = Path(env['shadows'][mid]).name
        env['shadows'][mid] = '/images/muebles/capas-63x48-v5/' + dst
        if viejo != dst:
            (PUB / viejo).unlink(missing_ok=True)
    env['sombras'] = {'tipo': 'noche', 'script': 'scripts/mix-match/sombra-noche-v5.py'}
    crudo = MAN.read_bytes()
    texto = json.dumps(man, ensure_ascii=False, indent=2 if b'\n  "' in crudo else 1)
    if b'\r\n' in crudo:
        texto = texto.replace('\n', '\r\n')
    MAN.write_bytes(texto.encode('utf-8') + (b'\n' if crudo.endswith(b'\n') else b''))
    print('PUBLICADO', amb, len(nuevas))
