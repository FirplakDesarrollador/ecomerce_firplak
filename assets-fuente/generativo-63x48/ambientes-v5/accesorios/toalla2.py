import numpy as np, cv2
S='C:/Users/Rik/AppData/Local/Temp/claude/s/414090423813/scratchpad/'
K=1000; XA,ZB=-.2,.85
rec=cv2.imread(S+'tap/ind_rect.png').astype(np.float32); Hr,Wr=rec.shape[:2]
lum=rec@np.float32([.114,.587,.299])
# periodo de las baldosas (autocorrelación del perfil de columnas en zona limpia)
prof=lum[800:1000,100:600].mean(0); prof-=prof.mean()
ac=np.correlate(prof,prof,'full')[len(prof)-1:]; P=int(np.argmax(ac[40:120])+40)
print('periodo px',P)
# zona de la toalla + barra (+ anillo para su sombra)
U0,U1,V0,V1=630,1010,270,745
TU0,TU1,TV0,TV1=711,981,322,722
zona=np.zeros((Hr,Wr),np.uint8); zona[V0:V1,U0:U1]=1
zr=cv2.dilate(zona,np.ones((41,41),np.uint8))
def juntas(v0,v1,u0,u1):
    p=lum[v0:v1,u0:u1].mean(0); hp=p-cv2.GaussianBlur(p[None],(0,0),8)[0]
    return np.array([u0+i for i in range(2,len(hp)-2) if hp[i]==hp[i-2:i+3].max() and hp[i]>1.5],float)
def emparejar(a,b):
    r=[]
    for x in a:
        j=np.argmin(np.abs(b-x))
        if abs(b[j]-x)<12: r.append((x,b[j]))
    return np.array(r)
VA,VB=810,1010
jt=emparejar(juntas(770,850,540,1120),juntas(970,1050,540,1120))   # destino
jt=jt[np.argsort(jt[:,0])]
print('jt',jt[:,0].astype(int).tolist())
# completar juntas que falten (huecos de más de 1,5 periodos) y extender a los lados
def completar(j,lo,hi):
    j=list(map(tuple,j)); out=[j[0]]
    for a in j[1:]:
        p=out[-1]
        while a[0]-p[0]>1.5*P: p=(p[0]+P,p[1]+P); out.append(p)
        out.append(a)
    while out[0][0]>lo: out.insert(0,(out[0][0]-P,out[0][1]-P))
    while out[-1][0]<hi: out.append((out[-1][0]+P,out[-1][1]+P))
    return np.array(out)
jt=completar(jt,U0-70,U1+70)
js=emparejar(juntas(770,850,150,560),juntas(970,1050,150,560)); js=js[np.argsort(js[:,0])]     # fuente limpia
print('juntas destino',len(jt),'fuente',len(js))
mapx=np.tile(np.arange(Wr,dtype=np.float32),(Hr,1))
for v in range(Hr):
    tv=(v-VA)/(VB-VA)
    jd=jt[:,0]+(jt[:,1]-jt[:,0])*tv; jf=js[:,0]+(js[:,1]-js[:,0])*tv
    nf=len(jf)-1
    for k in range(len(jd)-1):
        u0,u1=int(np.ceil(jd[k])),int(np.ceil(jd[k+1]))
        m=k%nf
        tt=(np.arange(u0,u1)-jd[k])/(jd[k+1]-jd[k])
        mapx[v,u0:u1]=jf[m]+tt*(jf[m+1]-jf[m])
mapy=np.tile(np.arange(Hr,dtype=np.float32)[:,None],(1,Wr))
src=cv2.remap(rec,mapx,mapy,cv2.INTER_LINEAR)
lf=cv2.GaussianBlur(rec,(0,0),12)
lfi=cv2.GaussianBlur(cv2.inpaint(lf.clip(0,255).astype(np.uint8),zr,30,cv2.INPAINT_TELEA).astype(np.float32),(0,0),10)
fill=src-cv2.GaussianBlur(src,(0,0),12)+lfi
w=cv2.GaussianBlur(zr.astype(np.float32),(0,0),6)[...,None]
pared=rec*(1-w)+fill*w
# máscara de la toalla y la barra
barra=((lum<110)&(zona>0)).astype(np.uint8)
barra=cv2.dilate(cv2.morphologyEx(barra,cv2.MORPH_OPEN,np.ones((3,3),np.uint8)),np.ones((5,5),np.uint8))
tz=np.zeros((Hr,Wr),np.uint8); cv2.rectangle(tz,(TU0,TV0),(TU1,TV1),1,-1)
m=np.maximum(tz,barra).astype(np.float32)
m=cv2.GaussianBlur(m,(0,0),1.2)
# sombra de la toalla sobre la pared (oscurecimiento fuera de la máscara)
fl=np.clip(cv2.GaussianBlur(lum,(0,0),3)/np.maximum(cv2.GaussianBlur(pared@np.float32([.114,.587,.299]),(0,0),3),1),0,1)
sa=np.clip(1-fl,0,.6)*(zr>0)*(1-m)
sa=np.where(sa>.03,sa,0)
a=m
col=np.where(m[...,None]>.01,rec,0)
capa=np.dstack([col,a*255])
cv2.imwrite(S+'tap/toalla_rect.png',capa.clip(0,255).astype(np.uint8))
cv2.imwrite(S+'tap/pared_rect.png',pared.clip(0,255).astype(np.uint8))
ys,xs=np.nonzero(m>.5); print('toalla u',xs.min(),xs.max(),'v',ys.min(),ys.max(),'x m',XA+xs.min()/K,XA+xs.max()/K,'z',ZB-ys.min()/K,ZB-ys.max()/K)
v=np.hstack([rec[200:800,550:1100],pared[200:800,550:1100],np.dstack([a*255]*3)[200:800,550:1100]])
cv2.imwrite(S+'tap/toalla_v.jpg',cv2.resize(v,None,fx=.6,fy=.6).clip(0,255).astype(np.uint8))
