"""Franja de piso bajo el lienzo de cada ambiente v5 (1800x150), para los muebles a piso.

La placa publicada (1800x1200) NO cambia. La IA completa la imagen 1800x1350 (entrada-<amb>.png: placa + franja
vacía → ia-<amb>.png); de ahí solo se toma la franja, alineada con la placa y con el color igualado en la costura.

  python scripts/mix-match/extender-piso-v5.py [--publicar]
"""
import hashlib, io, json, sys
from pathlib import Path
import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
PUB = ROOT / 'public/images/muebles/capas-63x48-v5'
D = ROOT / 'assets-fuente/generativo-63x48/ambientes-v5/generados/piso-extendido'
MAN = PUB / 'manifest.json'
man = json.loads(MAN.read_text(encoding='utf-8'))
W, H, EX = 1800, 1200, 150
for e in man['environments']:
    placa = np.asarray(Image.open(PUB / Path(e['src']).name).convert('RGB'), np.float32)
    ia = np.asarray(Image.open(D / f"ia-{e['id']}.png").convert('RGB').resize((W, H + EX), Image.LANCZOS), np.float32)
    # Registro denso en la banda de solape; en la franja se prolonga el de las últimas filas y se apaga.
    g = lambda x: cv2.cvtColor(x.clip(0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
    y0 = H - 240
    flujo = cv2.calcOpticalFlowFarneback(g(placa[y0:]), g(ia[y0:H]), None, .5, 4, 61, 5, 7, 1.5, 0)
    borde = cv2.GaussianBlur(flujo[-30:].mean(0, keepdims=True), (0, 0), 25)          # 1 x W x 2
    yy, xx = np.mgrid[H:H + EX, 0:W].astype(np.float32)
    fr = cv2.remap(ia, xx + borde[..., 0], yy + borde[..., 1], cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)
    # Color: diferencia de medias locales junto a la costura, que se desvanece hacia abajo.
    ult = cv2.remap(ia, xx[:12] - 0 + borde[..., 0], yy[:12] - 12 + borde[..., 1], cv2.INTER_LINEAR)
    dif = (placa[H - 12:H] - ult).mean(0, keepdims=True)
    fino, ancho = (cv2.GaussianBlur(dif, (0, 0), sigmaX=s, sigmaY=.1) for s in (2, 40))
    t = (yy - H)[..., None]
    fr = np.clip(fr + ancho * np.exp(-t / 120) + (fino - ancho) * np.exp(-t / 14), 0, 255)
    im = Image.fromarray(np.rint(fr).astype(np.uint8))
    im.save(D / f"franja-{e['id']}.png")
    Image.fromarray(np.vstack([placa, np.rint(fr)]).astype(np.uint8)).save(D / f"placa-{e['id']}-1350.png")
    print(e['id'], 'registro_px', borde[0].mean(0).round(2), 'dif_color', np.abs(dif).mean().round(2))
    if '--publicar' in sys.argv:
        b = io.BytesIO(); im.save(b, 'WEBP', quality=94, method=6)
        n = f"v5-ambiente-{e['id']}-piso.{hashlib.sha256(b.getvalue()).hexdigest()[:12]}.webp"
        (PUB / n).write_bytes(b.getvalue())
        e['extension'] = {'src': '/images/muebles/capas-63x48-v5/' + n, 'height': EX}
if '--publicar' in sys.argv:
    MAN.write_text(json.dumps(man, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
