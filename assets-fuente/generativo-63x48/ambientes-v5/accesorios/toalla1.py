import sys; S='C:/Users/Rik/AppData/Local/Temp/claude/s/414090423813/scratchpad/'; sys.path.insert(0,S)
from geo import *
im=cv2.imread(S+'tap/ind1350.png').astype(np.float32)
K=1000; XA,XB,ZA,ZB=-.2,1.12,-.29,.85
Wr,Hr=int((XB-XA)*K),int((ZB-ZA)*K)
# mapa: píxel rectificado (u,v) -> placa (x,y)
uu,vv=np.meshgrid(np.arange(Wr),np.arange(Hr))
X=XA+uu/K; Z=ZB-vv/K
pts=np.stack([X.ravel(),Z.ravel()],1)
# placa_xyz vectorizado vía la homografía de pared: muestreo denso por puntos
src=np.float32([[x,z] for x in np.linspace(XA,XB,8) for z in np.linspace(ZA,ZB,8)])
dst=np.float32([placa_xyz(x,0,z) for x,z in src])
Hw,_=cv2.findHomography(src,dst)
q=(Hw@np.vstack([pts.T,np.ones(len(pts))])); q=(q[:2]/q[2]).T.reshape(Hr,Wr,2).astype(np.float32)
rec=cv2.remap(im,q[...,0],q[...,1],cv2.INTER_CUBIC)
np.save(S+'tap/Hw.npy',Hw)
cv2.imwrite(S+'tap/ind_rect.png',rec.clip(0,255).astype(np.uint8))
cv2.imwrite(S+'tap/ind_rect_s.jpg',cv2.resize(rec,(Wr//2,Hr//2)).clip(0,255).astype(np.uint8))
print(Wr,Hr)
