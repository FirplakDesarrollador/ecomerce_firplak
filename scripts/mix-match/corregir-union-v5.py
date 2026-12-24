"""Corrige la unión pared-piso de una imagen IA de 1800x1350 (placa + franja) con una deformación vertical suave.
Los desvíos (x, px) son los UNION_VISIBLE_PX que imprime agregar-ambiente-ia-v5.py --sin-deformar.
  python scripts/mix-match/corregir-union-v5.py <entrada.png> <salida.png> "[(1100,4),(1020,5),...]" [x_fin]
Con x_fin la corrección se apaga entre x_fin y x_fin+70 (p. ej. donde empieza la bañera).
--todo-abajo: el piso se mueve con la unión y se estira hasta el borde de abajo (sin quiebre en la esquina ni abajo).
--faldon x_esq y_esq pendiente: a la derecha de la esquina la línea es la unión piso-faldón (el faldón no se
  parte: solo se estira su franja baja)."""
import sys,cv2,numpy as np
src,dst=sys.argv[1],sys.argv[2]; pts=eval(sys.argv[3])  # [(x,d),...]
im=cv2.imread(src); H,W=im.shape[:2]
xs,ds=zip(*pts); c=np.polyfit(xs,ds,2)
yy,xx=np.mgrid[0:H,0:W].astype(np.float32)
d=np.polyval(c,np.clip(xx,min(xs),max(xs)))
if len(sys.argv)>4 and sys.argv[4][0]!='-': d*=np.clip((float(sys.argv[4])+70-xx)/70,0,1)
linea=(879-1166)/980*xx+1166+560*(1166-879)/980  # recta aproximada de la unión
if '--faldon' in sys.argv:
    i=sys.argv.index('--faldon'); xe,ye,pe=map(float,sys.argv[i+1:i+4])
    linea=np.where(xx>xe, np.maximum(linea, ye+(xx-xe)*pe), linea)
w=np.clip((yy-(linea-160))/160,0,1)*np.clip((H-yy)/max(1,1),0,1)
w=np.where(yy>linea, np.clip((H-1-yy)/np.maximum(H-1-linea,1),0,1) if '--todo-abajo' in sys.argv else np.clip(1-(yy-linea)/220,0,1), w)
cv2.imwrite(dst,cv2.remap(im,xx,(yy+d*w).astype(np.float32),cv2.INTER_LANCZOS4,borderMode=cv2.BORDER_REPLICATE))
print('coef',c)
