"""Monta o vídeo: tela (recorte e zoom) + cenas Palco 3D + câmera. Cada quadro sai do edl.json, então imagem e voz usam os mesmos quadros.
uso: montar.py parte q0 q1 saida.mp4 | montar.py foto q saida.png | montar.py tudo"""
import cv2,json,os,sys,subprocess,numpy as np
cv2.setNumThreads(2)
B=os.path.dirname(os.path.abspath(__file__)); V=os.path.dirname(B); E=json.load(open(B+'/edl.json')); T=E['trechos']
W,H=1920,1080; SOBRA=72; N=E['quadros']+SOBRA; os.makedirs(V+'/partes',exist_ok=True)
IV=dict(S1=(0,12.95),S2=(17.9,29.55),S3=(29.55,40.3),S2b=(40.3,43.95),S2c=(55.41,64.3),S4=(64.3,71.95),S5=(82,103.05),S6=(114.35,120),O1=(127.3,137.1),
 S7=(157.6,179.25),S8=(179.4,196.3),S9=(207.75,232),S10=(244.44,257.35),S11=(257.4,286.6),S12=(286.6,310.25),S13=(310.3,None))
def ed(s):                                   # tempo do bruto -> tempo editado (igual ao ed() das cenas)
    for e in T:
        if s<e['in']: return e['ini']
        if s<=e['out']: return e['ini']+s-e['in']
    return E['quadros']/30
def bruto(q):                                # quadro editado -> quadro do bruto
    for e in T:
        if q<e['q0']+e['nq']: return e['q_in']+max(0,q-e['q0'])
    return T[-1]['q_in']+T[-1]['nq']-1
CENAS={c:(round(ed(a)*30), N if b is None else round(ed(b)*30)) for c,(a,b) in IV.items()}
CENAS['S10']=(CENAS['S10'][0],CENAS['S11'][0])   # um quadro de folga: segura o último da cena
# tela: (ini, fim, recorte inicial, recorte final, quadro congelado) em tempo do bruto
TELA=[(12.95,17.9,(330,230,640,360),(370,255,560,315),16.5),(43.95,55.41,(74,90,1060,596),(74,150,900,506),None),
 (71.95,82,(74,290,700,394),(74,290,660,371),None),(103.05,114.35,(74,330,640,360),(74,335,610,343),None),
 (120,137.2,(170,84,1072,603),(180,94,1040,585),None),
 (137.2,157.6,(290,130,860,484),(300,140,820,461),None),(196.3,207.75,(170,84,1072,603),(180,94,1010,568),205.),
 (232,244.44,(172,108,1024,576),(182,112,940,529),None)]
Q=[(round(ed(a)*30),round(ed(b)*30),r0,r1,g) for a,b,r0,r1,g in TELA]
# leitura exata: o ffmpeg conta os quadros desde o início (a busca do OpenCV neste arquivo erra até 8 quadros = câmera fora da voz)
BW,BH=1280,720; pos=[-1,None,None]; cong={}
def abre(q,extra=()): return subprocess.Popen(['ffmpeg','-v','error','-i',V+'/bruto.mp4','-vf',f'select=gte(n\\,{q})','-fps_mode','passthrough',*extra,'-f','rawvideo','-pix_fmt','bgr24','-'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
def um(p): b=p.stdout.read(BW*BH*3); assert len(b)==BW*BH*3; return np.frombuffer(b,np.uint8).reshape(BH,BW,3)
def ler(q):
    if pos[2] is None or q<pos[0] or q>pos[0]+900: pos[2]=abre(q); pos[0]=q-1
    while pos[0]<q: pos[1]=um(pos[2]); pos[0]+=1
    return pos[1]
def congela(q):
    if q not in cong: p=abre(q,('-frames:v','1')); cong[q]=um(p); p.wait()
    return cong[q]
# trechos em que a tela gravada já mudou para outra página (ou mostra nomes reais): segura o último quadro bom
SEGURA=[(71.5,73.4,73.4),(54.75,55.6,54.75),(80.45,82.2,80.45),(108.3,114.7,108.3),(150.9,157.8,150.9),(232,238.5,238.5)]
def limpa(f,seg):                            # apaga a câmera original e o nome das unidades da clínica
    f=f.copy(); x0,c0,c1=(904,800,840) if seg>=232 else (966,930,963)
    col=np.median(f[22:195,c0:c1],1).astype(np.uint8); f[22:195,x0:1267]=col[:,None]
    if 114<=seg<157.8:                       # procura a frase na tela inteira (ela rola) e borra só ela
        if 'frase' not in cong: cong['frase']=congela(int(146*30))[390:407,546:657].copy()
        _,v,_,(x,y)=cv2.minMaxLoc(cv2.matchTemplate(f[84:700,170:966],cong['frase'],cv2.TM_CCOEFF_NORMED))
        if v>.75: x+=170; y+=84; z=f[y-3:y+20,x-6:x+118]; z[:]=cv2.GaussianBlur(z,(0,0),9)
    return f
def tela(f,r):
    x,y,w,h=r; s=W/w; M=np.float32([[s,0,-x*s+(s-1)/2],[0,s,-y*s+(s-1)/2]])
    o=cv2.warpAffine(f,M,(W,H),flags=cv2.INTER_LANCZOS4,borderMode=cv2.BORDER_REPLICATE); return cv2.addWeighted(o,1.45,cv2.GaussianBlur(o,(0,0),1.6),-.45,0)
PIP=(1436,794,448,250); GR=(110,310,820,458); masc={}
def mascara(w,h,r):
    if (w,h) not in masc:
        m=np.zeros((h*4,w*4),np.uint8); R=r*4; cv2.rectangle(m,(R,0),(w*4-R,h*4),255,-1); cv2.rectangle(m,(0,R),(w*4,h*4-R),255,-1)
        for c in((R,R),(w*4-R-1,R),(R,h*4-R-1),(w*4-R-1,h*4-R-1)): cv2.circle(m,c,R,255,-1)
        a=cv2.resize(m,(w,h),interpolation=cv2.INTER_AREA).astype(np.float32)/255; p=60; s=cv2.GaussianBlur(np.pad(a,p),(0,0),18)*.42; masc[(w,h)]=(a[...,None],s[...,None],p)
    return masc[(w,h)]
def camera(o,f,g):                           # cartão com cantos redondos e sombra
    x,y,w,h=[int(round(v)) for v in g]; a,s,p=mascara(w,h,int(22+14*(w-448)/372)); c=cv2.resize(f[27:188,972:1260],(w,h),interpolation=cv2.INTER_CUBIC)
    y0,x0=y-p+14,x-p; ya,xa=max(0,y0),max(0,x0); yb,xb=min(H,y0+h+2*p),min(W,x0+w+2*p)
    o[ya:yb,xa:xb]=(o[ya:yb,xa:xb]*(1-s[ya-y0:yb-y0,xa-x0:xb-x0])).astype(np.uint8)
    o[y:y+h,x:x+w]=(o[y:y+h,x:x+w]*(1-a)+c*a).astype(np.uint8)
class Leitor:                                # cena gravada, lida em ordem pelo ffmpeg (alfa incluído na O1)
    def __init__(s,c,q):
        s.alfa=c=='O1'; s.n=4 if s.alfa else 3; s.q=q-1; s.f=None
        s.p=subprocess.Popen(['ffmpeg','-v','error','-ss',f'{max(0,q-.5)/30 if q else 0:.5f}','-i',f"{V}/motions/{c}.{'mov' if s.alfa else 'mp4'}",'-f','rawvideo','-pix_fmt','bgra' if s.alfa else 'bgr24','-'],stdout=subprocess.PIPE)
    def pega(s,q):
        while s.q<q:
            b=s.p.stdout.read(W*H*s.n); s.q+=1
            if len(b)<W*H*s.n: break
            s.f=np.frombuffer(b,np.uint8).reshape(H,W,s.n)
        return s.f
lei={}
def cena(c,q):
    if c not in lei: lei[c]=Leitor(c,q-CENAS[c][0])
    return lei[c].pega(q-CENAS[c][0])
def quadro(q):
    qb=bruto(q); f=ler(qb); seg=qb/30; m=next((c for c,(a,b) in CENAS.items() if c!='O1' and a<=q<b),None)
    if m: o=cena(m,q).copy()
    else:
        a,b,r0,r1,g=next(t for t in Q if t[0]<=q<t[1]); k=(q-a)/max(1,b-a); k=k*k*(3-2*k)
        if g is None: g=next((c for x,y,c in SEGURA if x<=seg<y),None)
        o=tela(limpa(f if g is None else congela(int(round(g*30))),seg if g is None else g),[u+(v-u)*k for u,v in zip(r0,r1)])
        if CENAS['O1'][0]<=q<CENAS['O1'][1]:
            z=cena('O1',q); al=z[...,3:].astype(np.float32)/255; o=(o*(1-al)+z[...,:3]*al).astype(np.uint8)
    if q<round(ed(312.9)*30):
        a,b=round(ed(12.3)*30),round(ed(12.95)*30); k=min(1,max(0,(q-a)/(b-a))); k=4*k**3 if k<.5 else 1-(2-2*k)**3/2
        camera(o,f,[u+(v-u)*k for u,v in zip(GR,PIP)])
    return o
def parte(q0,q1,s):
    p=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1920x1080','-r','30','-i','-','-vf','scale=out_color_matrix=bt709:out_range=tv','-c:v','libx264','-preset','veryfast','-crf','10','-pix_fmt','yuv420p','-g','30',
      '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-threads','4',s],stdin=subprocess.PIPE)
    for q in range(q0,q1): p.stdin.write(quadro(q).tobytes())
    p.stdin.close(); assert p.wait()==0
if __name__=='__main__':
    a=sys.argv
    if a[1]=='parte': parte(int(a[2]),int(a[3]),a[4])
    elif a[1]=='foto': cv2.imwrite(a[3],quadro(int(a[2])))
    elif a[1]=='info': print(N,CENAS,[(x[0],x[1]) for x in Q]); fal=[q for q in range(N) if not any(c!='O1' and a<=q<b for c,(a,b) in CENAS.items()) and not any(t[0]<=q<t[1] for t in Q)]; print('sem imagem:',fal)
    elif a[1]=='tudo':
        n=4; c=[N*i//n for i in range(n+1)]; fs=[f'{V}/partes/p{i}.mp4' for i in range(n)]
        ps=[subprocess.Popen([sys.executable,__file__,'parte',str(c[i]),str(c[i+1]),fs[i]]) for i in range(n)]; assert all(p.wait()==0 for p in ps)
        open(V+'/partes/l.txt','w').write(''.join(f"file 'p{i}.mp4'\n" for i in range(n)))
        subprocess.run(['ffmpeg','-v','error','-y','-f','concat','-i',V+'/partes/l.txt','-c','copy',V+'/partes/imagem.mp4'],check=True)
