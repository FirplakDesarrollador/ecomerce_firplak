"""Luz del producto por ambiente (Opción F): lleva las capas, iluminadas con la luz cálida del Moderno, a la luz
medida en la pared blanca de otro ambiente. Solo escribe matrices de color en el manifiesto (`environments[].luz`); la web
las aplica como filtro SVG, así que las capas publicadas no se duplican ni cambian en los demás ambientes.

  python scripts/mix-match/luz-producto-ambiente-v5.py <ambiente> [--publicar]

`producto` es el cambio medio de luz, medido en los lavamanos (blancos), y se usa en muebles y grifería.
`lavamanos` además iguala los tonos que la IA dejó en la cerámica blanca (crema en unos, lila en otros): conserva
RESTO_COLOR del color propio y la luminancia. Matrices 3x3 en sRGB codificado (color-interpolation-filters="sRGB").
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / 'assets-fuente/generativo-63x48/ambientes-v5'
PUB = ROOT / 'public/images/muebles/capas-63x48-v5'
MAN = PUB / 'manifest.json'
LUM = np.array([.2126, .7152, .0722])
RESTO_COLOR = .3
amb = sys.argv[1]
man = json.loads(MAN.read_text(encoding='utf-8'))
entorno = next(e for e in man['environments'] if e['id'] == amb)


def lin(a):
    return np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)



def leer(src):
    return np.asarray(Image.open(PUB / Path(src).name).convert('RGBA')) / 255


def blanco(p):
    """Color medio (G = 1) de la superficie blanca, sin quemados ni sombra profunda."""
    l = p @ LUM
    a, b = np.percentile(l[l < .98], (30, 97))
    c = p[(l >= a) & (l <= b)].mean(0)
    return c / c[1]


pared = lin(leer(entorno['src'])[600:1000, 420:600, :3]).reshape(-1, 3)
# solo lo casi neutro: en un enchapado con lechada de color o un plaster de color, la pieza blanca
_sat = (pared.max(1) - pared.min(1)) / (pared.max(1) + .01)
# con luz cálida (golden hour) la pieza blanca ya no es casi neutra: se toma el 40 % menos saturado
pared = pared[_sat < max(.25, np.percentile(_sat, 40))]
meta = blanco(pared)
meta = meta / (meta @ LUM)
# --neutral k: acerca la luz del producto al blanco (k=1 neutro), para una escena con luz interior neutra
if '--neutral' in sys.argv:
    meta = meta ** (1 - float(sys.argv[sys.argv.index('--neutral') + 1]))
    meta = meta / (meta @ LUM)
print('LUZ_META', (meta / meta[1]).round(3))


def aplicar(rgb, m):
    return np.clip(rgb @ np.array(m).T, 0, 1)


blancos = {k: lin(leer(b['src'])) for k, b in man['basins'].items()}
medias = [blanco(v[..., :3][v[..., 3] > .99]) for v in blancos.values()]
origen = np.mean(medias, 0)
origen = origen / (origen @ LUM)
gan = (meta / origen) ** (1 / 2.4)                # ganancia de luz llevada a sRGB codificado
tono = meta ** (1 / 2.4)
luz = {'producto': np.diag(gan).round(4).tolist(),
       'lavamanos': (RESTO_COLOR * np.diag(gan) + (1 - RESTO_COLOR) * tono[:, None] * LUM[None]).round(4).tolist()}
print('LUZ', luz)
for (k, b), antes in zip(man['basins'].items(), medias):
    im = leer(b['src'])
    p = im[..., :3][im[..., 3] > .99]
    q = lin(aplicar(p, luz['lavamanos']))
    print(f'{k:18} antes {antes.round(3)} despues {blanco(q).round(3)} L {(lin(p) @ LUM).mean():.3f}->{(q @ LUM).mean():.3f}')

placa = Image.open(PUB / Path(entorno['src']).name).convert('RGBA')
f = man['product_frame']
casos = [('vitelli', 'soder', 'oslo', 'negro'), ('tiziano', 'nola', 'genova', 'cromo'), ('basico-elevado-48x43', 'tauari', 'oslo-48x43', 'cromo')]
for mu, ac, la, gr in casos:
    out = placa.copy()
    out.alpha_composite(Image.open(PUB / Path(entorno['shadows'][mu]).name).convert('RGBA'))
    for src, t in ((man['cabinets'][mu][ac]['cerrado']['src'], luz['producto']), (man['basins'][la]['src'], luz['lavamanos']),
                   (man['faucets']['layers'][la][gr]['src'], luz['producto'])):
        im = leer(src)
        im = np.dstack([aplicar(im[..., :3], t), im[..., 3]])
        out.alpha_composite(Image.fromarray((im * 255 + .5).astype(np.uint8), 'RGBA').resize((round(f['width']), round(f['height'])), Image.LANCZOS),
                            (round(f['x']), round(f['y'])))
    out.convert('RGB').save(A / f'revision/luz-{amb}-{mu}-{ac}-{la}-{gr}.png')

if '--publicar' in sys.argv:
    crudo = MAN.read_bytes()
    entorno['luz'] = luz
    texto = json.dumps(man, ensure_ascii=False, indent=2 if b'\n  "' in crudo else 1)
    if b'\r\n' in crudo:
        texto = texto.replace('\n', '\r\n')
    MAN.write_bytes(texto.encode('utf-8') + (b'\n' if crudo.endswith(b'\n') else b''))
    print('PUBLICADO')
