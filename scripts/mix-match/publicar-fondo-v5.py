"""Publica un fondo retocado (placa 1800x1200 + franja de piso 150) de un ambiente v5 sin tocar el resto de su entrada.

  python scripts/mix-match/publicar-fondo-v5.py <ambiente> <fondo-1800x1350.png> [--publicar]

Cambia solo src, thumb y extension del ambiente; conserva sombras, capas_suaves, espejo, luz, etc.
Después hay que rehacer las sombras: sombra-dia-v5.py <ambiente> --publicar.
"""
import hashlib, io, json, sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
PUB = ROOT / 'public/images/muebles/capas-63x48-v5'
URL = '/images/muebles/capas-63x48-v5/'
MAN = PUB / 'manifest.json'
amb, fuente = sys.argv[1], sys.argv[2]
man = json.loads(MAN.read_text(encoding='utf-8'))
e = next(x for x in man['environments'] if x['id'] == amb)
im = Image.open(fuente).convert('RGB')
assert im.size == (1800, 1350), im.size
placa, franja = im.crop((0, 0, 1800, 1200)), im.crop((0, 1200, 1800, 1350))
if '--publicar' in sys.argv:
    def publicar(img, n, **k):
        b = io.BytesIO(); img.save(b, 'WEBP', method=6, **k)
        d = f'{n}.{hashlib.sha256(b.getvalue()).hexdigest()[:12]}.webp'
        (PUB / d).write_bytes(b.getvalue()); return URL + d
    base = Path(e['src']).name.split('.')[0]
    mini = Image.open(PUB / Path(e['thumb']).name).size
    lado = 900
    e['src'] = publicar(placa, base, quality=94)
    e['thumb'] = publicar(placa.crop((260, 0, 260 + round(lado * mini[0] / mini[1]), lado)).resize(mini, Image.LANCZOS), base + '-mini', quality=88)
    e['extension'] = {'src': publicar(franja, base + '-piso', quality=94), 'height': 150}
    crudo = MAN.read_bytes()
    texto = json.dumps(man, ensure_ascii=False, indent=2 if b'\n  "' in crudo else 1)
    if b'\r\n' in crudo: texto = texto.replace('\n', '\r\n')
    MAN.write_bytes(texto.encode('utf-8') + (crudo[len(crudo.rstrip(b'\r\n')):]))
    print('PUBLICADO', amb, e['src'], e['extension']['src'])
