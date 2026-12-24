"""Quita el triángulo negro (defecto de la pasada IA) de las capas de sombra publicadas de la escena v5.

Cada sombra de mueble del ambiente trae, detrás del grifo, un triángulo de bordes duros con alfa ~0,85 en
medio de una sombra suave de alfa ~0,2. Con la grifería en capa propia asoma entre el caño y el cuerpo.

Método: en la zona del grifo, máscara = alfa que supera a su mediana local (51 px, más ancha que el triángulo) en más de 0,2, dilatada
1 px; el alfa se rellena con cv2.inpaint (Telea). El RGB de las sombras es negro y no cambia. Fuera de la
máscara la capa queda idéntica (se verifica). Publica WebP sin pérdida exacto con huella y actualiza el
manifiesto con respaldo.

    python scripts/mix-match/limpiar-triangulo-sombra-v5.py            # revisión (hojas antes/después)
    python scripts/mix-match/limpiar-triangulo-sombra-v5.py --publicar
    ... --solo <mueble>   # solo ese mueble (altas nuevas); los demás no se tocan
"""
import hashlib, io, json, shutil, sys
from pathlib import Path
import cv2
import numpy as np
from PIL import Image

RAIZ = Path(__file__).resolve().parents[2]
PUB = RAIZ / 'public/images/muebles/capas-63x48-v5'
REV = RAIZ / 'assets-fuente/generativo-63x48/ambientes-v5/revision'
ZONA = (slice(500, 760), slice(780, 1000))  # alrededor del grifo, en el lienzo 1800x1200

man = json.loads((PUB / 'manifest.json').read_text(encoding='utf-8'))
publicar = '--publicar' in sys.argv
solo = sys.argv[sys.argv.index('--solo') + 1] if '--solo' in sys.argv else None
(REV / 'sombra-triangulo').mkdir(parents=True, exist_ok=True)
reporte = {}
fondo = np.asarray(Image.open(PUB / man['environments'][0]['src'].split('/')[-1]).convert('RGB')).astype(float)
for amb in man['environments']:
    for mid, src in amb['shadows'].items():
        if solo and mid != solo:
            continue
        s = np.asarray(Image.open(PUB / src.split('/')[-1]).convert('RGBA')).copy()
        a = s[..., 3]
        z = a[ZONA]
        med = cv2.medianBlur(z, 51)
        mask = ((z.astype(int) - med.astype(int)) > 51).astype(np.uint8)
        mask = cv2.dilate(mask, np.ones((3, 3), np.uint8))
        n = int(mask.sum())
        if n == 0:
            reporte[f'{amb["id"]}/{mid}'] = {'px': 0}
            continue
        nuevo = a.copy()
        nuevo[ZONA] = cv2.inpaint(z, mask, 4, cv2.INPAINT_TELEA)
        fuera = np.ones_like(a, bool); fuera[ZONA] = mask == 0
        assert np.array_equal(nuevo[fuera], a[fuera])
        assert not s[..., :3][ZONA][mask > 0].any(), 'el RGB de la sombra no es negro en la máscara'
        reporte[f'{amb["id"]}/{mid}'] = {'px': n, 'alfa_max_antes': int(z[mask > 0].max()), 'alfa_max_despues': int(nuevo[ZONA][mask > 0].max())}
        s2 = s.copy(); s2[..., 3] = nuevo
        # hoja: fondo + sombra antes | después, recorte ampliado
        filas = []
        for capa in (s, s2):
            al = capa[:1200, :, 3:4] / 255.0  # los muebles a piso traen 150 px más abajo
            comp = fondo * (1 - al)
            filas.append(Image.fromarray(comp[540:660, 800:920].astype(np.uint8)).resize((360, 360), Image.NEAREST))
        h = Image.new('RGB', (730, 360), 'white'); h.paste(filas[0], (0, 0)); h.paste(filas[1], (370, 0))
        h.save(REV / 'sombra-triangulo' / f'{amb["id"]}-{mid}.png')
        if publicar:
            buf = io.BytesIO(); Image.fromarray(s2).save(buf, 'WEBP', lossless=True, exact=True, quality=94, method=6)
            dat = buf.getvalue(); dst = PUB / f'v5-sombra-{amb["id"]}-{mid}.{hashlib.sha256(dat).hexdigest()[:12]}.webp'
            dst.write_bytes(dat)
            assert np.array_equal(np.asarray(Image.open(dst).convert('RGBA')), s2), dst
            amb['shadows'][mid] = '/images/muebles/capas-63x48-v5/' + dst.name
print(json.dumps(reporte, ensure_ascii=False))
if publicar:
    respaldo = REV / 'respaldo-pre-sombra-triangulo'; respaldo.mkdir(exist_ok=True)
    shutil.copy2(PUB / 'manifest.json', respaldo / 'manifest.json')
    (PUB / 'manifest.json').write_text(json.dumps(man, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('PUBLICADO; respaldo en', respaldo)
