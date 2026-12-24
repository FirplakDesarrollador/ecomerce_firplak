"""Lavamanos en blanco gelcoat (Opción F, escena v5).

Los lavamanos del render salían beige/rosados y casi mates por la luz cálida del ambiente. Este paso los lleva
a blanco gelcoat sin redibujar nada: por píxel, baja la dominante cálida, sube el tono hacia blanco y aviva un
poco los brillos que ya trae el render (reflejo suave y nítido, sin exagerar). Se aplica igual a la capa de
cada lavamanos y a los retoques de grifería (que son superficie de lavamanos), para que casen.

Es idempotente: parte siempre de la capa de antes (guardada en manifest['lavamanos_gelcoat']['base']) y deja la
nueva en capas_suaves de los tres ambientes.

Uso: python scripts/mix-match/lavamanos-gelcoat-v5.py [--publicar] [--prueba out.png]
"""
import hashlib
import io
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

RAIZ = Path(__file__).resolve().parents[2]
PUB = RAIZ / 'public/images/muebles/capas-63x48-v5'
MAN = PUB / 'manifest.json'
URL = '/images/muebles/capas-63x48-v5/'

CROMA = .30        # cuánto queda de la dominante de color (0 = gris neutro)
GAMMA = .78        # < 1 sube los medios hacia blanco
BRILLO = 14        # realce de los brillos del render (niveles sobre 255)


def gelcoat(im):
    a = np.asarray(im.convert('RGBA')).astype(np.float32)
    rgb, al = a[..., :3], a[..., 3:]
    L = rgb @ np.float32([.299, .587, .114])
    croma = rgb - L[..., None]
    L2 = 255 * (L / 255) ** GAMMA
    # brillos nítidos: realce local suave sólo en las zonas claras
    det = L2 - cv2.GaussianBlur(L2, (0, 0), 4)
    claro = np.clip((L2 - 185) / 60, 0, 1)
    L2 = L2 + .35 * det * claro + BRILLO * claro ** 2
    out = np.clip(L2[..., None] + CROMA * croma + np.float32([-1, 0, 2]) * (1 - claro[..., None]), 0, 255)
    return Image.fromarray(np.dstack([out, al]).round().astype(np.uint8), 'RGBA')


def main():
    crudo = MAN.read_bytes(); man = json.loads(crudo)
    envs = man['environments']
    suav = envs[0].setdefault('capas_suaves', {})
    meta = man.setdefault('lavamanos_gelcoat', {'script': 'scripts/mix-match/lavamanos-gelcoat-v5.py', 'base': {}})
    claves = [b['src'] for b in man['basins'].values()]
    claves += sorted({g['retoque'] for capas in man['faucets']['layers'].values() for g in capas.values() if g.get('retoque')})
    if '--prueba' in sys.argv:
        k = man['basins']['rio-48x43']['src']; base = meta['base'].get(k, suav.get(k, k))
        gelcoat(Image.open(PUB / Path(base).name)).save(sys.argv[sys.argv.index('--prueba') + 1]); return
    nuevos = {}
    for k in claves:
        base = meta['base'].setdefault(k, suav.get(k, k))
        im = gelcoat(Image.open(PUB / Path(base).name))
        buf = io.BytesIO(); im.save(buf, 'WEBP', lossless=True, method=6); dat = buf.getvalue()
        tallo = Path(k).name.rsplit('.', 2)[0].replace('v5-', '', 1)
        dst = f'v5-gelcoat-{tallo}.{hashlib.sha256(dat).hexdigest()[:12]}.webp'
        if '--publicar' in sys.argv:
            (PUB / dst).write_bytes(dat)
        nuevos[k] = URL + dst
        print(Path(base).name, '->', dst, flush=True)
    if '--publicar' not in sys.argv:
        return
    for e in envs:
        e.setdefault('capas_suaves', {}).update(nuevos)
    texto = json.dumps(man, ensure_ascii=False, indent=2 if b'\n  "' in crudo else 1)
    if b'\r\n' in crudo:
        texto = texto.replace('\n', '\r\n')
    MAN.write_bytes(texto.encode('utf-8') + (b'\n' if crudo.endswith(b'\n') else b''))
    print('PUBLICADO', len(nuevos), 'capas gelcoat')


if __name__ == '__main__':
    main()
