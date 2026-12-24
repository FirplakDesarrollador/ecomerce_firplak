"""Quita la sombra que el render del Tiziano deja en el frente del cajón de abajo, en el extremo izquierdo de la
ranura entre los dos cajones (junto a la puerta). No redibuja el mueble: corrige solo la ganancia de luz de esos
píxeles (la veta queda igual), igualándola a la madera vecina de más abajo.
Se aplica a la capa de cada acabado y a sus copias por ambiente (capas suaves / integradas).
  python scripts/mix-match/quitar-sombra-ranura-tiziano-v5.py [--publicar]"""
import hashlib, io, json, sys
from pathlib import Path
import cv2, numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
PUB = ROOT / 'public/images/muebles/capas-63x48-v5'
URL = '/images/muebles/capas-63x48-v5/'
MAN = PUB / 'manifest.json'
man = json.loads(MAN.read_text(encoding='utf-8'))
X0, X1 = 1036, 1080
linea = lambda x: 1066 - (x - 1040) * 0.32   # borde de abajo de la ranura (medido en el render)


def arreglar(a):
    rgb = a[..., :3].astype(np.float32)
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]].astype(np.float32)
    zona = (xx >= X0) & (xx < X1) & (yy > linea(xx) + .5) & (yy < linea(xx) + 18) & (a[..., 3] > 250)
    lum = rgb.mean(2)
    ref = np.roll(lum, -20, axis=0)                     # madera de 20 px más abajo
    k = 3
    g = cv2.blur(ref, (k, k)) / np.maximum(cv2.blur(lum, (k, k)), 1)
    g = np.clip(g, 1, 1.8)
    w = cv2.GaussianBlur(zona.astype(np.float32) * np.clip((g - 1.0) / .06, 0, 1), (0, 0), 1.5)
    rgb = rgb * (1 + (g[..., None] - 1) * w[..., None])
    a = a.copy(); a[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    return a, float(w.max())


fuentes = [e['cerrado']['src'] for e in man['cabinets']['tiziano'].values()]
cambios = {}
for env in man['environments']:
    cs = env.get('capas_suaves') or {}
    for s in fuentes:
        if s in cs: cambios.setdefault(cs[s], (env, s))
todas = [(None, s, s) for s in fuentes] + [(env, s, v) for v, (env, s) in cambios.items()]
for env, s, u in todas:
    a = np.asarray(Image.open(PUB / Path(u).name).convert('RGBA'))
    b, wmax = arreglar(a)
    b, _ = arreglar(b)                                   # segunda pasada: el borde del triángulo
    nombre = Path(u).name.rsplit('.', 2)[0]          # sin el hash (los nombres traen puntos: 0.82r)
    if '--publicar' not in sys.argv:
        Image.fromarray(b).crop((950, 980, 1200, 1150)).resize((750, 510)).save(ROOT / f'assets-fuente/generativo-63x48/ambientes-v5/revision/ranura-{nombre}.png')
        print('PRUEBA', nombre, round(wmax, 2)); break
    buf = io.BytesIO(); Image.fromarray(b, 'RGBA').save(buf, 'WEBP', lossless=True, method=6)
    d = f'{nombre}.{hashlib.sha256(buf.getvalue()).hexdigest()[:12]}.webp'
    (PUB / d).write_bytes(buf.getvalue())
    nuevo = URL + d
    if env is None:
        for c in man['cabinets']['tiziano'].values():
            if c['cerrado']['src'] == s: c['cerrado']['src'] = nuevo
        for e in man['environments']:
            cs = e.get('capas_suaves') or {}
            if s in cs: cs[nuevo] = cs.pop(s)
    else:
        nuevo_src = {c['cerrado']['src'] for c in man['cabinets']['tiziano'].values()}
        for e in man['environments']:                   # la misma copia puede servir a varios ambientes
            for k, v in (e.get('capas_suaves') or {}).items():
                if v == u: e['capas_suaves'][k] = nuevo
    print('RANURA', nombre, round(wmax, 2))
if '--publicar' in sys.argv:
    crudo = MAN.read_bytes()
    t = json.dumps(man, ensure_ascii=False, indent=2 if b'\n  "' in crudo else 1)
    if b'\r\n' in crudo: t = t.replace('\n', '\r\n')
    MAN.write_bytes(t.encode('utf-8') + (b'\n' if crudo.endswith(b'\n') else b''))
