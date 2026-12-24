# -*- coding: utf-8 -*-
import cv2,numpy as np
M='assets-fuente/generativo-63x48/ambientes-v5/generados/midcentury/moodboard-azul/montaje'
N='assets-fuente/generativo-63x48/ambientes-v5/generados/midcentury/moodboard-azul/noche'
S='C:/Users/Rik/AppData/Local/Temp/claude/s/414090423813/scratchpad'
d=cv2.imread(N+'/base-dia.png').astype(np.float32)
n=cv2.imread(N+'/noche-10-1800.png').astype(np.float32)
f=cv2.imread(M+'/franja.png').astype(np.float32)
full=np.vstack([d,f])
def marmol(img, cx):
    hsv=cv2.cvtColor(np.clip(img,0,255).astype(np.uint8),cv2.COLOR_BGR2HSV)
    t=((hsv[...,1]>110)&((hsv[...,0]<20)|(hsv[...,0]>160))).astype(np.uint8)
    t=cv2.morphologyEx(cv2.dilate(t,np.ones((5,5))),cv2.MORPH_CLOSE,np.ones((41,41)))
    m=(1-t).astype(np.uint8); m[:900]=0
    k,et=cv2.connectedComponents(m)
    abajo=np.unique(et[-1][et[-1]>0])
    return np.isin(et,abajo).astype(np.float32)
w=marmol(full,900)
cv2.imwrite(S+'/w.png',(w*255).astype(np.uint8)[850:,::2])
closed=cv2.morphologyEx(full,cv2.MORPH_CLOSE,np.ones((17,17)))
def nb(x,s,ww): return cv2.GaussianBlur(x*ww[...,None],(0,0),s)/np.maximum(cv2.GaussianBlur(ww,(0,0),s),1e-3)[...,None]
illum=nb(closed,7,w)
refl=full/np.maximum(illum,1)
nw=marmol(n,900)
nc=cv2.morphologyEx(n,cv2.MORPH_CLOSE,np.ones((17,17)))
blanco=np.median(nc[nw>.5].reshape(-1,3),0)
Ln=nc@np.float32([.0722,.7152,.2126]); Ln=np.vstack([Ln,np.repeat(Ln[-1:],150,0)])
ww=np.vstack([nw,np.repeat(nw[-1:],150,0)])
fac=cv2.GaussianBlur(Ln*ww,(0,0),150)/np.maximum(cv2.GaussianBlur(ww,(0,0),150),1e-3)
fac=np.clip(fac/(blanco@np.float32([.0722,.7152,.2126])),.85,1.08)
tgt=blanco[None,None]*fac[...,None]
out=refl*tgt
wb=cv2.GaussianBlur(w,(0,0),1.2)[...,None]
tl=1-w[:1200]
R=nb(n[1100:],20,tl[1100:])/np.maximum(nb(d[1100:],20,tl[1100:]),1)
gT=cv2.GaussianBlur(R[-12:].mean(0)[None],(0,0),15)[0]
base=np.vstack([n,f*gT[None]])
res=np.clip(out*wb+base*(1-wb),0,255).astype(np.uint8)
# franja sobre la unión pared-piso: geometría de la placa de día (la IA la corre unos px), con la luz de la noche
tl0=1-w[:1200]
borde=cv2.dilate((w[:1200]>.5).astype(np.uint8),np.ones((3,3)))-(w[:1200]>.5).astype(np.uint8)
banda=cv2.dilate(borde,np.ones((29,29))).astype(np.float32)*tl0
banda[:, 1500:]=0
banda=cv2.GaussianBlur(banda,(0,0),4)*tl0
Rp=nb(n,20,tl0)/np.maximum(nb(d,20,tl0),1)
fix=np.clip(d*Rp,0,255)
res=res.astype(np.float32); res[:1200]=res[:1200]*(1-banda[...,None])+fix*banda[...,None]
res=np.clip(res,0,255).astype(np.uint8)
cv2.imwrite(N+'/placa-noche.png',res[:1200]); cv2.imwrite(N+'/franja-noche.png',res[1200:])
cv2.imwrite(S+'/z1.png',res[950:,::2])
# lÃ¡mpara encendida: halo del bombillo y charco de luz suave en el plaster
p=cv2.imread(N+'/placa-noche.png').astype(np.float32)
Y,X=np.mgrid[:1200,:1800].astype(np.float32)
by,bx=268,1080
r=np.hypot(X-bx,(Y-by)*1.0)
bloom=np.exp(-(r/28)**2)*.75+np.exp(-(r/110)**2)*.32
charco=np.exp(-((X-bx)/260)**2-((Y-(by+120))/230)**2)*.26/(1+np.exp(-(Y-by)/25))
luz=np.clip(bloom+charco,0,.92)[...,None]*np.float32([.80,.95,1.0])[None,None]   # BGR, blanco cÃ¡lido del vidrio
p=255-(255-p)*(1-luz)                     # screen: ilumina sin quemar
cv2.imwrite(N+'/placa-noche.png',np.clip(p,0,255).astype(np.uint8))
cv2.imwrite(S+'/z2.png',p[100:700,700:1500].astype(np.uint8)[::2,::2])
