# NYXA, V0.1 (DRAFT). Verantwortung: Johannes Süß. Erzeugt mit Claude Code, 2026-12-29 CET. Übergabe: handoffs/2026/12/2026-12-29_FILM_WERKTISCH_WELTEN_HANDOFF_V0.1.md
import cv2,numpy as np,subprocess,sys
cv2.setNumThreads(2);W,H,F=960,540,24;D='./'
I=[cv2.imread(f'{D}film/m/sf/s{i}.png').astype(np.float32) for i in range(1,9)];h,w=I[0].shape[:2]
P=[(.50,.47),(.22,.445),(.115,.515),(.17,.42),(.26,.45),(.57,.52)];K=.085;G=[0,10,26,38,50,64,75,84]
yy,xx=np.mgrid[0:h,0:w].astype(np.float32);d=np.sqrt(((xx/w-.5)/.5)**2+((yy/h-.5)/.5)**2);MA=np.clip((1.0-d)/.35,0,1);MA=MA*MA*(3-2*MA)
T=[cv2.imread(f'{D}an/t{i}.png',-1).astype(np.float32) for i in range(3)]
e=lambda x:(lambda t:t*t*(3-2*t))(max(0,min(1,x)))
# s: Lage der Fahrt. Ganze Zahl i = Bild i füllt den Rahmen; dazwischen wächst Bild i+1 um Bild i herum
def bild(s,z=1.):
    i=min(6,int(s));q=s-i
    if i==6:M=np.float32([[W/w*z,0,W/2*(1-z)],[0,H/h*z,H/2*(1-z)]]);return cv2.warpAffine(I[6],M,(W,H),flags=cv2.INTER_AREA)
    k=K**q*z   # Breite von Bild i im Rahmen
    px,py=P[i];S=k/K   # Vergrößerung von Bild i+1
    # Mitte von Bild i wandert von der Rahmenmitte zu seinem Platz in Bild i+1
    g=(1-K**q)/(1-K) if q>0 else 0;cx=.5+(px-.5)*g;cy=.5+(py-.5)*g
    M1=np.float32([[S*W/w,0,(cx-px*S)*W],[0,S*H/h,(cy-py*S)*H]]);A=cv2.warpAffine(I[i+1],M1,(W,H),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
    if q>.97:return A
    M0=np.float32([[k*W/w,0,(cx-.5*k)*W],[0,k*H/h,(cy-.5*k)*H]]);B=cv2.warpAffine(I[i],M0,(W,H),flags=cv2.INTER_AREA);m=cv2.warpAffine(MA,M0,(W,H));full=cv2.warpAffine(np.ones_like(MA),M0,(W,H));u=e(q/.12);m=(full*(1-u)+m*u)*(1-e((q-.62)/.35));dk=1-e((q-.10)/.38);return A*(1-(m*dk)[...,None])+B*m[...,None]
def zeit(t):
    if t<81.2:
        for i in range(6,-1,-1):
            if t>=G[i]:
                if i==6:return bild(6,1+.05*(1-e((t-75)/6)))
                x=(t-(G[i+1]-2.6))/2.6;return bild(i+e(x),1+.06*(t-G[i])/(G[i+1]-G[i])*(1-e(x)))
    if t<84:return bild(6*(1-((t-81.2)/2.8)**1.6))
    z=1.0+.12*(1-(t-84)/6);M=np.float32([[W/w*z,0,W/2*(1-z)],[0,H/h*z,H/2*(1-z)]]);A=cv2.warpAffine(I[7],M,(W,H));a=e((t-84)/.5);return bild(0)*(1-a)+A*a
if __name__=='__main__':
    a,b=int(sys.argv[1]),int(sys.argv[2]);p=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r',str(F),'-i','-','-c:v','libx264','-threads','2','-crf','20','-pix_fmt','yuv420p',sys.argv[3]],stdin=subprocess.PIPE)
    for n in range(a,b):
        t=n/F;f=zeit(t)
        for i,(u,v) in enumerate(((3,9),(55,63.5),(85,89.4))):
            if u<t<v:c=T[i];al=c[...,3:]/255*e((t-u)/.8)*e((v-t)/.8);f=f*(1-al)+c[...,:3]*al
        f=f*e(t/1.2)*e((90-t)/1.2);p.stdin.write(np.clip(f,0,255).astype(np.uint8).tobytes())
    p.stdin.close();p.wait()
