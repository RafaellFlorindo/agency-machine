"""Áudio editado (PCM) a partir do edl.json: mesmos quadros do vídeo, 4 ms de fade em cada emenda."""
import json,subprocess,numpy as np,wave,os
B=os.path.dirname(os.path.abspath(__file__)); E=json.load(open(B+'/edl.json'))
a=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',B+'/../bruto-30p.mov','-f','f32le','-ac','1','-ar','48000','-'],capture_output=True).stdout,np.float32)
o=np.zeros(E['quadros']*1600,np.float32); f=np.linspace(0,1,192)
for e in E['trechos']:
    x=a[e['q_in']*1600:(e['q_in']+e['nq'])*1600].copy(); x[:192]*=f[:len(x[:192])]; x[-192:]*=f[::-1]; o[e['q0']*1600:e['q0']*1600+len(x)]=x
w=wave.open(B+'/voz.wav','wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000); w.writeframes((np.clip(o,-1,1)*32767).astype('<i2').tobytes()); print(len(o)/48000)
