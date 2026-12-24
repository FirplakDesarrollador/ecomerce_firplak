"""Guía en perspectiva (cámara v5) del Mid-century terracota: deja libre la pared para un mueble de 155 cm.
Ventana a la izquierda (borde x<=-0.95 m), bañera contra la pared derecha (x 0.89-1.64) con mampara de arco,
toallero en la mampara, espejo redondo y dos apliques de globo centrados, enchapado vertical hasta z 0.86.
  python scripts/mix-match/guia-midcentury-terracota-v5.py <salida.png> [--con-155]"""
import json,math,numpy as np,cv2
from pathlib import Path
A=Path('assets-fuente/generativo-63x48/ambientes-v5'); W,H=1800,1200; PISO_Z=-.29
e=json.loads((A/'encuadre-v5.json').read_text(encoding='utf-8'))
(rx,_,rz),C=e['camera_rotation'],np.array(e['camera_position']); f,(sx,sy)=e['environment_lens_mm']/36,e['environment_shift']
R=(np.array([[math.cos(rz),-math.sin(rz),0],[math.sin(rz),math.cos(rz),0],[0,0,1]])@np.array([[1,0,0],[0,math.cos(rx),-math.sin(rx)],[0,math.sin(rx),math.cos(rx)]]))
def camara(x,y,z):
    p=R.T@(np.array([x,y,z])-C); return np.array([W/2+(p[0]/-p[2]*f-sx)*W,H/2-(p[1]/-p[2]*f-sy)*W])
def proy(x,z): return camara(x,0,z)
UNION=((879-1166)/980,1166+560*(1166-879)/980)
def suelo(x):
    px=proy(x,PISO_Z)[0]; return np.array([px,UNION[0]*px+UNION[1]])
HM=cv2.getPerspectiveTransform(np.float32([[-1,PISO_Z],[1.2,PISO_Z],[-1,1.3],[1.2,1.3]]),np.float32([suelo(-1),suelo(1.2),proy(-1,1.3),proy(1.2,1.3)]))
_s,_d=[],[]
for _x in np.linspace(-1.2,1.6,12):
    for _z in np.linspace(PISO_Z,1.5,8):
        _s.append(camara(_x,0,_z)); _v=HM@[_x,_z,1]; _d.append(_v[:2]/_v[2])
G,_=cv2.findHomography(np.float32(_s),np.float32(_d))
def placa_xyz(x,y,z):
    v=G@[*camara(x,y,z),1]; return v[:2]/v[2]
def inv_pared(px,py):
    q=np.linalg.inv(HM)@[px,py,1]; return q[:2]/q[2]
import sys
OUT = sys.argv[1]; HH = 1350
img = np.zeros((HH, W, 3), np.float32)
def P(x, y, z): return placa_xyz(x, y, z)
def poly(pts, col, im=None):
    cv2.fillPoly(img if im is None else im, [np.int32([P(*p) for p in pts])], col, cv2.LINE_AA)
def linea(a, b, col, t=2):
    cv2.line(img, tuple(np.int32(P(*a))), tuple(np.int32(P(*b))), col, t, cv2.LINE_AA)
TER = (78, 112, 186)        # BGR plaster terracota anaranjado
BLANCO = (232, 236, 238); JUNTA = (95, 110, 170)
ZT, XW, XB, XR = 0.86, -0.95, 0.89, 1.64   # tope del enchape, borde de ventana, mampara, pared derecha
# pared del fondo
poly([(-3, 0, 3), (XR, 0, 3), (XR, 0, PISO_Z), (-3, 0, PISO_Z)], TER)
poly([(-3, 0, ZT), (XR, 0, ZT), (XR, 0, PISO_Z), (-3, 0, PISO_Z)], BLANCO)
# pared derecha (y hacia la cámara)
poly([(XR, 0, 3), (XR, -2.6, 3), (XR, -2.6, PISO_Z), (XR, 0, PISO_Z)], tuple(c * .9 for c in TER))
poly([(XR, 0, ZT), (XR, -2.6, ZT), (XR, -2.6, PISO_Z), (XR, 0, PISO_Z)], tuple(c * .92 for c in BLANCO))
# piso de terrazo
piso = np.full((HH, W, 3), (215, 222, 228), np.float32)
rng = np.random.default_rng(7)
colores = [(60, 90, 150), (40, 60, 95), (150, 160, 170), (70, 70, 70), (90, 140, 200), (30, 35, 40)]
for _ in range(9000):
    x, y = rng.uniform(-1.6, 2.0), rng.uniform(-3.2, 0)
    r = rng.uniform(.004, .014)
    c = colores[rng.integers(len(colores))]
    pts = [P(x + r * np.cos(a) * rng.uniform(.6, 1.2), y + r * np.sin(a) * rng.uniform(.6, 1.2), PISO_Z) for a in np.linspace(0, 2 * np.pi, 7)[:-1]]
    cv2.fillPoly(piso, [np.int32(pts)], c, cv2.LINE_AA)
m = np.zeros((HH, W), np.uint8)
cv2.fillPoly(m, [np.int32([P(-3, 0, PISO_Z), P(XR, 0, PISO_Z), P(XR, -2.6, PISO_Z), P(-3, -2.6, PISO_Z)])], 255)
img[m > 0] = piso[m > 0]
# juntas del enchape (7,5 x 30 cm, vertical, hiladas a hueso, juntas alineadas)
for k, z in enumerate(np.arange(PISO_Z, ZT, .30)):
    linea((-3, 0, z), (XR, 0, z), JUNTA, 2)
    for x in np.arange(-3, XR, .075):
        linea((x, 0, z), (x, 0, min(z + .30, ZT)), JUNTA, 2)
linea((-3, 0, ZT), (XR, 0, ZT), (200, 205, 210), 3)
for k, z in enumerate(np.arange(PISO_Z, ZT, .30)):
    linea((XR, 0, z), (XR, -2.6, z), JUNTA, 2)
    for y in np.arange(0, -2.6, -.075):
        linea((XR, y, z), (XR, y, min(z + .30, ZT)), JUNTA, 2)
# ventana (izquierda, sin tocar la zona del mueble)
poly([(-1.8, 0, 2.2), (XW, 0, 2.2), (XW, 0, .40), (-1.8, 0, .40)], (20, 18, 14))
poly([(-1.8, 0, 2.1), (XW - .05, 0, 2.1), (XW - .05, 0, .46), (-1.8, 0, .46)], (60, 70, 35))
poly([(-1.8, 0, .40), (XW + .03, 0, .40), (XW + .03, -.12, .40), (-1.8, -.12, .40)], (200, 210, 215))
# bañera contra la pared derecha, faldón enchapado
TB, YB = 0.26, -1.75
poly([(XB, 0, TB), (XR, 0, TB), (XR, YB, TB), (XB, YB, TB)], (245, 245, 245))
poly([(XB + .07, -.07, TB), (XR - .07, -.07, TB), (XR - .07, YB + .07, TB), (XB + .07, YB + .07, TB)], (225, 228, 230))
poly([(XB, 0, TB), (XB, YB, TB), (XB, YB, PISO_Z), (XB, 0, PISO_Z)], BLANCO)
for k, z in enumerate(np.arange(PISO_Z, TB, .30)):
    linea((XB, 0, z), (XB, YB, z), JUNTA, 2)
    for y in np.arange(0, YB, -.075):
        linea((XB, y, z), (XB, y, min(z + .30, TB)), JUNTA, 2)
# mampara de vidrio con arco, marco negro fino, sobre el borde de la bañera
YM, ZM = -0.70, 1.20
arco = [(XB + .02, YM / 2 + (-YM / 2) * np.cos(a), ZM + (-YM / 2) * np.sin(a)) for a in np.linspace(0, np.pi, 40)]
marco = [(XB + .02, 0, TB)] + [(XB + .02, YM, TB)] + [(XB + .02, YM, ZM)] + arco[::-1][::-1] + [(XB + .02, 0, ZM)]
vid = img.copy(); poly(marco, (205, 215, 215), vid); img[:] = img * .82 + vid * .18
pts = [(XB + .02, YM, TB), (XB + .02, YM, ZM)] + arco[::-1] + [(XB + .02, 0, ZM), (XB + .02, 0, TB)]
for a, b in zip(pts[:-1], pts[1:]): linea(a, b, (15, 15, 15), 4)
# toallero en la mampara con toalla blanca
linea((XB - .02, -.25, 1.0), (XB - .02, -.65, 1.0), (15, 15, 15), 5)
poly([(XB - .03, -.30, 1.0), (XB - .03, -.60, 1.0), (XB - .03, -.60, .62), (XB - .03, -.30, .62)], (240, 242, 242))
# espejo redondo marco negro y apliques de globo
c, r = (0, 0, 1.15), .25
anillo = [P(r * np.cos(a), 0, 1.15 + r * np.sin(a)) for a in np.linspace(0, 2 * np.pi, 80)]
cv2.fillPoly(img, [np.int32(anillo)], (150, 150, 140), cv2.LINE_AA)
cv2.polylines(img, [np.int32(anillo)], True, (15, 15, 15), 5, cv2.LINE_AA)
for x in (-.45, .45):
    q = P(x, -.08, 1.32); cv2.circle(img, tuple(np.int32(q)), 22, (250, 252, 255), -1, cv2.LINE_AA)
    cv2.circle(img, tuple(np.int32(P(x, 0, 1.32))), 9, (15, 15, 15), -1, cv2.LINE_AA)
if '--con-155' in sys.argv:
    V = [(x, y, z) for x in (-.775, .775) for y in (0, -.48) for z in (.06, .62)]
    for a in V:
        for b in V:
            if sum(u != v for u, v in zip(a, b)) == 1: linea(a, b, (0, 0, 255), 3)
cv2.imwrite(OUT, np.clip(img, 0, 255).astype(np.uint8))
print('GUIA', OUT)
