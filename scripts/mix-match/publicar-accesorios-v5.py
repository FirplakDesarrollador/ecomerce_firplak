"""Publica los accesorios por medida de un ambiente v5 (toalla, espejo de aumento...): una capa RGBA 1800x1200
por medida, en la entrada `accesorios` del ambiente ({medida: url}). Una medida sin capa no muestra accesorio
(p. ej. 155, donde el mueble o el espejo de pared ocupan su sitio). Capas iguales comparten archivo, así que la
web no la funde al pasar entre medidas que la usan igual (48x38 y 48x43).

  python scripts/mix-match/publicar-accesorios-v5.py <ambiente> <medida>=<capa.png> [...] [--publicar]

Las capas salen de producto real o del propio fondo (nada redibujado por IA). Fuentes en
assets-fuente/generativo-63x48/ambientes-v5/accesorios/.
"""
import hashlib, io, json, sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
PUB = ROOT / 'public/images/muebles/capas-63x48-v5'
URL = '/images/muebles/capas-63x48-v5/'
MAN = PUB / 'manifest.json'
amb = sys.argv[1]
pares = [a.split('=', 1) for a in sys.argv[2:] if '=' in a]
man = json.loads(MAN.read_text(encoding='utf-8'))
e = next(x for x in man['environments'] if x['id'] == amb)
acc = {}
for medida, ruta in pares:
    im = Image.open(ruta).convert('RGBA')
    assert im.size == (1800, 1200), im.size
    b = io.BytesIO(); im.save(b, 'WEBP', method=6, quality=92, alpha_quality=100)
    d = f'v5-accesorios-{amb}.{hashlib.sha256(b.getvalue()).hexdigest()[:12]}.webp'
    if '--publicar' in sys.argv: (PUB / d).write_bytes(b.getvalue())
    acc[medida] = URL + d
print(amb, acc)
if '--publicar' in sys.argv:
    e['accesorios'] = acc
    crudo = MAN.read_bytes()
    texto = json.dumps(man, ensure_ascii=False, indent=2 if b'\n  "' in crudo else 1)
    if b'\r\n' in crudo: texto = texto.replace('\n', '\r\n')
    MAN.write_bytes(texto.encode('utf-8') + (crudo[len(crudo.rstrip(b'\r\n')):]))
    print('PUBLICADO')
