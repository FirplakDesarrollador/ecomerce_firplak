"""Sube el toallero y la toalla del fondo IA publicado a su nueva altura 3D (flujo 87890707, 2026-12-11: la
tapa del mueble pasa de 77 a 80 cm del piso y la toalla acompaña al lavamanos, +3 cm).

La toalla de la Opción F es la de la imagen IA aprobada (fondo B), no la 3D. Se traslada en 2D con el
desplazamiento medido entre la máscara 3D vieja y la nueva (`mascaras/moderno-toallero.png`, regenerada con
`escena-v5.py -- mascaras moderno`); la franja de pared que queda a la vista bajo la toalla se rellena con la
pared vecina (inpaint suave + grano de la pared del anillo alrededor).

  python scripts/mix-match/mover-toalla-fondo-v5.py --mascara-vieja OLD.png [--publicar]
"""
import hashlib, io, json, sys
from pathlib import Path
import numpy as np, cv2
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / 'assets-fuente/generativo-63x48/ambientes-v5'
PUB = ROOT / 'public/images/muebles/capas-63x48-v5'
MAN = PUB / 'manifest.json'
man = json.loads(MAN.read_text(encoding='utf-8'))
amb = next(e for e in man['environments'] if e['id'] == 'moderno')
def arg(n, d=None): return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
def alfa(p): return np.asarray(Image.open(p).convert('RGBA'), np.float32)[..., 3] / 255

fondo = np.asarray(Image.open(PUB / Path(amb['src']).name).convert('RGB'), np.float32) / 255
H, W = fondo.shape[:2]
mv, mn = alfa(arg('--mascara-vieja')), alfa(A / 'mascaras/moderno-toallero.png')
(dx, dy), _ = cv2.phaseCorrelate(mv, mn)
cv_, cn = [np.array(np.nonzero(m > .5)).mean(1)[::-1] for m in (mv, mn)]
assert np.allclose([dx, dy], cn - cv_, atol=1.5), ((dx, dy), cn - cv_)
T = np.float32([[1, 0, dx], [0, 1, dy]])

# Zona de trabajo: máscara 3D vieja dilatada 16 px (la toalla IA no coincide al píxel con el 3D: sobresale
# hasta ~12 px abajo y en las rosetas).
zona = cv2.dilate((mv > .02).astype(np.uint8), np.ones((33, 33), np.uint8))
# Pared sin toalla en toda la zona: inpaint desde la pared de alrededor + grano de esa pared.
f8 = (fondo * 255).astype(np.uint8)
suave = cv2.inpaint(f8, zona * 255, 15, cv2.INPAINT_TELEA).astype(np.float32) / 255
suave = cv2.GaussianBlur(suave, (0, 0), 3) * zona[..., None] + fondo * (1 - zona[..., None])
anillo = (cv2.dilate(zona, np.ones((41, 41), np.uint8)) > 0) & (zona == 0)
grano = np.clip(fondo - cv2.GaussianBlur(fondo, (0, 0), 3), -.025, .025)  # sin motas oscuras de bordes vecinos
ys, xs = np.nonzero(anillo)
hy, hx = np.nonzero(zona)
k = np.random.default_rng(7).integers(0, len(ys), len(hy))
pared = suave.copy()
pared[hy, hx] += grano[ys[k], xs[k]]
# Objeto IA (toalla + toallero): lo que se aparta de la pared estimada; se cierra, se rellenan huecos y se
# suaviza el borde 1,5 px. Solo eso se traslada: la pared no se mueve (no hay costura de luz).
dif = np.abs(fondo - suave).max(2) * zona
obj = (dif > .07).astype(np.uint8)
obj = cv2.morphologyEx(obj, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
obj = cv2.morphologyEx(obj, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
n, lab_, st, _ = cv2.connectedComponentsWithStats(obj)
obj = np.isin(lab_, [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] > 400]).astype(np.uint8)
cont, _ = cv2.findContours(obj, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
obj = cv2.drawContours(np.zeros_like(obj), cont, -1, 1, -1)
obj = cv2.dilate(obj, np.ones((5, 5), np.uint8))
a_obj = cv2.GaussianBlur(obj.astype(np.float32), (0, 0), 1.5)
mov = cv2.warpAffine(fondo, T, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
a_n = cv2.warpAffine(a_obj, T, (W, H), flags=cv2.INTER_LINEAR)
out = np.clip(pared * (1 - a_n[..., None]) + mov * a_n[..., None], 0, 1)
reg, reg_n = zona.astype(np.float32), a_n
hueco = zona
d = A / 'generados/chatgpt-piloto/v2'
Image.fromarray((out * 255 + .5).astype(np.uint8)).save(d / 'fondo-B-1800-toalla-80cm.png')
fuera = (cv2.dilate(((reg > 1e-4) | (reg_n > 1e-4)).astype(np.uint8), np.ones((5, 5), np.uint8)) == 0)
inf = {'d_toalla_px': [round(float(dx), 2), round(float(dy), 2)], 'px_hueco': int(hueco.sum()),
       'cambio_fuera_de_la_toalla': round(float(np.abs(out - fondo)[fuera].max()), 4)}
print(json.dumps(inf))
assert inf['cambio_fuera_de_la_toalla'] == 0

if '--publicar' in sys.argv:
    def publicar(im, nombre):
        buf = io.BytesIO(); im.save(buf, 'WEBP', quality=90, method=6)
        b = buf.getvalue(); dst = PUB / f'{nombre}.{hashlib.sha256(b).hexdigest()[:12]}.webp'
        if not dst.exists(): dst.write_bytes(b)
        return '/images/muebles/capas-63x48-v5/' + dst.name
    viejos = [amb['src'], amb.get('thumb')]
    im = Image.fromarray((out * 255 + .5).astype(np.uint8))
    amb['src'] = publicar(im, 'v5-ambiente-moderno')
    amb['thumb'] = publicar(im.resize((240, 160), Image.Resampling.LANCZOS), 'v5-ambiente-moderno-mini')
    MAN.write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding='utf-8')
    for v in viejos:
        if v and v not in (amb['src'], amb['thumb']) and v not in MAN.read_text(encoding='utf-8'):
            (PUB / Path(v).name).unlink(missing_ok=True)
    print('PUBLICADO', amb['src'])
