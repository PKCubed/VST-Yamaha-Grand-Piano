#!/usr/bin/env python3
"""Reads a recording that may be stored in parts, because GitHub refuses files over 100 MB.
"X.flac" is either that file or "X (part 1 of 3).flac", "X (part 2 of 3).flac" ... played one after the other. Times always count from the start of part 1.
Split a new big recording with:  tools/recording.py split "recordings/X.flac"      (makes the parts and checks them; the big file stays, delete it yourself)"""
import sys,os,re,glob,math,numpy as np,soundfile as sf
class Recording:
    def __init__(s,path):
        b=path[:-5]; s.files=[path] if os.path.exists(path) else sorted(glob.glob(glob.escape(b)+' (part * of *).flac'),key=lambda f:int(re.search(r'\(part (\d+) of',f)[1]))
        if not s.files: raise FileNotFoundError(path)
        if len(s.files)>1 or s.files[0]!=path:
            n=int(re.search(r'of (\d+)\)\.flac$',s.files[0])[1]); assert len(s.files)==n,f'{path}: {len(s.files)} of {n} parts found'
        i=[sf.info(f) for f in s.files]; s.samplerate=i[0].samplerate; s.at=np.cumsum([0]+[q.frames for q in i]); s.frames=int(s.at[-1])
    def read(s,start=0,stop=None,dtype='float64'):
        stop=s.frames if stop is None else min(stop,s.frames); y=[sf.read(f,start=max(start,a)-a,stop=min(stop,b)-a,dtype=dtype,always_2d=True)[0] for f,a,b in zip(s.files,s.at.tolist(),s.at.tolist()[1:]) if start<b and stop>a]
        return np.concatenate(y) if y else np.zeros((0,2),dtype)
def split(path,most=85e6):
    sr=sf.info(path).samplerate; total=sf.info(path).frames; n=math.ceil(os.path.getsize(path)/most); cuts=[0]
    for i in range(1,n):       # the quietest half second within 40 s of an even share: between two notes, once the last has died away
        a=int(total*i/n)-40*sr; y=sf.read(path,start=a,stop=a+80*sr,always_2d=True)[0].mean(1); y=y-y.mean(); w=sr//2; c=np.concatenate([[0],np.cumsum(y*y)]); e=c[w:]-c[:-w]; j=int(e.argmin()); cuts.append(a+j+w//2); print('cut at %.2f s, level there %.0f dB'%(cuts[-1]/sr,10*np.log10(e[j]/w+1e-12)))
    cuts.append(total); out=[f'{path[:-5]} (part {i+1} of {n}).flac' for i in range(n)]
    for f,a,b in zip(out,cuts,cuts[1:]):
        x=sf.read(path,start=a,stop=b,dtype='int32',always_2d=True)[0]; sf.write(f,x,sr,subtype=sf.info(path).subtype); os.system(f'flac -s -f -8 -e -p "{f}"'); print(os.path.basename(f),'%.1f MB'%(os.path.getsize(f)/1e6)); assert os.path.getsize(f)<95e6
    big=sf.SoundFile(path); pos=0
    for f in out:
        with sf.SoundFile(f) as p:
            assert (p.samplerate,p.channels,p.subtype)==(big.samplerate,big.channels,big.subtype)
            while len(x:=p.read(1<<22,dtype='int32')): assert np.array_equal(x,big.read(len(x),dtype='int32')),f; pos+=len(x)
    assert pos==total; print('ok  ',os.path.basename(path),': the parts joined are identical,',pos,'samples')
if __name__=='__main__': assert sys.argv[1]=='split'; [split(p) for p in sys.argv[2:]]
