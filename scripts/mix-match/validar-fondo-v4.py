"""Valida un fondo generado contra el greybox v4 (única autoridad de geometría/cámara/luz).

python scripts/mix-match/validar-fondo-v4.py <moderno|calido> <fondo-generado.png> [--salida <dir>]

1. Normaliza el fondo a 1800x1200 (registra tamaño original y deformación de aspecto).
2. Para cada rasgo proyectado desde Blender (rasgos-v4.json: espejo, ventana, unión pared-piso,
   esquina, repisa, apliques, planta), toma los bordes Canny del greybox dentro de una banda y busca
   la traslación entera (±25 px) que mejor alinea los bordes del fondo (chamfer medio).
   desvío = |traslación óptima|; también mediana/p90 de distancia sin trasladar.
3. Rechaza si algún rasgo obligatorio tiene desvío > 3 px (meta del flujo) o mediana > 3 px.
Salida: <salida>/validacion-<amb>.json y superposicion-<amb>.png (bordes greybox en rojo, fondo en cian).
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
# --escena v5: propuesta paralela ISO (ambientes-v5, rasgos-v5.json con {'valor', 'en_cuadro'}).
# Sin la opción, el comportamiento v4 no cambia.
ESCENA = sys.argv[sys.argv.index('--escena') + 1] if '--escena' in sys.argv else 'v4'
DIR = ROOT / f'assets-fuente/generativo-63x48/ambientes-{ESCENA}'
UMBRAL = 3.0
BANDA = 14
amb, fondo = sys.argv[1], Path(sys.argv[2])
salida = Path(sys.argv[sys.argv.index('--salida') + 1]) if '--salida' in sys.argv else DIR
rasgos = json.loads((DIR / f'rasgos-{ESCENA}.json').read_text())[amb]
if ESCENA != 'v4':
    # Solo se miden los rasgos que la cámara ve (líneas con ≥30 % del segmento en el lienzo).
    rasgos = {k: v['valor'] for k, v in rasgos.items() if v['en_cuadro'] >= 0.3}

img = cv2.imread(str(fondo), cv2.IMREAD_COLOR)
h0, w0 = img.shape[:2]
# Normalización: 'recorte' = recorte central al aspecto 3:2 y escala uniforme (sin deformar);
# 'estirar' = redimensionar directo a 1800x1200.
modo = sys.argv[sys.argv.index('--normalizar') + 1] if '--normalizar' in sys.argv else 'estirar'
if modo == 'recorte':
    wc = min(w0, round(h0 * 1.5))
    hc = min(h0, round(w0 / 1.5))
    x0c, y0c = (w0 - wc) // 2, (h0 - hc) // 2
    img = img[y0c:y0c + hc, x0c:x0c + wc]
norm = cv2.resize(img, (1800, 1200), interpolation=cv2.INTER_AREA)
if '--guardar' in sys.argv:
    cv2.imwrite(sys.argv[sys.argv.index('--guardar') + 1], norm)
# Referencia de bordes: greybox sin juntas si existe (el patrón repetido del azulejo confunde la medición).
_ref = DIR / f'greybox-{amb}-sin-juntas.png'
grey = cv2.imread(str(_ref if _ref.exists() else DIR / f'greybox-{amb}-vacio.png'), cv2.IMREAD_COLOR)


def bordes(im, lo, hi):
    g = cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (5, 5), 1.2)
    return cv2.Canny(g, lo, hi) > 0


eg = bordes(grey, 8, 24)
ef = bordes(norm, 30, 90)
dist = cv2.distanceTransform((~ef).astype(np.uint8), cv2.DIST_L2, 5)


def banda(nombre, r):
    """Líneas: franja de ±BANDA. Espejo: contorno ±BANDA. Objetos: rectángulo lleno + BANDA."""
    m = np.zeros((1200, 1800), np.uint8)
    if isinstance(r[0], list):
        cv2.line(m, tuple(int(round(v)) for v in r[0]), tuple(int(round(v)) for v in r[1]), 1, 2 * BANDA)
    else:
        x0, y0, x1, y1 = (int(round(v)) for v in r)
        if nombre == 'espejo':
            cv2.rectangle(m, (x0, y0), (x1, y1), 1, 2 * BANDA)
        else:
            m[max(0, y0 - BANDA):y1 + BANDA, max(0, x0 - BANDA):x1 + BANDA] = 1
    return m > 0


def perfil_linea(im, a, b, n=60, alcance=25):
    """Posición del máximo de gradiente perpendicular a la línea a-b en n muestras visibles."""
    g = cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32), (7, 7), 2)
    a, b = np.array(a, float), np.array(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    nrm = np.array([-d[1], d[0]])
    off = []
    for t in np.linspace(0, 1, 400):
        p = a + (b - a) * t
        if not (alcance + 5 < p[0] < 1800 - alcance - 5 and alcance + 5 < p[1] < 1200 - alcance - 5):
            continue
        ks = np.arange(-alcance, alcance + 1)
        pts = p[None, :] + ks[:, None] * nrm[None, :]
        v = cv2.remap(g, pts[:, 0].astype(np.float32).reshape(1, -1), pts[:, 1].astype(np.float32).reshape(1, -1),
                      cv2.INTER_LINEAR).ravel()
        grad = np.abs(np.gradient(v))
        off.append(float(ks[int(np.argmax(grad))]) if grad.max() > 0.4 else np.nan)
    off = np.array(off)
    idx = np.linspace(0, len(off) - 1, min(n, len(off))).astype(int) if len(off) else []
    return off[idx] if len(off) else off


def corr_linea(ref, img, a, b, n=60, alcance=30, maxdesp=15):
    """Desplazamiento perpendicular de una línea por correlación del perfil de gradiente completo.

    Más robusto que el máximo de gradiente cuando hay varios bordes cerca (juntas, repisas): compara la
    forma del perfil, no un solo pico. Devuelve un desplazamiento por muestra (NaN si no hay borde)."""
    def perfiles(im):
        g = cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32), (5, 5), 1.5)
        a_, b_ = np.array(a, float), np.array(b, float)
        d = (b_ - a_) / np.linalg.norm(b_ - a_)
        nrm = np.array([-d[1], d[0]])
        out = []
        for t in np.linspace(0, 1, 400):
            p = a_ + (b_ - a_) * t
            if not (alcance + 5 < p[0] < 1800 - alcance - 5 and alcance + 5 < p[1] < 1200 - alcance - 5):
                continue
            ks = np.arange(-alcance, alcance + 1)
            pts = p[None, :] + ks[:, None] * nrm[None, :]
            v = cv2.remap(g, pts[:, 0].astype(np.float32).reshape(1, -1), pts[:, 1].astype(np.float32).reshape(1, -1),
                          cv2.INTER_LINEAR).ravel()
            out.append(np.abs(np.gradient(v)))
        return np.array(out)
    pr, pi = perfiles(ref), perfiles(img)
    if not len(pr):
        return np.array([])
    idx = np.linspace(0, len(pr) - 1, min(n, len(pr))).astype(int)
    res_ = []
    for i in idx:
        r_, m_ = pr[i], pi[i]
        if r_.max() < 0.4 or m_.max() < 0.4:
            res_.append(np.nan)
            continue
        c = alcance
        ventana = r_[c - maxdesp: c + maxdesp + 1]  # perfil del greybox alrededor de la línea
        mejor, mejor_s = -1, 0
        for s_ in range(-maxdesp, maxdesp + 1):
            w = m_[c - maxdesp + s_: c + maxdesp + 1 + s_]
            if len(w) != len(ventana):
                continue
            num = float(np.dot(ventana - ventana.mean(), w - w.mean()))
            den = float(np.linalg.norm(ventana - ventana.mean()) * np.linalg.norm(w - w.mean())) or 1.0
            if num / den > mejor:
                mejor, mejor_s = num / den, s_
        res_.append(float(mejor_s))
    return np.array(res_)


def grad(im):
    g = cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32), (5, 5), 1.5)
    return cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)


GR, GN = grad(grey), grad(norm)


def histograma_linea(gxy, a, b, alcance=30):
    """Peso de borde paralelo a la línea a-b por desplazamiento perpendicular (sub-píxel 0,5), sumado a
    lo largo de toda la parte visible de la línea. Robusto a juntas perpendiculares y a ruido local."""
    gx, gy = gxy
    a_, b_ = np.array(a, float), np.array(b, float)
    L = np.linalg.norm(b_ - a_)
    d = (b_ - a_) / L
    nrm = np.array([-d[1], d[0]])
    ks = np.arange(-alcance, alcance + 0.5, 0.5)
    h = np.zeros(len(ks))
    usados = 0
    for t in np.linspace(0, 1, int(L)):
        p = a_ + (b_ - a_) * t
        if not (alcance + 5 < p[0] < 1795 - alcance and alcance + 5 < p[1] < 1195 - alcance):
            continue
        pts = p[None, :] + ks[:, None] * nrm[None, :]
        mx = cv2.remap(gx, pts[:, 0].astype(np.float32).reshape(1, -1), pts[:, 1].astype(np.float32).reshape(1, -1), cv2.INTER_LINEAR).ravel()
        my = cv2.remap(gy, pts[:, 0].astype(np.float32).reshape(1, -1), pts[:, 1].astype(np.float32).reshape(1, -1), cv2.INTER_LINEAR).ravel()
        h += np.abs(mx * nrm[0] + my * nrm[1])  # solo la componente del gradiente normal a la línea
        usados += 1
    return ks, h, usados


def borde_cercano(ks, h, maxdesp=15, relativo=0.6):
    """Posición (px) del borde fuerte más cercano a la línea 3D proyectada: entre los máximos locales con
    al menos `relativo` del pico dentro de ±maxdesp, el de menor |desplazamiento| (evita saltar a un borde
    paralelo vecino, p. ej. la otra arista de una repisa)."""
    m = np.abs(ks) <= maxdesp
    kk, hh = ks[m], h[m]
    if hh.max() <= 0:
        return None
    pic = [i for i in range(1, len(hh) - 1) if hh[i] >= hh[i - 1] and hh[i] >= hh[i + 1] and hh[i] >= relativo * hh.max()]
    if not pic:
        pic = [int(np.argmax(hh))]
    return float(kk[min(pic, key=lambda i: abs(kk[i]))])


def desplazamiento_linea_abs(a, b, maxdesp=15):
    """Desvío del borde real del fondo respecto de la línea proyectada desde el 3D (posición exacta)."""
    ks, hn, u2 = histograma_linea(GN, a, b)
    ks, hr, u1 = histograma_linea(GR, a, b)
    if u2 < 40:
        return None, None, u2
    return borde_cercano(ks, hn, maxdesp), borde_cercano(ks, hr, maxdesp), u2


def desplazamiento_linea(a, b, maxdesp=15):
    ks, hr, u1 = histograma_linea(GR, a, b)
    _, hn, u2 = histograma_linea(GN, a, b)
    if u1 < 40 or u2 < 40:
        return None, u1
    paso = 0.5
    m = int(maxdesp / paso)
    c = len(ks) // 2
    ref = hr[c - m: c + m + 1]
    ref = ref - ref.mean()
    mejor, mejor_s = -2, 0.0
    for s_ in range(-m, m + 1):
        w = hn[c - m + s_: c + m + 1 + s_]
        w = w - w.mean()
        cc = float(np.dot(ref, w) / ((np.linalg.norm(ref) * np.linalg.norm(w)) or 1))
        if cc > mejor:
            mejor, mejor_s = cc, s_ * paso
    return mejor_s, u1


def desplazamiento_objeto(r, maxdesp=20):
    """Coincidencia de plantilla sobre magnitud de gradiente (NCC): dónde está el objeto del greybox en el fondo."""
    x0, y0, x1, y1 = (int(round(v)) for v in r)
    x0, y0 = max(x0 - 6, maxdesp), max(y0 - 6, maxdesp)
    x1, y1 = min(x1 + 6, 1800 - maxdesp), min(y1 + 6, 1200 - maxdesp)
    if x1 - x0 < 12 or y1 - y0 < 12:
        return None
    mr = np.hypot(*GR)[y0:y1, x0:x1]
    mn = np.hypot(*GN)[y0 - maxdesp:y1 + maxdesp, x0 - maxdesp:x1 + maxdesp]
    if mr.std() < 1e-3:
        return None
    res_ = cv2.matchTemplate(mn, mr, cv2.TM_CCOEFF_NORMED)
    _, val, _, loc = cv2.minMaxLoc(res_)
    return loc[0] - maxdesp, loc[1] - maxdesp, float(val)


res, ok = {}, True
for nombre, r in rasgos.items():
    if isinstance(r[0], list):
        s_, s_grey, usados = desplazamiento_linea_abs(*r)
        if s_ is None:
            res[nombre] = {'estado': 'NO MEDIDO', 'motivo': f'{usados} muestras visibles de la línea'}
            ok = False
            continue
        desvio = abs(s_)
        est = 'APROBADO' if desvio <= UMBRAL else 'FALLÓ'
        ok &= est == 'APROBADO'
        res[nombre] = {'metodo': 'borde paralelo más cercano a la línea proyectada desde el 3D (histograma a lo largo de la línea)',
                       'desvio_px': round(desvio, 2), 'desplazamiento_px': s_,
                       'diagnostico_greybox_px': s_grey, 'muestras': usados, 'estado': est}
        continue
    obj = desplazamiento_objeto(r)
    if obj is not None and nombre != 'espejo':
        dx, dy, ncc = obj
        desvio = float(np.hypot(dx, dy))
        est = 'APROBADO' if desvio <= UMBRAL and ncc >= 0.5 else 'FALLÓ'
        ok &= est == 'APROBADO'
        res[nombre] = {'metodo': 'plantilla de gradiente (NCC) contra greybox sin juntas', 'desvio_px': round(desvio, 2),
                       'traslacion_optima': [dx, dy], 'ncc': round(ncc, 3), 'estado': est}
        continue
    ys, xs = np.nonzero(eg & banda(nombre, r))
    if len(xs) < 30:
        res[nombre] = {'estado': 'NO MEDIDO', 'motivo': f'{len(xs)} pixeles de borde en el greybox'}
        continue
    mejor = None
    for dy in range(-25, 26):
        for dx in range(-25, 26):
            x, y = xs + dx, ys + dy
            v = (x >= 0) & (x < 1800) & (y >= 0) & (y < 1200)
            c = float(np.mean(np.minimum(dist[y[v], x[v]], 15)))
            if mejor is None or c < mejor[0]:
                mejor = (c, dx, dy)
    d0 = dist[ys, xs]
    desvio = float(np.hypot(mejor[1], mejor[2]))
    est = 'APROBADO' if desvio <= UMBRAL and np.median(d0) <= UMBRAL else 'FALLÓ'
    ok &= est == 'APROBADO'
    res[nombre] = {'desvio_px': round(desvio, 2), 'traslacion_optima': [mejor[1], mejor[2]],
                   'chamfer_medio_optimo': round(mejor[0], 2), 'mediana_px': round(float(np.median(d0)), 2),
                   'p90_px': round(float(np.percentile(d0, 90)), 2),
                   'pct_a_3px': round(100 * float(np.mean(d0 <= 3)), 1), 'puntos': int(len(xs)), 'estado': est}

sup = (norm * 0.55).astype(np.uint8)
sup[ef] = (255, 255, 0)
sup[eg] = (0, 0, 255)
cv2.imwrite(str(salida / f'superposicion-{amb}.png'), sup)
out = {'ambiente': amb, 'fondo': str(fondo.name), 'tamano_original': [w0, h0],
       'normalizacion': modo, 'aspecto_original_vs_3_2_pct': round(100 * ((w0 / h0) / 1.5 - 1), 3), 'meta_px': UMBRAL,
       'rasgos': res, 'resultado': 'APROBADO' if ok else 'FALLÓ'}
(salida / f'validacion-{amb}.json').write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding='utf-8')
print(json.dumps(out, ensure_ascii=False))
