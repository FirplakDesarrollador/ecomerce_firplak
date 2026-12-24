"""Rellena el hueco rectangular (sin sombra) que las sombras del Moderno heredan del fondo original a la derecha del
mueble (x ~1090-1260, y ~480-800: ahí el primer Moderno tenía algo delante de la pared). En un fondo que no tiene nada
ahí, el hueco se ve como un parche claro. Se toma la región sin sombra que contiene (1175, 650), limitada a esa caja,
y se rellena con la sombra vecina.
  python scripts/mix-match/rellenar-hueco-sombra-v5.py <ambiente> [--publicar]"""
import hashlib, io, json, sys
from pathlib import Path
import cv2, numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
PUB = ROOT / 'public/images/muebles/capas-63x48-v5'
URL = '/images/muebles/capas-63x48-v5/'
MAN = PUB / 'manifest.json'
man = json.loads(MAN.read_text(encoding='utf-8'))
amb = sys.argv[1]
env = next(e for e in man['environments'] if e['id'] == amb)
X0, X1, Y0, Y1 = 1080, 1270, 470, 810
for k, v in list(env['shadows'].items()):
    im = np.asarray(Image.open(PUB / Path(v).name).convert('RGBA')).copy()
    a = im[..., 3]
    caja = np.zeros(a.shape, np.uint8); caja[Y0:Y1, X0:X1] = 1
    cero = ((a < 3) & (caja > 0)).astype(np.uint8)
    n, et = cv2.connectedComponents(cero)
    if et[650, 1175] == 0:
        continue
    hueco = cv2.dilate((et == et[650, 1175]).astype(np.uint8), np.ones((7, 7), np.uint8)) & caja
    s = 2
    ch = cv2.resize(a, (a.shape[1] // s, a.shape[0] // s), interpolation=cv2.INTER_AREA)
    hu = cv2.resize(hueco, (a.shape[1] // s, a.shape[0] // s), interpolation=cv2.INTER_NEAREST)
    re_ = cv2.resize(cv2.GaussianBlur(cv2.inpaint(ch, hu, 10, cv2.INPAINT_TELEA), (0, 0), 3), (a.shape[1], a.shape[0]), interpolation=cv2.INTER_CUBIC)
    w = cv2.GaussianBlur(hueco.astype(np.float32), (0, 0), 3)
    im[..., 3] = np.clip(a * (1 - w) + re_ * w, 0, 255).astype(np.uint8)
    im[..., :3] = np.where(w[..., None] > .01, im[..., :3].max(axis=(0, 1)) * 0 + np.median(im[a > 20][:, :3], 0), im[..., :3]).astype(np.uint8)
    if '--publicar' not in sys.argv:
        Image.fromarray(im).save(ROOT / f'assets-fuente/generativo-63x48/ambientes-v5/revision/hueco-{amb}-{k}.png'); print('PRUEBA', k); break
    b = io.BytesIO(); Image.fromarray(im, 'RGBA').save(b, 'WEBP', lossless=True, method=6)
    d = f"{Path(v).name.split('.')[0]}.{hashlib.sha256(b.getvalue()).hexdigest()[:12]}.webp"
    (PUB / d).write_bytes(b.getvalue())
    if d != Path(v).name:
        (PUB / Path(v).name).unlink(missing_ok=True)
    env['shadows'][k] = URL + d
    print('RELLENO', k)
if '--publicar' in sys.argv:
    crudo = MAN.read_bytes()
    t = json.dumps(man, ensure_ascii=False, indent=2 if b'\n  "' in crudo else 1)
    if b'\r\n' in crudo: t = t.replace('\n', '\r\n')
    MAN.write_bytes(t.encode('utf-8') + (b'\n' if crudo.endswith(b'\n') else b''))
