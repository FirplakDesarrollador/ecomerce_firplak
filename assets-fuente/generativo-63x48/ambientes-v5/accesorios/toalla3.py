import sys, json; S='C:/Users/Rik/AppData/Local/Temp/claude/s/414090423813/scratchpad/'; sys.path.insert(0,S)
from geo import *
K=1000; XA,ZB=-.2,.85
Hw=np.load(S+'tap/Hw.npy')
A=np.array([[1/K,0,XA],[0,-1/K,ZB],[0,0,1]])      # rect (u,v) -> pared (x,z)
fondo=cv2.imread(S+'tap/ind_ducha.png').astype(np.float32)
pared=cv2.imread(S+'tap/pared_rect.png').astype(np.float32)
capa=cv2.imread(S+'tap/toalla_rect.png',cv2.IMREAD_UNCHANGED).astype(np.float32)
Hr,Wr=pared.shape[:2]
M=Hw@A
zona=np.zeros((Hr,Wr),np.float32); zona[250:770,600:1040]=1
zona=cv2.GaussianBlur(zona,(0,0),5)
wp=cv2.warpPerspective(pared,M,(1800,1350),flags=cv2.INTER_LANCZOS4)
wm=cv2.warpPerspective(zona,M,(1800,1350))
fondo=fondo*(1-wm[...,None])+wp*wm[...,None]
cv2.imwrite(S+'tap/ind_sin_toalla.png',fondo.clip(0,255).astype(np.uint8))
# sombra propia suave de la toalla (cuelga ~3 cm de la pared; sol hacia +x y abajo)
a=capa[...,3]/255
sh=cv2.GaussianBlur(np.roll(np.roll(a,14,1),10,0),(0,0),7)*.20*(1-a)
info=json.load(open('C:/Users/Rik/OneDrive/Escritorio/ecomerce_firplak/public/images/muebles/capas-63x48-v5/manifest.json',encoding='utf-8'))['cabinet_info']
medidas=sorted({v['medida'] for v in info.values()})
BARRA_IZQ=.447
for med in medidas:
    ancho=int(med.split('x')[0])/100
    x_izq=ancho/2+.15
    dx=x_izq-BARRA_IZQ
    T=np.array([[1,0,dx*K],[0,1,0],[0,0,1]])
    Mm=Hw@A@np.linalg.inv(T)@np.eye(3)
    Mm=Hw@A@np.array([[1,0,-0],[0,1,0],[0,0,1]])
    # desplazar en la pared: (x,z)->(x+dx,z)
    Mm=Hw@np.array([[1,0,dx],[0,1,0],[0,0,1]])@A
    rgb=cv2.warpPerspective(capa[...,:3],Mm,(1800,1200),flags=cv2.INTER_LANCZOS4)
    al=cv2.warpPerspective(a,Mm,(1800,1200),flags=cv2.INTER_LINEAR)
    so=cv2.warpPerspective(sh,Mm,(1800,1200),flags=cv2.INTER_LINEAR)
    # premultiplicado -> RGBA: color = toalla donde alfa, negro (sombra) donde solo sombra
    at=al+so*(1-al)
    col=np.where(at[...,None]>1e-3,rgb*al[...,None]/np.maximum(at[...,None],1e-3),0)
    out=np.dstack([col,at*255]).clip(0,255).astype(np.uint8)
    cv2.imwrite(S+f'tap/acc-industrial-toalla-{med}.png',out)
    print(med,'barra',round(x_izq,3),'a',round(x_izq+.343,3))
