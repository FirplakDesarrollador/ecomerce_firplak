"""Guía en perspectiva (cámara v5) del Moderno (pared de plaster continua, sin listones): deja libre la pared para un mueble de 155 cm.
Ventana de madera con persiana de lino a la izquierda (x<=-0.95), espejo con LED cálido,
aplique, repisa, toallero, canasto y ficus a la derecha (x>=0.9), tapete a la derecha, entre el mueble y el canasto.
  python scripts/mix-match/guia-moderno-v5.py <salida.png> [--con-155]"""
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
def caja(x0, x1, y0, y1, z0, z1, cf, cl, ct):
    poly([(x0, y1, z1), (x1, y1, z1), (x1, y0, z1), (x0, y0, z1)], ct)
    poly([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], cf)
    poly([(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)], cl)
PARED = (150, 170, 190); PISO = (150, 160, 170); MAD = (95, 150, 200)
poly([(-3, 0, 3), (3, 0, 3), (3, 0, PISO_Z), (-3, 0, PISO_Z)], PARED)
poly([(-3, 0, PISO_Z), (3, 0, PISO_Z), (3, -3, PISO_Z), (-3, -3, PISO_Z)], PISO)
for x in np.arange(-3, 3, .6): linea((x, 0, PISO_Z), (x, -3, PISO_Z), (135, 145, 155), 2)
for y in np.arange(0, -3, -.6): linea((-3, y, PISO_Z), (3, y, PISO_Z), (135, 145, 155), 2)
# espejo rectangular con LED cálido detrás
halo = np.zeros_like(img); poly([(-.36, -.03, 1.88), (.36, -.03, 1.88), (.36, -.03, .98), (-.36, -.03, .98)], (120, 200, 255), halo)
img[:] = np.maximum(img, cv2.GaussianBlur(halo, (0, 0), 14))
poly([(-.32, -.04, 1.85), (.32, -.04, 1.85), (.32, -.04, 1.02), (-.32, -.04, 1.02)], (120, 128, 132))
# aplique de pared a la izquierda del espejo, sobre el panel
caja(-.62, -.56, -.12, -.06, 1.30, 1.50, (220, 245, 255), (200, 230, 245), (230, 250, 255))
# ventana de madera con persiana romana de lino
poly([(-2, 0, 2.2), (-.95, 0, 2.2), (-.95, 0, .40), (-2, 0, .40)], MAD)
poly([(-2, -.01, 2.12), (-1.02, -.01, 2.12), (-1.02, -.01, .48), (-2, -.01, .48)], (70, 140, 80))
poly([(-2, -.02, 2.12), (-1.02, -.02, 2.12), (-1.02, -.02, 1.45), (-2, -.02, 1.45)], (200, 225, 235))
caja(-2, -.92, -.14, 0, .36, .40, MAD, MAD, (110, 165, 210))
# repisa de madera con decoración (derecha, alta)
caja(1.0, 1.45, -.22, 0, 1.10, 1.14, MAD, MAD, (110, 165, 210))
caja(1.05, 1.22, -.18, -.04, 1.14, 1.22, (220, 230, 235), (200, 210, 215), (235, 240, 240))
caja(1.30, 1.38, -.14, -.06, 1.14, 1.32, (40, 70, 110), (30, 60, 100), (50, 80, 120))
# toallero con toalla beige
linea((1.0, -.07, .95), (1.35, -.07, .95), (180, 180, 180), 5)
poly([(1.07, -.08, .95), (1.28, -.08, .95), (1.28, -.08, .55), (1.07, -.08, .55)], (190, 215, 230))
# canasto tejido en el piso
c = np.array([1.30, -.20]); r = .15
pts_b = [P(c[0] + r * np.cos(a), c[1] + r * np.sin(a), PISO_Z) for a in np.linspace(0, 2 * np.pi, 40)]
pts_t = [P(c[0] + r * 1.1 * np.cos(a), c[1] + r * 1.1 * np.sin(a), PISO_Z + .32) for a in np.linspace(0, 2 * np.pi, 40)]
hull = cv2.convexHull(np.int32(pts_b + pts_t)); cv2.fillPoly(img, [hull], (70, 120, 170), cv2.LINE_AA)
cv2.fillPoly(img, [np.int32(pts_t)], (150, 190, 210), cv2.LINE_AA)
# ficus en matera estriada, esquina derecha al frente
c = np.array([1.72, -.35]); r = .21
pts_b = [P(c[0] + r * np.cos(a), c[1] + r * np.sin(a), PISO_Z) for a in np.linspace(0, 2 * np.pi, 40)]
pts_t = [P(c[0] + r * np.cos(a), c[1] + r * np.sin(a), PISO_Z + .55) for a in np.linspace(0, 2 * np.pi, 40)]
hull = cv2.convexHull(np.int32(pts_b + pts_t)); cv2.fillPoly(img, [hull], (200, 215, 225), cv2.LINE_AA)
tronco = P(c[0], c[1], PISO_Z + .55); copa = P(c[0], c[1], 1.7)
cv2.line(img, tuple(np.int32(tronco)), tuple(np.int32(copa)), (40, 60, 70), 6)
cv2.ellipse(img, tuple(np.int32(P(c[0], c[1], 1.45))), (150, 300), 0, 0, 360, (50, 120, 60), -1, cv2.LINE_AA)
# tapete con flecos a la derecha del mueble (delante del de 155 no se vería: queda fuera de la placa)
poly([(.36, -.52, PISO_Z + .005), (1.08, -.52, PISO_Z + .005), (1.08, -1.02, PISO_Z + .005), (.36, -1.02, PISO_Z + .005)], (200, 220, 230))
if '--con-155' in sys.argv:
    V = [(x, y, z) for x in (-.775, .775) for y in (0, -.48) for z in (.06, .62)]
    for a in V:
        for b in V:
            if sum(u != v for u, v in zip(a, b)) == 1: linea(a, b, (0, 0, 255), 3)
cv2.imwrite(OUT, np.clip(img, 0, 255).astype(np.uint8))
print('GUIA', OUT)
