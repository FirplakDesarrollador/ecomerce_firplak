import sys, json; S='C:/Users/Rik/AppData/Local/Temp/claude/s/414090423813/scratchpad/'; sys.path.insert(0,S)
from geo import *
ph=cv2.imread("C:/Users/Rik/.claude/projects/C--Users-Rik-OneDrive-Escritorio-ecomerce-firplak-Mix-Macht-Mappy/fad4b6d6-c9ab-40f1-b5e8-6479a29687c3/tool-results/mcp-hearthbot-blob-1798057727501-ehbeph.png").astype(np.float32)
h,w=ph.shape[:2]; print('foto',w,h)
# fondo blanco por relleno desde las esquinas
g=ph.mean(2); fondo=(g>246).astype(np.uint8)
n,lab=cv2.connectedComponents(fondo)
bg=np.isin(lab,[lab[0,0],lab[0,-1],lab[-1,0],lab[-1,-1]])
a=(~bg).astype(np.float32)
a=cv2.GaussianBlur(cv2.morphologyEx(a,cv2.MORPH_OPEN,np.ones((3,3),np.uint8)),(0,0),.8)
ys,xs=np.nonzero(a>.5); print('bbox',xs.min(),xs.max(),ys.min(),ys.max())
MM=.194/405                       # m por px (espejo de ~19 cm)
CX,CY=407,310                     # centro del espejo en la foto
fondo_nc=cv2.imread('C:/Users/Rik/OneDrive/Escritorio/ecomerce_firplak/assets-fuente/generativo-63x48/ambientes-v5/generados/nuevoclasico/enchape-lampara-baja.png').astype(np.float32)
pos={'48x38':(-.43,.78),'48x43':(-.43,.78),'63x48':(-.51,.64)}
YP=-.06
for med,(xc,zc) in pos.items():
    def P(u,v): return placa_xyz(xc+(u-CX)*MM,YP,zc-(v-CY)*MM)
    src=np.float32([[0,0],[w,0],[w,h],[0,h]]); dst=np.float32([P(*p) for p in src])
    Hm=cv2.getPerspectiveTransform(src,dst)
    k=3; Hk=np.diag([k,k,1.])@Hm
    rgb=cv2.resize(cv2.warpPerspective(ph,Hk,(1800*k,1200*k),flags=cv2.INTER_AREA),(1800,1200),interpolation=cv2.INTER_AREA)
    al=cv2.resize(cv2.warpPerspective(a,Hk,(1800*k,1200*k),flags=cv2.INTER_LINEAR),(1800,1200),interpolation=cv2.INTER_AREA)
    rgb=rgb/np.maximum(al[...,None],1e-3)
    # cromo con el tono cálido del cuarto
    pared=cv2.GaussianBlur(fondo_nc[:1200],(0,0),30)
    tinte=pared/np.maximum(pared.mean(2,keepdims=True),1)
    rgb=rgb*(.8+.2*tinte)*.92
    # sombra suave en la pared (sol hacia +x y abajo)
    o=placa_xyz(xc+.07,0,zc-.045)-placa_xyz(xc,0,zc)
    sh=cv2.GaussianBlur(cv2.warpAffine(al,np.float32([[1,0,o[0]],[0,1,o[1]]]),(1800,1200)),(0,0),5)*.18*(1-al)
    at=al+sh*(1-al)
    col=np.where(at[...,None]>1e-3,rgb*al[...,None]/np.maximum(at[...,None],1e-3),0)
    cv2.imwrite(S+f'tap/acc-nuevoclasico-aumento-{med}.png',np.dstack([col,at*255]).clip(0,255).astype(np.uint8))
    ys,xs=np.nonzero(al>.5); print(med,'px',xs.min(),xs.max(),ys.min(),ys.max())
