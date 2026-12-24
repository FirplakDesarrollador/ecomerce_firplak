import sys; S='C:/Users/Rik/AppData/Local/Temp/claude/s/414090423813/scratchpad/'; sys.path.insert(0,S)
from geo import *
im=cv2.imread(sys.argv[1]).astype(np.float32); H,W=im.shape[:2]
# base del vidrio (x=1,16 m a lo largo de la profundidad)
pts=np.array([placa_xyz(1.16,y,PISO_Z) for y in np.linspace(.05,-3,200)])
xs=np.arange(W); ybase=np.interp(xs,pts[:,0],pts[:,1],left=9999,right=9999)
X0,X1,D1=1430,1800,-28.0
d=np.clip((xs-X0)/(X1-X0),0,None)*D1
yy,xx=np.mgrid[0:H,0:W].astype(np.float32)
w=np.clip((ybase[None,:]-yy-12)/70,0,1)       # nada en la base del vidrio y el piso
w*= (xx>=1418)
mapy=yy-(d[None,:]*w)
out=cv2.remap(im,xx,mapy.astype(np.float32),cv2.INTER_CUBIC)
cv2.imwrite(sys.argv[2],out.clip(0,255).astype(np.uint8))
cv2.imwrite(S+'tap/ducha_v.jpg',np.vstack([im[700:1000,1350:1800],out[700:1000,1350:1800]]).clip(0,255).astype(np.uint8))
