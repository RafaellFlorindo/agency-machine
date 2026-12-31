"""Junta os sons de todas as cenas (no tempo da edição) com a voz: efeito 24 dB abaixo da voz, sem música, -14 LUFS."""
import json,glob,os,subprocess,sys,wave,numpy as np
B=os.path.dirname(os.path.abspath(__file__)); V=os.path.dirname(B); sys.path.insert(0,B); import montar as m
ev=[]
for c,(a,b) in m.CENAS.items():
    for e in json.load(open(f'{V}/motions/{c}.json',encoding='utf8'))['eventos']:
        if e['t']<(b-a)/30: ev.append({**e,'t':round(e['t']+a/30,4)})
ev.sort(key=lambda e:e['t']); json.dump({'dur':m.N/30,'pico':-6,'eventos':ev},open(B+'/eventos.json','w')); print(len(ev),'efeitos')
subprocess.run([sys.executable,'-X','utf8',V+'/../base/som.py',B+'/eventos.json',B+'/fx.wav'],check=True)
le=lambda f:np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',f,'-f','f32le','-ac','2','-ar','48000','-'],capture_output=True).stdout,np.float32).reshape(-1,2)
n=m.N*1600; aj=lambda x:np.pad(x,((0,max(0,n-len(x))),(0,0)))[:n]; vz,fx=aj(le(B+'/voz.wav')),aj(le(B+'/fx.wav'))
def niv(x,p): r=np.sqrt((x[:len(x)//4800*4800].reshape(-1,4800,2)**2).mean((1,2)))+1e-9; r=20*np.log10(r); return np.percentile(r[r>r.max()-35],p)
nv,nf=niv(vz,50),niv(fx,90); g=10**((nv-24-nf)/20); print(f'voz {nv:.1f} dB, efeitos {nf:.1f} dB, ganho {20*np.log10(g):.1f}')
k=np.ones(n)*g; q=int(m.ed(312.9)*48000); k[q:]=g*2                     # no fecho sem fala o efeito pode respirar
x=np.clip(vz+fx*k[:,None],-1,1); w=wave.open(B+'/mix.wav','wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(48000); w.writeframes((x*32767).astype('<i2').tobytes())
