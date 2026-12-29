#!/usr/bin/env python3
"""Pack the sample folder into the one bank the plugin embeds.  make_bank.py bank.bin "samples/noises ..." samples/closed [samples/open ...]
The folder of notes is SAMPLES in plugin.conf. Hammer knocks come from it too.
The noises go in the same order: kinds 2 to 9 = key release, sustain pedal down, up, key tap, soft pedal down, up, answer of the wood, answer of the open strings (these two with their loudness instead of cents). Taps have the key they were recorded on. A position without its own noises uses those of the first.
map.json gives every recording its key, its velocity (vel), whether it was a really hard press (hard), and group/take: takes of one group are repeats, played in turn.
Which recording a key press uses is decided in src/Bank.cpp."""
import sys,json,struct,numpy as np,soundfile as sf,scipy.signal as ss,io
out,REL,*D=sys.argv[1:]; d=D[0]; E=[]; M=sorted([dict(q,set=i,dir=f) for i,f in enumerate(D) for q in json.load(open(f+'/map.json'))],key=lambda q:(q['set'],q['midi'],q['group'],q['take'])); key=lambda q:(q['set'],q['midi'],q['group']); ids=sorted({key(q) for q in M}); assert len(ids)<65535
for q in M:
    v=round(np.mean([p['vel'] for p in M if key(p)==key(q)]))
    E.append(((0,q['midi'],q['set'],0),q['cents'],(ids.index(key(q)),v,q['take'],q['hard']),open(f"{q['dir']}/{q['file']}",'rb').read()))
M=[q for q in M if q['set']==0]; top=[max([q for q in M if q['midi']==k and q['take']==0],key=lambda q:q['vel']) for k in sorted({q['midi'] for q in M if q['vel']>80} or {q['midi'] for q in M})[-3:]]
for q in top:      # hammer knock: the top keys are almost all wood and felt below 1.7 kHz
    y,sr=sf.read(f"{d}/{q['file']}"); y=ss.sosfiltfilt(ss.butter(4,[70,1700],'bp',fs=sr,output='sos'),y[:int(.32*sr)],axis=0)
    n=int(.2*sr); y[-n:]*=(np.cos(np.linspace(0,np.pi/2,n))**2)[:,None]; y*=.35/np.abs(y).max()
    b=io.BytesIO(); sf.write(b,y,sr,format='FLAC',subtype='PCM_16'); E.append(((1,60,0,0),0.,(0,0,0,0),b.getvalue()))
for i,f in enumerate(REL.split()):
    for q in json.load(open(f+'/map.json')): E.append(((2+['release','down','up','tap','leftdown','leftup','ring','open'].index(q['kind']),q.get('key',72),i,0),q.get('gain',q.get('cents',0.)),(0,0,0,0),open(f"{f}/{q['out']}",'rb').read()))
off=8+24*len(E); h=b'BNK5'+struct.pack('<I',len(E)); body=[]
for a,c,x,b in E: h+=struct.pack('<4BfIIHBBB3x',*a,c,off,len(b),*x); off+=len(b); body.append(b)
open(out,'wb').write(h+b''.join(body)); print(len(E),'regions in',len(ids),'groups',off//1024,'KB')
