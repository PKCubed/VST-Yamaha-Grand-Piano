#!/usr/bin/env python3
"""Recordings of single presses -> a folder of cleaned, tuned notes with a map.json. Uses every processor core, takes about a minute.
Usage: make_close.py folder-with-recordings takes-closed.json outdir [gains=gains.json firm=115 faintest=20 balance=own]
balance=own: how loud each part of the keyboard is gets measured in this recording instead of taken from plugin.conf, for a recording made from another place
keep: most repeats per group
clean=no: leave the room noise in, to compare
level: this many dB louder, to match another recording
gains: for every recording [left, right], the dB that undo how far the recorder was turned down for it. After that all recordings are on one scale, and louder means hit harder.
firm: the velocity of the usual press in the strongest pass
takes: {file, name, midi, layer (0 soft, 1 medium, 2 hard), start, next}  (seconds; next = where something else begins)
       voices (optional): [[from,to],...] seconds into the note where someone talks
       firm (optional): true for a medium-hard press. Every other press of velocity 90 and up counts as really hard, and those only play from HARD_FROM in plugin.conf
       skip (optional): why this take is not used
       stop (optional): end the note here at the latest, because a key release or a voice follows
Microphone and piano never moved, so how loud a press came out says how hard the key was hit. Every press therefore gets
its own velocity, and presses of a note with nearly the same velocity form a group that the plugin alternates between."""
import os; os.environ['OMP_NUM_THREADS']=os.environ['OPENBLAS_NUM_THREADS']='1'
import sys,json,shutil,numpy as np,soundfile as sf,scipy.signal as ss
from multiprocessing import Pool
from recording import Recording
import config; CONF=config.load()
from scipy.ndimage import median_filter,uniform_filter,uniform_filter1d,gaussian_filter1d,maximum_filter1d
SRC,TAKES,OUT=sys.argv[1:4]; OPT=dict(a.split('=') for a in sys.argv[4:]); ALL=[q for q in json.load(open(TAKES)) if not q.get('skip')]; GAINS=json.load(open(OPT['gains'])) if 'gains' in OPT else {}; RECS={f:Recording(f'{SRC}/{f}') for f in sorted({q['file'] for q in ALL})}; sr=next(iter(RECS.values())).samplerate; TOTAL={f:r.frames/sr for f,r in RECS.items()}; LAST=max(q['layer'] for q in ALL); KEEP=int(OPT.get('keep',3)); LONGEST=25.; NEAR=int(OPT.get('near',10))     # presses within NEAR velocities of each other are repeats; the best KEEP of them stay
SIZES=(4096,8192,16384,32768)           # analysis lengths: short ones follow the hammer, long ones tell a string from the noise right next to it
CURVE=config.curve(CONF)                # loudness in dB -> velocity, from plugin.conf. The engine plays with the same table
FAINTEST=int(OPT.get("faintest",45))    # softer presses are close to the room noise; a slightly firmer one turned down hisses less (about 6 dB at velocity 30)
BALANCE=config.balance(CONF)            # how loud each part of the keyboard is, from plugin.conf
db=lambda p:10*np.log10(p+1e-14)
def read(f,a,b): a=max(0,int(a*sr)); return RECS[f].read(a,int(min(b,TOTAL[f])*sr),'float32').astype(float)*10**(np.array(GAINS.get(f,[0,0]))/20)
def stft(s,N): return ss.stft(s,sr,nperseg=N,noverlap=N-N//4,axis=0,padded=True)[2]       # f,ch,t
def env(y,lo,hi,w=.01):
    e=ss.sosfiltfilt(ss.butter(2,[lo,min(hi,.45*sr)],'bp',fs=sr,output='sos'),y,axis=0).mean(1)**2; h=int(w*sr); n=len(e)//h; return db(e[:n*h].reshape(n,h).mean(1))
def quiet(slot):                         # room noise in one minute of one recording: average of its quietest moments
    f,m=slot; x=read(f,m*60,m*60+60); r=[]
    for N in SIZES: P=np.abs(stft(x,N))**2; f=np.fft.rfftfreq(N,1/sr); lev=P[(f>90)&(f<8000)].sum((0,1)); r.append(P[:,:,lev<=np.percentile(lev,3)].mean(2))
    return r
def clean(s,n,onset,k):
    """Strings and hammer apart. Strings: openings only a few Hz wide around each overtone, so hardly any noise fits through.
    What is left (hammer, wood) is over quickly and closes for good. Every gain is one smooth fade that never reopens, so nothing flickers."""
    i=3 if k<=62 else 2 if k<=86 else 1; faded,full=strings(s,n[i],onset,SIZES[i]); return faded+hammer(s-full,n[0],onset)
def fade(M,on):                          # M: how far above the noise -> gain that only ever falls
    M[:,:on+3]=M[:,on:on+4].max(1,keepdims=True); M=np.minimum.accumulate(M,axis=1); return M/(1+M)
def hold(M,frames): w=int(frames)|1; return maximum_filter1d(M,w,axis=1,origin=-(w//2),mode='constant')
def back(Z,N,L): y=ss.istft(Z,sr,nperseg=N,noverlap=N-N//4,freq_axis=0,time_axis=2)[1]; return (y if y.shape[1]==2 else y.T)[:L]
def strings(s,n,onset,N,over=3.):
    step=N/4/sr; Z=stft(s.astype(np.float32),N); T=Z.shape[2]; on=min(int(round(onset/step)),T-5); P=(np.abs(Z)**2/n[:,:,None]).mean(1); hz=sr/N; f=np.arange(len(P))*hz
    a=min(on+max(1,int(.25/step)),T-2); body=P[:,a:max(a+2,min(on+int(1.5/step)+1,T))].mean(1); wide=int(70/hz)|1
    near=maximum_filter1d(body,2*int(8/hz)+1); peak=(body==near)&(body>np.maximum(8*median_filter(body,wide),5))&(f>24)     # overtones: sharp peaks well above what surrounds them
    open_=np.convolve(peak,np.ones(5),'same')>0                                                                            # just wide enough for the tone itself
    w=max(1,int(.25/step)); M=np.maximum(uniform_filter1d(maximum_filter1d(P,5,axis=0),w,axis=1)/over-1,0)[open_]
    G=np.zeros_like(P); G[open_]=fade(hold(M,2.2/step),on)                                                                 # strings beat: a dip that comes back within 2.2 s stays open
    G[:,on+3:]=np.minimum(gaussian_filter1d(G[:,on+3:],max(.5,.07/step),axis=1),G[:,on+2:on+3])
    return back(Z*G[:,None],N,len(s)),back(Z*open_[:,None,None],N,len(s))
def hammer(s,n,onset,over=3.2):
    N=4096; step=N/4/sr; f=np.fft.rfftfreq(N,1/sr); Z=stft(s.astype(np.float32),N); T=Z.shape[2]; on=min(int(round(onset/step)),T-5); P=(np.abs(Z)**2/n[:,:,None]).mean(1)
    m=np.abs(Z).mean(1); q=m[f>1500][::3]; jump=(q>2.2*median_filter(q,size=(1,25))).mean(0); bad=np.convolve(jump>.12,np.ones(3),'same')>0; bad[:on+int(.35/step)]=False   # clicks after the strike hit all frequencies at once
    for i in np.where(bad)[0]: md=np.median(m[:,max(on+8,i-14):i+15],axis=1); g=np.minimum(1,1.2*md/(m[:,i]+1e-12)); Z[:,:,i]*=g[:,None]; P[:,i]*=g**2
    mix=np.clip((np.arange(T)-on-2)/8,0,1)[None]; snr=uniform_filter(P,size=(5,3))*(1-mix)+uniform_filter(P,size=(5,13))*mix
    G=gaussian_filter1d(fade(hold(np.maximum(snr/over-1,0),.12/step),on),.7,axis=0); G[:,on+3:]=np.minimum(gaussian_filter1d(G[:,on+3:],3.,axis=1),G[:,on+2:on+3])
    return back(Z*G[:,None],N,len(s))
def cents(s,k):                          # weighted by partial strength, corrected for stiffness
    f0=440*2**((k-69)/12); m=s.mean(1)[int(.05*sr):int(2.6*sr)]; M=1<<20; S=np.abs(np.fft.rfft(m*np.hanning(len(m)),M)); F=np.fft.rfftfreq(M,1/sr); r=[]
    if k>=88:                            # up here the strings of one key can be 20 cents apart: aim for the middle of what sounds
        w=(F>f0*(.96 if k<104 else .98))&(F<f0*(1.04 if k<104 else 1.07));   # the very highest are tuned up to 70 cents sharp
        P=S[w]**2; P[P<P.max()*.06]=0; return float((1200*np.log2(F[w]/f0)*P).sum()/P.sum())
    for h in range(1,9):
        fn=f0*h
        if fn>6000 and h>1: break
        w=np.where((F>fn*.97)&(F<fn*1.035))[0]; p=w[S[w].argmax()]; q=S[p]/np.median(S[(F>fn*.85)&(F<fn*1.15)])
        if q>(5 if k>=100 else 30): r.append((h,1200*np.log2(F[p]/fn),np.log(q)))
    if not r: return 0.
    h,c,w=map(np.array,zip(*r)); w=w/h**.5
    if len(h)>=4: A=np.stack([np.ones(len(h)),h**2.],1); return float(np.linalg.lstsq(A*w[:,None],c*w,rcond=None)[0][0])
    return float((c*w).sum()/w.sum())
def survey(q):                           # when was the key let go, how strong is the take, anything disturbing it
    k,a,b=q['midi'],q['start'],q['next']; f0=440*2**((k-69)/12); y=read(q['file'],a-.3,b); e=env(y,max(60,f0*.8),max(900,f0*4)); e=np.convolve(e,np.ones(5)/5,'same'); n=len(e); end=n-int(100*min(1.7,.2*(b-a)))   # the last moments hold the key coming up and the hand moving
    if k<90:                             # a damper makes a fast drop that never comes back
        for i in range(max(130,n-min(450,int(.45*n))),min(end,n-25)):
            if e[i-12:i-7].mean()-e[i+10:i+15].mean()>8 and e[i+12:min(i+130,n-12)].max(initial=-200)<e[i-10]-7 and e[i-10]>-72: end=i-8; break   # a beating string dips too, but recovers
    hi=env(y,2500,12000); md=median_filter(hi,31); t=np.arange(len(hi)); bad=float(np.maximum(hi-md-9,0)[(t>90)&(t<end-10)&(hi>-88)].sum())
    return dict(q,end=round(min(q.get('stop',1e9),a-.3+end*.01),2),strength=round(float(e[25:110].max()),1),bad=round(bad,1))
def cut(job):
    q,n=job; k,a=q['midi'],q['start']; pre=min(.4,a); s=read(q['file'],a-pre,min(q['end'],a+LONGEST+4)); f0=440*2**((k-69)/12); y=s if OPT.get('clean')=='no' else clean(s,n,pre,k)
    y=ss.sosfiltfilt(ss.butter(3,min(90,max(24,.55*f0)),'hp',fs=sr,output='sos'),y,axis=0)
    # exact start: first time the fast envelope passes 12% of the first peak
    e=ss.sosfilt(ss.butter(2,120,'hp',fs=sr,output='sos'),y.mean(1)); w=int(.0015*sr); e=np.sqrt(np.convolve(e**2,np.ones(w)/w,'same')); L=int((pre-.06)*sr); pk=e[L:L+int(.25*sr)].max()
    on=L+int(np.argmax(e[L:]>.12*pk)); y=y[max(0,on-int(.003*sr)):]
    if f0>110 and OPT.get('clean')!='no':      # once the thud of the hammer is over, nothing below the note itself belongs to it: a car or a voice in the house
        r=np.clip((np.arange(len(y))/sr-.35)/.5,0,1)[:,None]; r=r*r*(3-2*r); y=y*(1-r)+r*ss.sosfiltfilt(ss.butter(4,.8*f0,'hp',fs=sr,output='sos'),y,axis=0)
    h=int(.1*sr); E=db(np.add.reduceat((y**2).mean(1),np.arange(0,len(y)-h,h))/h); al=np.where(E>E.max()-72)[0][-1]; T=min(len(y),int((al+6)*h),int(LONGEST*sr)); y=y[:T].copy()
    fi=int(.0015*sr); y[:fi]*=np.sin(np.linspace(0,np.pi/2,fi))[:,None]**2; fo=int(min(.45*T,7*sr)); y[-fo:]*=(np.cos(np.linspace(0,np.pi/2,fo))**2)[:,None]
    for t in q.get('ticks',[]):          # a tick in the recording (something in the room or the case), found by hand: turn the highs down for those few milliseconds
        i=int((t-.011)*sr); m=int(.022*sr); hi=ss.sosfiltfilt(ss.butter(2,1500,'hp',fs=sr,output='sos'),y,axis=0)[i:i+m]; y[i:i+m]-=.75*np.hanning(m)[:,None]*hi
    if q.get('voices'): y=unvoice(y,q['voices'])
    z=ss.sosfilt(ss.butter(1,180,'hp',fs=sr,output='sos'),y[:int(.9*sr)],axis=0); return dict(q,cents=round(cents(s[int(pre*sr):],k),1),loud=float(db((z**2).mean())),lr=float(db((z[:,0]**2).mean())-db((z[:,1]**2).mean())),peak=float(np.abs(y).max()),seconds=round(len(y)/sr,2)),put(q,y)
def put(q,y): f=f"{OUT}.work/{q['midi']}_{q['file'][:-5]}_{q['start']}.npy"; np.save(f,y.astype(np.float32)); return f      # on disk until it is saved: all notes together do not fit into the memory of a small computer
def unvoice(y,spans):                    # someone talking over a ringing note: for those moments no frequency may be louder than a straight line (in dB) from just before to just after
    N=2048; H=N//4; Z=ss.stft(y,sr,nperseg=N,noverlap=N-H,axis=0)[2]; m=np.abs(Z); T=m.shape[2]; w=int(.25*sr/H)
    for a,b in spans:
        i,j=int((a-.12)*sr/H),int((b+.15)*sr/H)
        if j>=T-3: continue
        lo=np.log(m[:,:,max(3,i-w):i].mean(2)+1e-9); hi=np.log(m[:,:,j:j+w].mean(2)+1e-9); x=np.linspace(0,1,j-i); cap=1.2*np.exp(lo[:,:,None]*(1-x)+np.maximum(hi,lo-9)[:,:,None]*x)
        g=np.minimum(1,cap/(m[:,:,i:j]+1e-12)); Z[:,:,i:j]*=uniform_filter1d(g,3,axis=2); m=np.abs(Z)
    return back(Z,N,len(y))
def shaper(order=24):                    # 16 bits leave a faint, steady hiss, and a hard press turns it up. It cannot be avoided, but it can be moved: out of 1 to 13 kHz, where ears are keen, up to above 16 kHz. The piano itself is not filtered. More at the very top would do harm: playing a note back at another pitch folds some of it down again
    n=4096; f=np.arange(n//2+1)*sr/n; t=np.interp(f,[0,1000,2500,5000,9000,14000,17000,24000],[-14,-14,-17,-14,-10,-8,16,16])
    t-=(t[0]/2+t[1:-1].sum()+t[-1]/2)/(n/2); c=np.fft.irfft(t*np.log(10)/20,n); c[1:n//2]*=2; c[n//2+1:]=0; return np.fft.irfft(np.exp(np.fft.rfft(c)),n)[1:order+1]*np.cos(np.linspace(0,np.pi/2,order+1))[:-1]**.5      # the shortest-delay filter with that shape
def save(jobs):                          # many notes side by side, one moment after the other, because every rounding depends on the ones before it
    h=shaper(); K=len(h); jobs=[(q,np.load(f)*g,i) for q,f,g,i in jobs]; n=max(len(y) for _,y,_ in jobs); X=np.zeros((n,2*len(jobs)),np.float32)
    for i,(q,y,_) in enumerate(jobs): X[:len(y),2*i:2*i+2]=y*32767
    jobs=[(q,len(y)) for q,y,_ in jobs]; r=np.random.default_rng(len(jobs)+jobs[0][1]); err=np.zeros((2*K,X.shape[1])); out=np.empty(X.shape,np.int16); at=0; hh=h[::-1]      # err is kept twice, so the last K are always in one piece
    for a in range(0,n,8192):
        D=r.random((min(8192,n-a),X.shape[1])); D-=r.random(D.shape)
        for i in range(len(D)):
            want=X[a+i]+hh@err[at:at+K]; got=np.rint(want+D[i]); err[at]=err[at+K]=got-want; out[a+i]=np.clip(got,-32768,32767); at=(at+1)%K
    for i,(q,m) in enumerate(jobs): sf.write(f"{OUT}/{q['file']}",out[:m,2*i:2*i+2],sr,subtype='PCM_16',compression_level=1.)
if __name__=='__main__':
    shutil.rmtree(OUT+'.work',ignore_errors=True); os.makedirs(OUT+'.work'); os.makedirs(OUT,exist_ok=True); [os.remove(f'{OUT}/{x}') for x in os.listdir(OUT) if x.endswith('.flac')]
    with Pool(max(2,min(6,os.cpu_count()-2))) as p:
        T=p.map(survey,ALL,chunksize=2)
        slots=[(f,m) for f in RECS for m in range(max(1,int(TOTAL[f]//60)))]; found=dict(zip(slots,p.map(quiet,slots,chunksize=1))); noise={}
        for f in RECS:                  # a low note can still ring in its minute's quiet moments: never take more for noise than what the whole recording has
            for i in range(len(SIZES)): x=np.array([found[s][i] for s in slots if s[0]==f]); noise[f,i]=np.minimum(x,1.5*np.median(x,axis=0))
        R=p.map(cut,[(q,[noise[q['file'],i][min(len(noise[q['file'],i])-1,int(q['start']//60))] for i in range(len(SIZES))]) for q in T],chunksize=1); lr=float(np.median([q['lr'] for q,_ in R])); print('left/right balance as recorded: %+.1f dB'%lr)
        same={k:float(np.median([q['cents'] for q,_ in R if q['midi']==k])) for k in {q['midi'] for q,_ in R}}   # one tuning figure per note: its strings are the same in every take
        for q,_ in R: q['cents']=round(same[q['midi']],1)
        mid=lambda l:np.median([q['loud'] for q,_ in R if q['layer']==l and 48<=q['midi']<=72] or [0]); got=np.array([(q['midi'],q['loud']-mid(q['layer'])) for q,_ in R if q['layer']]); w=lambda k:np.exp(-((got[:,0]-k)/5)**2/2)      # each layer against its own middle, smoothed over about an octave
        own=[float((got[:,1]*w(k)).sum()/w(k).sum()) for k in BALANCE[0]]; print('measured BALANCE_DB="%s"   (in plugin.conf: "%s")'%(' '.join('%.1f'%x for x in own),' '.join('%.1f'%x for x in BALANCE[1]))); scale=(BALANCE[0],own) if OPT.get('balance')=='own' else BALANCE
        bal=lambda k:float(np.interp(k,*scale)); ref=float(np.median([q['loud']-bal(q['midi']) for q,_ in R if q['layer']==LAST] or [0]))-float(np.interp(float(OPT.get('firm',100)),CURVE[1],CURVE[0]))      # the usual press of the strongest pass has the velocity given with firm=
        for q,_ in R: q['rel']=round(q['loud']-bal(q['midi'])-ref,1); q['vel']=int(round(float(np.interp(q['rel'],*CURVE))))
        for l in range(LAST+1): v=[q['rel'] for q,_ in R if q['layer']==l]; print('pass %d: usual press %.1f dB = velocity %d, from %.1f to %.1f'%(l,np.median(v),np.interp(np.median(v),*CURVE),min(v),max(v)))
        all_=R; R=[]
        faint=[q for q,_ in all_ if q['vel']<FAINTEST]; print(len(faint),'faintest presses left out:',' '.join(f"{q['name']}@{q['vel']}" for q in faint)); all_=[x for x in all_ if x[0]['vel']>=FAINTEST]
        for k in sorted({q['midi'] for q,_ in all_}):
            left=sorted([x for x in all_ if x[0]['midi']==k],key=lambda x:x[0]['vel']); g=0; want=min(12.,3+.1*max(0,108-k))
            for q,_ in left: q['hard']=q['vel']>=(int(CONF['HARD_FROM']) if q.get('firm') else 90)
            while left:
                near=[x for x in left if x[0]['vel']<=left[0][0]['vel']+NEAR and x[0]['hard']==left[0][0]['hard']]; left=[x for x in left if not any(x is y for y in near)]; near.sort(key=lambda x:min(12,x[0]['bad']/6)+6*max(0,want-(x[0]['end']-x[0]['start']))/want)
                R+=[(dict(q,group=g,take=i),y) for i,(q,y) in enumerate(near[:KEEP])]; g+=1
        jobs=[]
        for q,y in R:                    # stored at one level per key (the keyboard's own balance, smoothed); the engine's velocity curve then plays each press exactly as loud as it was recorded
            t=-23+float(OPT.get('level',0))+bal(q['midi']); g=10**((t-q['loud'])/20); pk=q.pop('peak')*g; lim=min(1,.89/pk)
            q.update(file=f"{q['midi']:03d}_{q['name'].replace('#','s')}_v{q['vel']:03d}_{q['take']+1}.flac",gain_db=round(20*np.log10(g*lim),1),limited_db=round(20*np.log10(lim),1)); jobs.append((q,y,g*lim,len(jobs)))
        jobs.sort(key=lambda j:j[0]['seconds']); p.map(save,[jobs[i:i+12] for i in range(0,len(jobs),12)],chunksize=1); shutil.rmtree(OUT+'.work')
    M=[{a:b for a,b in q.items() if a not in('loud',)} for q,_ in R]; json.dump(M,open(OUT+'/map.json','w'),indent=1)
    for q in M: print(f"{q['name']}v{q['vel']}/{q['take']+1} {q['seconds']}s {q['cents']:+.0f}c g{q['gain_db']:+.0f} S{q['strength']:.0f} bad{q['bad']:.0f} lim{q['limited_db']:.0f} lr{q['lr']:+.0f}",end=' | ')
    print('\n',len(M),'files',round(sum(q['seconds'] for q in M)),'s',sum(os.path.getsize(f"{OUT}/{q['file']}") for q in M)>>20,'MB')
