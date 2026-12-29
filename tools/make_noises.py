#!/usr/bin/env python3
"""The piano's own small noises -> samples/noises.  make_noises.py folder-with-recordings takes-noises.json outdir
kinds: release = a hammer falling back, tap = a key landing at the bottom, down / up = the sustain pedal, leftdown / leftup = the soft pedal.
ring, open = a knock on the wood with the sustain pedal up, down: what is left of it when its own sound is taken out is how the wood, or all the open strings, answer (at: about when,
fit: small corrections in dB at 64, 130, 260, 520, 1000, 2000 and 4000 Hz, from comparing with notes recorded on the piano).
at (seconds): where it begins. key (tap): about where on the keyboard it was, heard from its place between left and right.
The noises are used as they were recorded, without noise reduction: that would leave holes in the highs. Only cleanly recorded ones are listed, and each fades out by itself, the highs first.
All come out equally loud; the engine sets their level. ring and open keep theirs, as a number beside them."""
from recording import Recording
import sys,os,json,numpy as np,soundfile as sf,scipy.signal as ss
from fractions import Fraction
from scipy.ndimage import uniform_filter,uniform_filter1d
src,takes,out=sys.argv[1:4]; notes=os.path.join(os.path.dirname(os.path.abspath(out)),'closed','map.json'); TOP=89      # the notes' own tuning; the first key without a damper
# seconds before `at`, length of the fade in, then when the lows and when the highs (from 2 kHz) start and finish fading out, and the lowest frequency kept
SHAPE=dict(release=(.012,.01,.09,.32,.03,.14,60),tap=(.004,.004,.05,.24,.015,.09,60),down=(.03,.03,.45,1.1,.35,.7,50),up=(.03,.03,.4,.9,.3,.6,50),leftdown=(.03,.03,.45,1.1,.35,.7,90),leftup=(.03,.03,.35,.8,.3,.6,90))
BANDS=((60,130),(130,350),(350,1000),(1000,3000))      # taps and hammers: their tone is brought a little closer together here, at most 4 dB
def fall(t,a,b): return np.cos(np.pi/2*np.clip((t-a)/(b-a),0,1))**2
def level(x,sr): y=ss.sosfilt(ss.butter(2,[150,6000],'bp',fs=sr,output='sos'),x,axis=0); w=int(.05*sr); return np.sqrt(np.convolve((y**2).mean(1),np.ones(w)/w,'valid').max())
def raw(R,q):
    sr=R.samplerate; pre,fi,l0,l1,h0,h1,low=SHAPE[q['kind']]; 
    a=int((q['at']-pre)*sr); m=int(.5*sr); x=R.read(a-m,a+int((l1+.1)*sr)); x=ss.sosfilt(ss.butter(2,low,'hp',fs=sr,output='sos'),x,axis=0); lo=ss.sosfiltfilt(ss.butter(2,2000,'lp',fs=sr,output='sos'),x,axis=0)[m:]; x=x[m:]; t=np.arange(len(x))/sr
    if q['kind']!='tap': g=np.sqrt((x**2).mean()/(x**2).mean(0)); x=x*g; lo=lo*g      # the taps keep their place; the others go to the middle
    return ((lo*fall(t,l0,l1)[:,None]+(x-lo)*fall(t,h0,h1)[:,None])*(np.sin(np.pi/2*np.clip(t/fi,0,1))**2)[:,None])[:int(l1*sr)],sr
def tone(x,sr): Z=(np.abs(np.fft.rfft(x,axis=0))**2).sum(1); f=np.fft.rfftfreq(len(x),1/sr); v=np.array([10*np.log10(Z[(f>=a)&(f<b)].sum()) for a,b in BANDS]); return v-v[1]
def even(x,sr,want): d=np.clip((want-tone(x,sr))*.6,-4,4); f=np.fft.rfftfreq(len(x)*2,1/sr); c=[np.sqrt(a*b) for a,b in BANDS]; g=10**(np.interp(np.log(np.maximum(f,1)),np.log(c),d)/20); return np.fft.irfft(np.fft.rfft(x,len(x)*2,axis=0)*g[:,None],axis=0)[:len(x)]
PARTIAL=lambda k:.00025 if k<40 else .0001 if k<60 else .0003 if k<75 else .001      # how much a string's overtones are sharp
def tail(R,q):
    """A quick tap, from the moment its damper touches the string: how the note is stopped, and what goes on ringing in the piano. Returns what rings on, the curves for the note itself, and when the damper came."""
    sr=R.samplerate; g=10**(np.array(json.load(open(os.path.join(os.path.dirname(os.path.abspath(takes)),'gains.json'))).get(q['file'],[0,0]))/20); a=int((q['at']-.6)*sr); x=ss.sosfilt(ss.butter(2,35,'hp',fs=sr,output='sos'),R.read(a,a+int(8*sr))*g,axis=0); w=int(.01*sr)
    e=10*np.log10((x[:len(x)//w*w].reshape(-1,w,2)**2).mean((1,2))+1e-14); hit=int(np.argmax(np.diff(e[50:75])))+51; on=hit*w; k0=q['key']; near=np.flatnonzero((e[hit+300:]>np.roll(e,3)[hit+300:]+10)&(e[hit+300:]>e[hit:hit+10].max()-45)); x=x[:(hit+300+int(near[0])-25)*w if len(near) else len(x)]      # up to the next hit
    b=ss.sosfiltfilt(ss.butter(2,[250,4000] if k0>40 else [80,3000],'bp',fs=sr,output='sos'),x,axis=0); v=uniform_filter1d((b**2).mean(1),int(.04*sr)); v=10*np.log10(v+1e-14); ref=v[on+int(.05*sr)]; late=np.flatnonzero(v[on+int(.05*sr):on+int(.5*sr)]>ref-3); fall=on+int(.05*sr)+int(late[-1]) if k0>40 else on+int(.05*sr)+int(np.flatnonzero(v[on+int(.05*sr):on+int(.6*sr)]>ref-3)[-1])      # the damper has taken 3 dB
    # Where a band has sunk to the noise of the recording, let it go on dying away as it did until then. No noise reduction above that point.
    n=2048; h=n//4; st=lambda y:ss.stft(y,sr,nperseg=n,noverlap=n-h,axis=0)[2]; Z=st(x); f=np.fft.rfftfreq(n,1/sr); ed=np.concatenate([[30],50*2**(np.arange(0,27)/3),[sr/2+1]]); B=[np.flatnonzero((f>=a_)&(f<b_)) for a_,b_ in zip(ed,ed[1:])]; B=[c for c in B if len(c)]; T0=on//h; G=[]
    P=(np.abs(Z)**2).mean(1); quiet=np.abs(st(x[:int(.5*sr)]))**2; last=P[:,-60:].mean(1); N=np.minimum(quiet.mean((1,2)),np.inf); t=np.arange(P.shape[1]); f0=fall//h
    for c in B:
        p=uniform_filter1d(P[c].mean(0),7); nn=max(min(N[c].mean(),np.percentile(p[T0:],8)*1.3),1e-20); under=np.flatnonzero(p[f0:]<nn*5); gg=np.ones(len(t))
        if len(under):
            tc=f0+int(under[0]); s0=max(f0+int(.1*sr/h),tc-int(.7*sr/h)); 
            if tc-s0>8: sl=np.polyfit(np.arange(s0,tc),10*np.log10(np.maximum(p[s0:tc]-nn,nn*.3)),1)[0]
            else: sl=-1.
            sl=np.clip(sl,-60*h/sr/.8,-60*h/sr/4.)*1.; want=p[tc]*10**(sl*(t-tc)/10); gg=np.where(t>=tc,np.sqrt(np.minimum(1,want/np.maximum(p,1e-20))),1)
        G.append(gg)
    mid=[f[c].mean() for c in B]; G=np.array(G); G=np.array([np.interp(np.log(np.maximum(f,20)),np.log(mid),np.log(np.maximum(G[:,j],1e-5))) for j in range(G.shape[1])]).T; y=ss.istft(Z*np.exp(G)[:,None],sr,nperseg=n,noverlap=n-h,freq_axis=0,time_axis=2)[1]; y=y if y.shape[1]==2 else y.T; y=y[:len(x)]
    fall-=int(.03*sr); z=y[fall:fall+int(3.6*sr)].copy(); lv=np.sqrt((y[fall-int(.02*sr):fall+int(.03*sr)]**2).mean()); z*=REF/lv; z*=np.cos(np.pi/2*np.clip((np.arange(len(z))-len(z)+.8*sr)/(.8*sr),0,1))[:,None]**2
    # What rings on: the recording from the point where the damper has done its work and the string's own fall is over. It is moved back to where the damper lands and is there within a moment, under the note, so that it only ever fades and never swells,
    # each range of pitch as much louder as it would have been that much earlier. So it lies under the falling note from the start, and nothing of the note's fall is heard twice.
    lv2=10*np.log10(uniform_filter1d((y**2).mean(1),int(.05*sr))+1e-14); u=int(.1*sr); seek=np.arange(int(.08*sr),int(.6*sr),int(.005*sr)); d0=lv2[fall]; over=[c for c in seek if lv2[fall+c]<d0-FALLEN and lv2[fall+c]-lv2[fall+c+u]<4]; skip=over[0] if over else seek[-1]
    m=int(6.5*sr); z=y[fall+skip:fall+skip+m]*REF/lv; m=len(z); Y=np.abs(st(y))**2; j0=(fall+skip)//h; span=np.arange(j0,min(j0+int(.7*sr/h),Y.shape[-1])); lift=[]
    for c in B: sl=np.polyfit(span,10*np.log10(Y[c].mean((0,1))[span]+1e-20),1)[0]; lift.append(np.clip(-sl*skip/h,0,np.interp(np.log(f[c].mean()),np.log([500,2000]),[EARLIER,EARLIER-7])))
    N2=1<<int(np.ceil(np.log2(m*1.1))); ff=np.fft.rfftfreq(N2,1/sr); z=np.fft.irfft(np.fft.rfft(z,N2,axis=0)*10**(np.interp(np.log(np.maximum(ff,20)),np.log(mid),lift)/20)[:,None],axis=0)[:m]
    i=np.arange(m)/sr; whole=z*(np.cos(np.pi/2*np.clip((i-m/sr+1.2)/1.2,0,1))**2)[:,None]*10**(-(LESS+LOW*np.clip((60-k0)/24,0,1))/20); z=whole*grow(m,sr,GROW)
    # The note itself sinks under the damper (three ranges of pitch, the same filters as in the engine): what was measured, less what the ring already brings. At the end of the table nothing is left of it.
    steps=int(STEP*sr); at=np.arange(STEPS)*steps; curve=[]; env=lambda b:uniform_filter1d((b**2).mean(1),int(.03*sr))
    for b,r in zip(split3(y,sr),split3(z,sr)):
        e=env(b)[fall:fall+m][at]*(REF/lv)**2; note=np.maximum(e-env(r)[at],e*1e-3*np.clip(1-at/skip,0,1)); note=10*np.log10(note/note[0]+1e-13); gone=np.arange(STEPS)*STEP-skip/sr; note-=np.maximum(gone,0)*40; note=np.minimum(np.minimum.accumulate(note),0); note[-1]=-128; curve.append(np.clip(np.round(-2*note),0,255).astype(int))
    return z,curve,(fall-on)/sr,sr,whole
def grow(m,sr,s): return (np.sin(np.pi/2*np.clip(np.arange(m)/sr/s,0,1))**2)[:,None]
FALLEN,EARLIER,GROW,LESS,LOW=[float(q) for q in os.environ.get('RING','22,16,0.05,1,2').split(',')]
STEP,STEPS=.025,32
def split3(x,sr):
    f=lambda c:ss.lfilter([1-np.exp(-2*np.pi*c/sr)],[1,-np.exp(-2*np.pi*c/sr)],x,axis=0); a,b=f(300),f(2000); return a,b-a,x-b
def lines(z,sr):      # the tones that go on ringing: (frequency, strength)
    m=1<<18; u=z[int(.3*sr):int(1.8*sr)]; Z=np.abs(np.fft.rfft(u*np.hanning(len(u))[:,None],m,axis=0)).sum(1); f=np.fft.rfftfreq(m,1/sr); p,_=ss.find_peaks(Z,distance=int(2/f[1])); p=p[(Z[p]>Z.max()*10**(-45/20))&(f[p]>25)&(f[p]<9000)]; return f[p],Z[p]
PROMPT=53      # from this key on the note is gone so quickly after the damper that one hears just when the ring sets in: there it is at full strength at once
def own(z,sr,k,cents,prompt=False):
    """What still rings of the note's own string (tones within 18 cents of its overtones), and everything that rings within 60 cents of them: tones of the piano that this very note woke up."""
    f,_=lines(z,sr); m=1<<19; F=np.fft.rfftfreq(m,1/sr); M=np.zeros(len(F)); W=np.zeros(len(F)); f1=440*2**((k-69+cents/100)/12); Bk=PARTIAL(k)
    for i in range(1,25):
        c=f1*i*np.sqrt((1+Bk*i*i)/(1+Bk)); d=min(max(4,c*.035),f1*.4)
        for x in f[np.abs(1200*np.log2(f/c))<18]: a=max(1.5,.0015*x); M=np.maximum(M,np.cos(np.pi/2*np.clip((np.abs(F-x)-a)/(1.5*a),0,1))**2)
        W=np.maximum(W,np.cos(np.pi/2*np.clip((np.abs(F-c)-d)/(.4*d),0,1))**2)
    Z=np.fft.rfft(z,m,axis=0); back=lambda M:np.fft.irfft(Z*M[:,None],axis=0)[:len(z)]
    if not prompt: return back(M),back(np.maximum(M,W))
    # Picking out such narrow tones blurs their beginning over a fifth of a second. The same filter on a plain step tells how much is missing at each moment: give that back.
    o=0
    for lo,hi in ((0,1000),(1000,2000),(2000,1e9)):
        a=max(1.5,.0015*min(1.4*lo,6000)); h=np.fft.irfft(np.cos(np.pi/2*np.clip((F-a)/(1.5*a),0,1))**2); step=.5*(1+h[0])+np.cumsum(h)[:len(z)]-h[0]; o=o+back(M*((F>=lo)&(F<hi)))/np.maximum(step,.4)[:,None]
    return o,o+back(np.maximum(M,W)-M)
def early(x,sr,k):
    """Sets in at once, and for a moment stronger than what was recorded later on tells: the difference to other taps on the same keys, lined up at the damper (dB below and above 1200 Hz, for how long)."""
    at=[53,59,64,72,88]; lo,hi,t0,t1=(np.interp(k,at,v) for v in ([4.5,4.5,1.5,.5,.5],[5,5,5,1.5,1.5],[.3,.3,.15,.15,.15],[.6,.6,.4,.4,.4])); t=np.arange(len(x))/sr; w=np.cos(np.pi/2*np.clip((t-t0)/(t1-t0),0,1))**2
    l=ss.sosfiltfilt(ss.butter(1,1200,'lp',fs=sr,output='sos'),x,axis=0); return (l*10**(lo*w/20)[:,None]+(x-l)*10**(hi*w/20)[:,None])*grow(len(x),sr,.012)
REF=.12
def frac(r): q=Fraction(r).limit_denominator(200); return q.numerator,q.denominator
def strings(R,q,L=6.):
    sr=R.samplerate; n=4096; h=n//4; N=1<<19; g=10**(np.array(json.load(open(os.path.join(os.path.dirname(os.path.abspath(takes)),'gains.json'))).get(q['file'],[0,0]))/20)
    y=ss.sosfilt(ss.butter(2,35,'hp',fs=sr,output='sos'),R.read(int((q['at']-1.5)*sr),int((q['at']+L+.5)*sr))*g,axis=0); on=int(1.3*sr)+int(np.abs(y[int(1.3*sr):int(1.9*sr)]).max(1).argmax())
    st=lambda x:ss.stft(x,sr,nperseg=n,noverlap=n-h,axis=0)[2]; noise=(np.abs(st(y[:int(1.2*sr)]))**2).mean((1,2)); Z=st(y); M=np.maximum(uniform_filter((np.abs(Z)**2).mean(1)/noise[:,None],(3,7))/3-1,0); a=on//h+4; M[:,a:]=np.minimum.accumulate(M[:,a:],axis=1)
    c=ss.istft(Z*(M/(1+M))[:,None],sr,nperseg=n,noverlap=n-h,freq_axis=0,time_axis=2)[1]; c=c if c.shape[1]==2 else c.T; d=y[on-int(.004*sr):on+int(.04*sr)]; D=(np.abs(np.fft.rfft(d*np.hanning(2*len(d))[len(d):][:,None],N,axis=0))**2).mean(1); f=np.fft.rfftfreq(N,1/sr)
    e=np.concatenate([[0],np.cumsum(D)]); lo=np.searchsorted(f,f/2**.25); hi=np.minimum(np.maximum(np.searchsorted(f,f*2**.25),lo+1),len(D)); E=np.sqrt((e[hi]-e[lo])/(hi-lo)+1e-20); E=np.maximum(E,E.max()*3e-3)      # the knock's own sound, in broad strokes
    late=int(.06*sr); x=c[on+late:on+int(L*sr)].copy(); i=np.arange(len(x))/sr; x*=(np.sin(np.pi/2*np.clip((i-.008)/.02,0,1))**2*np.cos(np.pi/2*np.clip((i-L+2.06)/2,0,1))**2)[:,None]
    fit=10**(np.interp(np.log(np.maximum(f,1)),np.log([64,130,260,520,1000,2000,4000]),q.get('fit',[0]*7))/20)*np.clip((f-35)/15,0,1)*np.clip((6000-f)/800,0,1)      # small corrections, from comparing with a recording of the piano played with the pedal down
    X=np.fft.rfft(x,N,axis=0)*(fit/E)[:,None]; P=(np.abs(X)**2).mean(1); st_=np.arange(24,114)
    for _ in range(3):      # one knock wakes some strings far more than others: bring every semitone close to its neighbourhood, or single notes would bloom
        c=440*2**((st_-69)/12); v=np.array([10*np.log10(np.sort(P[(f>a*2**(-.55/12))&(f<a*2**(.55/12))])[-max(3,int(2/f[1])):].mean()+1e-20) for a in c]); G=np.clip(np.convolve(np.pad(v,9,'edge'),np.hanning(19)/np.hanning(19).sum(),'valid')-v,-15,8)*.8; G=np.interp(np.log(np.maximum(f,1)),np.log(c),G); P=P*10**(G/10); X=X*10**(G/20)[:,None]
    # The same knock has a few sharp peaks, and notes that meet one would ring far too long: press the peaks down, less so high up, where the strings without dampers really do ring
    A=np.sqrt(P)+1e-12; e=np.concatenate([[0],np.cumsum(np.log(A))]); lo=np.searchsorted(f,f/2**.17); hi=np.minimum(np.maximum(np.searchsorted(f,f*2**.17),lo+1),len(A)); m=(e[hi]-e[lo])/(hi-lo)+.3; d=np.log(A)-m; X=X*np.exp(-np.maximum(d,0)*.5)[:,None]
    x=np.fft.irfft(X,axis=0)[:len(x)]
    x[-sr//4:]*=np.linspace(1,0,sr//4)[:,None]; q['gain']=float(np.abs(x).max()/.9); return x/q['gain'],sr
os.makedirs(out,exist_ok=True); [os.remove(f'{out}/{x}') for x in os.listdir(out)]; M=[]; have={}; count={}; T=json.load(open(takes)); X=[]
tails=[q for q in T if q['kind']=='ring']; T=[q for q in T if q['kind']!='ring']; known=json.load(open(notes)); ks=sorted({m['midi'] for m in known}); cent=lambda k:float(np.interp(k,ks,[np.median([m['cents'] for m in known if m['midi']==a]) for a in ks])); done={}; found=[]
for q in tails: done[q['key']]=tail(have.setdefault(q['file'],Recording(f"{src}/{q['file']}")),q); found.append((q['key'],round(done[q['key']][2],3)))
LIKE={31:32}      # G sits between two recorded keys and belongs with the upper one: like the lower one it stops sooner and rings less than all its neighbours
table=[]
for k in range(21,TOP):
    k0=LIKE.get(k,min(done,key=lambda a:(abs(a-k),a))); z,curve,_,sr,whole=done[k0]; table.append(curve); prompt=k>=PROMPT; z=whole if prompt else z; o,near=own(z,sr,k0,cent(k0),prompt); body=z-o
    if k!=k0:      # borrowed from a neighbour: its own tones move to this key's pitch, a little louder instead of the other tones it woke up, which this key would not wake up; the rest keeps its pitch
        a,b=frac(2**((k-k0+(cent(k)-cent(k0))/100)/12)); u=slice(int(.3*sr),int(1.5*sr)); body=z-near; o=ss.resample_poly(o*min(2,np.sqrt((near[u]**2).sum()/((o[u]**2).sum()+1e-20))),b,a,axis=0)
    if prompt: o,body=early(o,sr,k),early(body,sr,k)
    # two files for each key: its own string, tuned with the key, and all the rest, which never changes its pitch
    for n,x,c in (('own',o,cent(k)),('body',body,0.)): n=f"ring_{k:03d}_{n}.flac"; assert np.abs(x).max()<1,(k,np.abs(x).max()); sf.write(f'{out}/{n}',x+(np.random.default_rng(k).random(x.shape)-.5)/32768,sr,subtype='PCM_16'); M.append(dict(kind='ring',key=k,cents=c,out=n))
open(os.path.join(os.path.dirname(os.path.abspath(takes)),'src','Dampers.hpp'),'w').write('// How each key\'s damper stops its string, measured on quick taps: made by tools/make_noises.py. For every key from 21 on, three ranges of pitch (below 300 Hz, up to 2 kHz, above),\n// how far the note has sunk every 25 ms after the damper touches, in half dB.\n#pragma once\nstatic constexpr int kDampFirst = 21, kDampSteps = %d; static constexpr float kDampStep = %gf;\nstatic constexpr unsigned char kDamp[%d][3][%d] = {\n'%(STEPS,STEP,len(table),STEPS)+',\n'.join('    { '+', '.join('{'+','.join(map(str,c))+'}' for c in t)+' }' for t in table)+' };\n')
print('damper touches, seconds after the hit:',found)
for q in T: X.append(dict(open=strings).get(q['kind'],raw)(have.setdefault(q['file'],Recording(f"{src}/{q['file']}")),q))
want={k:np.median([tone(x,sr) for q,(x,sr) in zip(T,X) if q['kind']==k],0) for k in ('tap','release') if any(q['kind']==k for q in T)}
for q,(x,sr) in zip(T,X):
    k=q['kind']
    if k in want: x=even(x,sr,want[k]); e=int(.02*sr); x[-e:]*=np.linspace(1,0,e)[:,None]
    if k !='open': x=x*.1/level(x,sr); x=x*min(1,.9/np.abs(x).max())
    count[k]=count.get(k,0)+1; n=f"{k}_{count[k]:02d}{'_%03d'%q['key'] if 'key' in q else ''}.flac"; sf.write(f'{out}/{n}',x,sr,subtype='PCM_16'); M.append(dict(q,out=n))
json.dump(M,open(out+'/map.json','w'),indent=1); print(count)
