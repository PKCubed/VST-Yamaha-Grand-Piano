#!/usr/bin/env python3
"""Offline sound checks, no audio hardware needed: tuning, evenness, strength, repeats, stress, release. Exits non-zero on failure."""
import os,subprocess,sys,tempfile,threading,numpy as np,scipy.signal as ss
from concurrent.futures import ThreadPoolExecutor
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); T=tempfile.mkdtemp(); X=T+'/render'
sys.path.insert(0,R+'/tools'); import config,json,re; C=config.load(); KS=config.sets(C); config.headers(C,T+'/config'); NOISES=bool(C['NOISES'])
subprocess.check_call(['g++','-O3','-std=gnu++17','-I'+T+'/config',f'-DASSET_DIR="{R}/assets"',R+'/tests/render.cpp',R+'/src/Bank.cpp','-o',X,'-pthread'])
sr=44100; ok=True; pool=ThreadPoolExecutor(4); pool2=ThreadPoolExecutor(3); num=iter(range(10**6))
def render(ev,sec,*p):       # parameters are index=value, in the order of src/Params.hpp. Starts from the bare recordings: natural tuning, no room, no mechanics
    n=str(next(num)); open(T+'/e'+n,'w').write('\n'.join('%f %d %d %d'%e for e in ev)); subprocess.check_call([X,T+'/e'+n,str(sec),T+'/o'+n,'5=100','6=0','9=0','12=0','13=0',*p],stdout=subprocess.DEVNULL)
    y=np.fromfile(T+'/o'+n,'f4').reshape(-1,2); os.remove(T+'/o'+n); return y
go=lambda *a:pool.submit(render,*a)
M_=json.load(open(f'{R}/{KS[0]}/map.json')); db=lambda v:float(np.interp(v,*config.curve(C)[::-1])); GAP=db(64)     # what plugin.conf promises for velocity 64 against 100
def check(name,good,info=''):
    global ok; ok&=bool(good); print('ok  ' if good else 'FAIL',name,info)
def notes(hits,gap=3.,*p):   # a list of (key, velocity), each alone, silence in between
    ev=[]
    for i,(k,v) in enumerate(hits): ev+=[(i*gap+.0005,0x90,k,v),((i+1)*gap-.02,0xB0,120,0)]
    n=round(gap*sr); return go(ev,len(hits)*gap,*p),n
cut=lambda h:[h[0].result()[i*h[1]:(i+1)*h[1]-int(.03*sr)] for i in range(len(h[0].result())//h[1])]
HP=ss.butter(1,180,'hp',fs=sr,output='sos'); loud=lambda y:20*np.log10(np.sqrt((y[:sr]**2).mean())+1e-9)
SETS=[('Soft',50),('Medium',100)]
A=[notes([(k,v) for k in range(21,109)],3.,'5=0',*f) for _,v,*f in SETS]
S=[notes([(k,v) for v in range(4,128,3)],1.2) for k in (36,60,84)]; V=[notes([(k,v) for v in (64,100,30,50,80,127)],1.5) for k in (36,48,60,72,84)]
Q=[notes([(k,v)]*7,65536/sr) for k in (36,48,60,64,72,76,84) for v in (64,105)]; W=notes([(q['midi'],q['vel']) for q in M_],1.5); F=notes([(k,v) for k in range(21,109) for v in (1,64,65,127)],.12)
P=[go([(i*.02,0x90,30+(i*7)%60,100) for i in range(400)]+[(0,0xB0,64,127)],9)]; E=go([(0,0x90,60,90),(1,0x80,60,0)],4)
for (name,*_),h in zip(SETS,A):
    c=[]; Y=cut(h); lv=[loud(y) for y in Y]   # both sides together: on G#4 the two microphones partly cancel in mono
    for k,y in zip(range(21,109),Y):
        s=y.mean(1)[int(.08*sr):]; F_=np.fft.rfftfreq(1<<19,1/sr); Z=np.abs(np.fft.rfft(s*np.hanning(len(s)),1<<19)); f=440*2**((k-69)/12)*(4 if k<44 else 2 if k<56 else 1); w=(F_>f*.96)&(F_<f*1.04); P_=Z[w]**2; P_[P_<P_.max()*(.06 if k>=88 else 1)]=0; c.append(1200*np.log2((F_[w]*P_).sum()/P_.sum()/f))   # high keys: middle of the strings, which can be 20 cents apart
    j=int(np.abs(c[:80]).argmax()); check(name+': Tuning at 0 is in tune',max(map(abs,c[:80]))<12,'worst %.0f cents (key %d), top octave %.0f'%(c[j],j+21,max(map(abs,c[80:]))))
    d=np.abs(np.diff(lv)); e_=np.abs(np.diff([loud(ss.sosfilt(HP,y,axis=0)) for y in Y])); check(name+': neighbouring keys are even',e_.max()<2.5 and d.max()<4,'biggest step %.1f dB at key %d (with the deep rumble of the lowest strings: %.1f at key %d), level %.0f dB'%(e_.max(),e_.argmax()+21,d.max(),d.argmax()+21,np.mean(lv)))
w=[max(-np.diff([loud(y) for y in cut(h)])) for h in S]; check('harder is never clearly quieter',max(w)<1.,'worst dip %.1f dB'%max(w))
g=[max(np.diff([loud(y) for y in cut(h)])[8:]) for h in S]; check('no jump where soft becomes medium',max(g)<2.5,'biggest step %.1f dB'%max(g))
# which recording a key gets: the same rule as in src/Bank.cpp
alt=[np.abs(y[0]-y[1]).max()>.02*np.abs(y[0]).max() for y in map(cut,Q)]; twice={(q['midi'],q['group']) for q in M_ if q['take']}; firm=lambda v:min(1,max(0,(v-60)/25)); G_={(q['midi'],q['group']):round(np.mean([p['vel'] for p in M_ if (p['midi'],p['group'])==(q['midi'],q['group'])])) for q in M_}; H_={(q['midi'],q['group']):q['hard'] for q in M_}; own_=lambda k,h:[g for (m,i),g in G_.items() if m==k and H_[(m,i)]==h]
may=lambda q,v:v>=int(C['HARD_FROM']) or not q['hard'] and (G_[(q['midi'],q['group'])]<95 or v>=G_[(q['midi'],q['group'])]-10) or q['hard'] and not any(x>=50 for x in own_(q['midi'],False)) and G_[(q['midi'],q['group'])]==min(own_(q['midi'],True)); picked=lambda k,v:min([q for q in M_ if may(q,v)],key=lambda q:6*abs(k-q['midi'])+4*(q['midi']<k)+(.25-.12*firm(v))*max(0,v-q['vel'])+(.09+.08*firm(v))*max(0,q['vel']-v)+.008*max(0,q['vel']-v-25)**2); should=[(lambda q:(q['midi'],q['group']) in twice)(picked(k,v)) for k in (36,48,60,64,72,76,84) for v in (64,105)]
check('repeated notes alternate between takes where there is more than one',sum(alt)>=.6*sum(should),'%d alternate, %d of %d places tried have more than one'%(sum(alt),sum(should),len(alt)))
bal=lambda k:np.interp(k,*config.balance(C)); lo_,hi_=config.curve(C)[0][0],config.curve(C)[0][-1]; hp=ss.butter(1,180,'hp',fs=sr,output='sos'); e=np.array([20*np.log10(np.sqrt((ss.sosfilt(hp,y[:int(.9*sr)],axis=0)**2).mean())+1e-9)-bal(q['midi'])-max(lo_,min(hi_,q['rel'])) for q,y in zip(M_,cut(W))]); e=(e-np.median(e))[[24<q['midi']<100 for q in M_]]
check('each press plays as loud as it was recorded',np.percentile(np.abs(e),90)<2,'%d presses, typical error %.1f dB, 9 in 10 within %.1f dB'%(len(e),np.median(np.abs(e)),np.percentile(np.abs(e),90)))
y=cut(F); check('every key sounds at every strength',min(np.abs(q).max() for q in y)>2e-6,'%d tried'%len(y))
for m,h in zip(('',),P): y=h.result(); check(m+'400 pedalled notes',np.isfinite(y).all() and np.abs(y).max()<=1,'peak %.2f'%np.abs(y).max())
lv=[[loud(y) for y in cut(h)] for h in V]; d=np.mean([[x-l[1] for x in l] for l in lv],0); check('velocity 64 is as much softer than 100 as plugin.conf says',abs(d[0]-GAP)<1.5 and max(abs(l[0]-l[1]-GAP) for l in lv)<2.5,'%.1f dB below (plugin.conf: %.1f); 30: %.0f, 50: %.0f, 80: %.0f, 127: %+.0f'%(-d[0],-GAP,d[2],d[3],d[4],d[5]))
rms=lambda y,a,b:20*np.log10(np.sqrt((y[int(a*sr):int(b*sr)]**2).mean())+1e-9)
def restrike(pedal):         # hard, then the same key softly a second later
    d=[(0,0xB0,64,127)] if pedal else []; h=[(.01,0x90,48,115),(.5,0x80,48,0)]; s_=[(1.5,0x90,48,35)]; return [render(d+x,4.) for x in (h,h+s_)]
K=[48,55,64]; hard=[(.01,0x90,k,115) for k in K]; lone=render(hard,4.5); part=lambda y:rms(y,2.2,4)-rms(lone,2.2,4)
T8=[1.5+.4*i for i in range(8)]; O=lambda t,k:(t,0x80,k,0); N=lambda t,k:(t,0x90,k,18); alone=render(hard,8.); up=8.; many=lambda o:[(up,0x80,k,0) for k in K]*o
soft={'nothing closed until the pedal comes up':([N(t,k) for t in T8 for k in K],9),'old note closed as the new one starts':([x for t in T8 for k in K for x in (O(t,k),N(t,k))],1),'closed 12 ms before':([x for t in T8 for k in K for x in (O(t-.012,k),N(t,k))],1),
 'closed 40 ms before':([x for t in T8 for k in K for x in (O(t-.04,k),N(t,k))],1),'closed 3 ms after':([x for t in T8 for k in K for x in (N(t,k),O(t+.003,k))],1),'each tap closed as the finger lifts':([x for t in T8 for k in K for x in (N(t,k),O(t+.12,k))],1),
 'a pedal message':([(.005,0xB0,64,127)]+[O(1.2,k) for k in K]+[x for t in T8 for k in K for x in (N(t,k),O(t+.12,k))]+[(up,0xB0,64,0)],0)}
soft_=[(n,go(hard+x+many(o),12.,'14=0')) for n,(x,o) in soft.items()]
for n,h in soft_:
    y=h.result(); d=[rms(y,a,b)-rms(alone,a,b) for a,b in ((2,3),(4,5),(6,7.9))]; check('pedal, '+n+': eight soft taps leave the hard chord ringing',min(d)>-1 and max(d)<3,'%+.1f, %+.1f, %+.1f dB early, middle, late'%tuple(d)); check('   ... and it stops when the pedal comes up',np.abs(y[int(11*sr):]).max()<1e-3)
d=part(render(hard+[(1.2,0x80,k,0) for k in K]+[(1.5,0x90,k,20) for k in K],4.5)); check('without the pedal a key let go is damped',d<-15,'%+.1f dB'%d)
one,two=restrike(True); r=rms(two,1.7,3.5)-rms(one,1.7,3.5); check('pedal down: a soft press leaves the hard note ringing',-1.<r<3.,'level with the extra press %+.1f dB'%r)
y=render([(0,0xB0,64,127)]+[(.01+i*.15+q,c,60,100) for i in range(40) for q,c in ((0,0x90),(.08,0x80))]+[(8,0xB0,64,0)],11.); check('pedal down: 40 fast repeats stay in bounds and stop with the pedal',np.abs(y).max()<=1 and np.abs(y[int(10.*sr):]).max()<1e-3,'last second of repeats vs first %+.1f dB'%(rms(y,5,6)-rms(y,0,1)))
def chordfloor(v,*f):           # ten keys held: what is left between and above the notes once the hammers have died away
    y=render([(0,0x90,k,v) for k in (36,43,48,52,55,60,64,67,72,76)],6.,*f).mean(1)[2*sr:5*sr]; Z=np.abs(np.fft.rfft(y*np.hanning(len(y))))/(len(y)/4); F_=np.fft.rfftfreq(len(y),1/sr); w=(F_>5000)&(F_<14000); return 10*np.log10((Z[w]**2).sum()+1e-14)
q=list(pool2.map(lambda a:chordfloor(*a),[a[1:] for a in SETS])); check('ten-key chord does not hiss',max(q)<-85,', '.join('%s %.0f dB'%(a[0],x) for a,x in zip(SETS,q)))
def bands(tone):             # how much the Tone knob lifts each part of the sound, against flat
    y=render([(i*.3,0x90,k,100) for i,k in enumerate((36,48,55,60,64,72,79,84,91,96))],4.,'1=%d'%tone).mean(1); Z=np.abs(np.fft.rfft(y*np.hanning(len(y))))**2; F_=np.fft.rfftfreq(len(y),1/sr); return np.array([10*np.log10(Z[(F_>a)&(F_<b)].sum()) for a,b in ((60,200),(250,600),(2000,4000),(9000,14000))])
z,dk,br=pool2.map(bands,(0,-100,100)); dk,br=dk-z,br-z; check('Tone darker: more bass, upper middle and highs well down',6<dk[0]<9.5 and dk[2]-dk[1]<-15 and dk[3]-dk[1]<-20,'bass, middle, upper middle, top: %+.0f %+.0f %+.0f %+.0f dB'%tuple(dk))
check('Tone brighter: the lift is mostly at the very top',br[3]-br[1]>14 and 3<br[2]-br[1]<8,'%+.0f %+.0f %+.0f %+.0f dB'%tuple(br))
def kinks(ev,at,sec):        # sudden corners in the wave right at the given moments, against the wave just before. A click is 10 or more
    d=np.abs(np.diff(render(ev,sec),3,axis=0)); lag=88; r=[]
    for t in at: i=int(t*sr)//64*64+lag; r.append(max(d[i-8:i+8,c].max()/(d[i-900:i-12,c].max()+1e-7) for c in (0,1)))
    return max(r)
at=[1+i*.8 for i in range(12)]; keys=[36+i*4 for i in range(12)]
w=[kinks([x for t,k in zip(at,keys) for x in ((t-.6,0x90,k,110),(t-gap,0x80,k,0),(t,0x90,k,1),(t+.1,0x80,k,0),(t+.101,0xB0,120,0))],at,11.) for gap in (.01,.03,.048)]
check('no click when a key is struck again right after its release',max(w)<3,'gaps of 10, 30, 48 ms: %.1f, %.1f, %.1f'%tuple(w))
ev=[(0,0xB0,64,127)]+[(.05+i*.03,0x90,36+(i*7)%50,100) for i in range(95)]; at=[3.2+i*.05 for i in range(30)]; ev+=[(t,0x90,36+(i*11)%50,1) for i,t in enumerate(at)]
w=kinks(ev,at,5.); check('no click when more notes ring than there is room for',w<3,'%.1f'%w)
ev=[(0,0xB0,64,127)]+[(.1+b*.5+i*.004,0x90,k,122) for b in range(12) for i,k in enumerate((36+b%3*5,48+b%3*5,55+b%3*5,60+b%3*5,64+b%3*5,67+b%3*5,72+b%3*5))]
y,q=render(ev,7.),render(ev,7.,'7=-12')*10**.6; j=int(np.abs(q).max(1).argmax()); g=(np.abs(y)/np.maximum(np.abs(q),1e-9)).max(1); ok_=(np.abs(q).max(1)>.2); step=np.abs(np.diff(np.where(ok_,g,np.nan))); step=step[np.isfinite(step)]
check('loud passages are turned down smoothly, never cut off',np.abs(y).max()<.96 and step.max()<.02,'would peak at %.2f, peaks at %.2f, volume moves %.2f%% per sample at most'%(np.abs(q).max(),np.abs(y).max(),100*step.max()))
# The three pedals
def held(cc,k=55): y=render([(0,0xB0,64,cc),(.01,0x90,k,100),(.5,0x80,k,0)],4.,'14=0'); return rms(y,2.,2.5)
h_=[held(c) for c in (0,24,34,44,54,63,64,127)]; check('half-pedaling: the higher the pedal, the longer a note rings on',all(b>=a-.01 for a,b in zip(h_,h_[1:])) and h_[3]>h_[0]+8 and h_[3]<h_[-1]-4 and abs(h_[0]-h_[1])<.1 and abs(h_[-1]-h_[-2])<.1,'at 0 24 34 44 54 63 64 127: '+' '.join('%.0f'%x for x in h_)+' dB')
wob=[(.01,0x90,55,100),(.5,0x80,55,0)]+[(.0+i*.05,0xB0,64,[70,50][i%2]) for i in range(60)]; y=render(wob,4.,'14=0'); f_=rms(y,2.,2.5)-h_[-1]; check('half-pedaling: a foot trembling around the middle does not chop the note off',-16<f_<0,'%.0f dB against a pedal held still'%f_)
if NOISES: d_=render(wob,3.,'13=100')-render(wob,3.); n_=(np.abs(d_).max(1)[:len(d_)//4410*4410].reshape(-1,4410).max(1)>1e-3).sum(); d2=render([(0,0xB0,64,70),(.01,0x90,55,100),(.5,0x80,55,0)],3.,'13=100')-render([(0,0xB0,64,70),(.01,0x90,55,100),(.5,0x80,55,0)],3.); check('   ... and the pedal is not heard again and again',np.abs(d_-d2).max()<.02 or n_<16,'%d of 30 moments with noise'%n_)
def ring(ev,k,sec=4.,a=2.5,b=3.5):      # level of one key's own tone late on
    y=render(ev,sec).mean(1)[int(a*sr):int(b*sr)]; Z=np.abs(np.fft.rfft(y*np.hanning(len(y)),1<<18)); F_=np.fft.rfftfreq(1<<18,1/sr); f=440*2**((k-69)/12); return 20*np.log10(Z[(F_>f*.985)&(F_<f*1.015)].max()+1e-9)
song=lambda *x:sorted([(.01,0x90,48,100),(1.2,0x80,48,0),(1.,0x90,64,100),(1.4,0x80,64,0),*x]); down_,up_=(.5,0xB0,66,127),(2.,0xB0,66,0)
l_=ring(song((.5,0xB0,64,127)),64); a_=[ring(song(*x),k) for x in ((),(down_,),(down_,up_)) for k in (48,64)]; check('sostenuto holds the notes that were down, not the later ones, and lets go',a_[2]>a_[0]+25 and a_[3]<l_-30 and a_[4]<a_[2]-12,'the later note is %.0f dB under what the sustain pedal leaves of it, the held one falls %.0f dB when the pedal comes up'%(l_-a_[3],a_[2]-a_[4]))
y,z=render(song(down_),4.),render(song((.5,1,11,1)),4.); check('the Sostenuto pedal switch works like the real pedal',np.abs(y-z).max()<1e-6)
def bright(y): Z=np.abs(np.fft.rfft(y[:sr].mean(1)))**2; F_=np.fft.rfftfreq(sr,1/sr); return 10*np.log10(Z[(F_>2000)&(F_<8000)].sum()/Z[(F_>60)&(F_<2000)].sum())
a_,b_,c_=[cut(notes([(k,v) for k in range(36,97,4) for v in (45,70,100)],1.2,*x)) for x in ((),('8=1',),('8=0.5',))]; d=[np.median([loud(q)-loud(p) for p,q in zip(a_,o)]) for o in (b_,c_)]; q=np.median([bright(q)-bright(p) for p,q in zip(a_,b_)]); check('soft pedal: softer and mellower, halfway in between',-4<d[0]<-1.5 and d[0]<d[1]<-.5 and q<-.5,'%.1f dB (half: %.1f), highs another %.1f dB'%(d[0],d[1],q))
y,z=render([(0,0xB0,67,127),(.1,0x90,60,90)],2.),render([(.1,0x90,60,90)],2.,'8=1'); check('the Soft pedal switch works like the real pedal',np.abs(y-z).max()<1e-6)
ev=[(0,0xB0,64,127)]+[(.05+i*.03,0x90,36+(i*7)%50,60) for i in range(100)]+[(3.5,0x90,k,110) for k in (52,59,64)]; y=[ring(ev[:-3]+[q for q in ev[-3:]],k,5.,3.6,4.6)-ring(ev[:-3],k,5.,3.6,4.6) for k in (52,59,64)]; check('a chord struck while everything rings is heard whole',min(y)>3,'each note adds %s dB'%' '.join('%.0f'%x for x in y))
if NOISES:
    def releases(ks,m): e=[(.01,0x90,k,64) for k in ks]+[(1.,0x80,k,0) for k in ks]; return render(e,2.5,'9=%d'%m,'12=%d'%m)
    one=releases([60],100)-releases([60],0); many=releases([48,52,55,60,64,67,72,76],100)-releases([48,52,55,60,64,67,72,76],0); pk=lambda y,a,b:20*np.log10(max(np.sqrt((y[i:i+2205]**2).mean()) for i in range(int(a*sr),int(b*sr),500))+1e-9)
    o_,m_,n_=pk(one,1.,1.6),pk(many,1.,1.6),pk(releases([60],0),0,.9); check('Hammers: a key let go is heard at once, well under a soft note',-40<o_-n_<-15 and np.argmax(np.abs(one[sr:]).max(1))/sr<.17,'%.0f dB'%(o_-n_))
    KINDS={q['kind'] for q in json.load(open(f"{R}/{C['NOISES'].split()[0]}/map.json"))}
    tp=pk(one,0,.5)-n_; 'tap' in KINDS and check('Key taps: a key landing is heard under its note',-40<tp<-12 and np.argmax(np.abs(one[:sr//2]).max(1))/sr<.08,'%.0f dB'%tp)
    check('Hammers: eight keys let go together do not thump',m_-o_<6,'%+.1f dB against one'%(m_-o_))
    ped=[(.2,0xB0,64,127),(2.2,0xB0,64,0)]; y,z=render(ped,4.,'13=100'),render(ped,4.); check('Pedals: the sustain pedal is heard going down and coming up, silent at 0',pk(y,.2,.8)>-60 and pk(y,2.2,2.8)>-60 and np.abs(z).max()<1e-6,'%.0f, %.0f dB'%(pk(y,.2,.8),pk(y,2.2,2.8)))
    ped=[(.2,0xB0,67,127),(2.2,0xB0,67,0)]; y,z=render(ped,4.,'13=100'),render(ped,4.); check('Pedals: the soft pedal is heard both ways, silent at 0',pk(y,.2,.8)>-60 and pk(y,2.2,2.8)>-60 and np.abs(z).max()<1e-6,'%.0f, %.0f dB'%(pk(y,.2,.8),pk(y,2.2,2.8)))
    pr=lambda n:[render([(.1,0x90,60,90),(.6,0x80,60,0),(.8,0xB0,64,127),(1.4,0xB0,64,0)],2.,f'{i}={n}') for i in (9,12,13)]; a_,b_=pr(0),pr(100); check('each noise knob changes only its own noises',all(np.abs(p[:int(w*sr)]-q[:int(w*sr)]).max()<1e-6 for p,q,w in zip(a_,b_,(.09,.59,.79))) and all(np.abs(p-q).max()>1e-4 for p,q in zip(a_,b_)))
nt=[(.01,0x90,60,100),(.5,0x80,60,0)]; a_,b_,c_=render(nt,4.,'10=1'),render([(0,0xB0,64,127)]+nt,4.),render(nt,4.); check('the Sustain pedal switch holds notes like the real pedal',np.abs(a_-b_).max()<1e-6 and rms(a_,2.5,3.5)-rms(c_,2.5,3.5)>20)
if NOISES:
    pe=[(.2,0xB0,64,127),(1.5,0xB0,64,0)]; f_,g_,h_=(render(pe,3.,'13=100','1=%d'%x) for x in (0,-100,100)); check('Tone leaves the noises of the piano alone',np.abs(f_-g_).max()<1e-7 and np.abs(f_-h_).max()<1e-7 and np.abs(f_).max()>1e-4)
kn=[(.2,0x90,60,90),(1.,0x80,60,0)]; k0,k5,k1=[render(kn,1.,'0=%d'%v) for v in(0,50,100)]; a,b=np.abs(k5-k0).max(),np.abs(k1-k0).max(); check('Knock: heard at 100, half as strong at 50',b>1e-4 and abs(a/b-.5)<.02,'%.0f dB under the note, ratio %.2f'%(20*np.log10(np.abs(k0).max()/max(b,1e-9)),a/max(b,1e-9)))
def sharp(m): e=[x for i in range(60) for x in ((.1+i*.12,0x90,48+i%24,20),(.18+i*.12,0x80,48+i%24,0))]; d=render(e,8.,'9=%d'%m,'12=%d'%m)-render(e,8.); h=np.abs(np.diff(d,2,axis=0)).max(1); h=h[:len(h)//441*441].reshape(-1,441).max(1); h=np.sort(h); return h[-1]/h[-15]
if NOISES: q=sharp(100); check('Key taps and Hammers: no single noise clicks out from the rest',q<2.5,'sharpest %.1f times the 15th sharpest'%q)
def wander(*p):              # pitch of one long note over time, in cents
    y=render([(0,0x90,69,100)],7.,'5=0',*p).mean(1); h=int(.1*sr); z=y*np.exp(-2j*np.pi*440*np.arange(len(y))/sr); z=np.convolve(z,np.hanning(2205)/1102,'same')[int(.4*sr):int(5.5*sr)]; f=np.diff(np.unwrap(np.angle(z[::h])))/(2*np.pi*.1); c=1200*np.log2(1+f/440); return np.percentile(c,90)-np.percentile(c,10)
q=list(pool2.map(lambda d:wander('4=%d'%d),(0,50,100))); own=[max(0,x*x-q[0]**2)**.5 for x in q[1:]]; check('Drift: wobbles, and more so the higher it is',24<own[1]<44 and own[0]<own[1],'added at 50 and 100: %.0f, %.0f cents (this note wavers %.0f by itself)'%(*own,q[0]))
y=E.result(); check('note stops after release',np.abs(y[int(2.5*sr):]).max()<1e-4)
sh=[(.1,0x90,60,100),(.3,0x80,60,0)]; a_,b_,c_=(render(sh,5.,'14=%d'%v) for v in (0,50,100)); q=[rms(y,.7,.9)-rms(a_,.15,.3) for y in (a_,b_,c_)]; check('Resonance: a short note rings on softly, 0 = not at all, 100 = at least four times as much',q[0]<-60 and -52<q[1]<-36 and 10<q[2]-q[1]<15,'%.0f, %.0f, %.0f dB against the note, 0.5 s after it ends'%tuple(q)); check('   ... and dies away by itself',rms(b_,3.5,4.5)<-95,'%.0f dB'%rms(b_,3.5,4.5))
def swell(k): y=render([(.1,0x90,k,100),(.22,0x80,k,0)],1.4); n=int(.05*sr); y=y[int(.22*sr):]; e=10*np.log10((y[:len(y)//n*n].reshape(-1,n,2)**2).mean((1,2))+1e-12); return max((e-np.minimum.accumulate(e))[e>-75],default=0)
q=[(swell(k),k) for k in range(24,90,3)]; check('Resonance: grows out of the note, no key swells up again after a short tap',max(q)[0]<7,'at most %.1f dB, key %d'%max(q))
cp=lambda d:rms(render([(.1,0x90,60,100),(.6,0x80,60,0),(.6+d,0xB0,64,127)],2.,'14=0'),1.,1.5); q=[cp(d) for d in (0,.06,.6)]; check('a pedal pressed just after the key is let go still catches the note',q[0]-q[1]<14 and q[1]-q[2]>20,'0.06 s later %.0f dB softer, 0.6 s later %.0f dB'%(q[0]-q[1],q[0]-q[2]))
ld=[rms(render([(.1,0x90,k,100),(.4,0x80,k,0)],2.),1.,1.5) for k in (88,89)]; check('no dampers from F7 up (middle C = C5)',ld[1]-ld[0]>15,'half a second after letting go: %.0f dB on the last damped key, %.0f dB on the next'%tuple(ld))
pd=[(0,0xB0,64,127),(.1,0x90,41,100),(3.,0xB0,64,0),(3.,0x80,41,0)]; a_,b_=(render(pd,5.,'14=%d'%v) for v in (0,50)); w=[rms(b_-a_,1.,2.5)-rms(a_,1.,2.5),rms(b_,4.4,4.9)-rms(b_,2.,2.9)]; check('Resonance: with the pedal down the other strings ring along, and stop when it comes up',-20<w[0]<4 and w[1]<-35,'%.0f dB against the note, %.0f dB after the pedal comes up'%tuple(w))
lp=[(.1,0x90,k,70) for k in (53,60,67,75)]+[(.4,0xB0,64,127)]; a_,b_=(render(lp,1.5,'14=%d'%v) for v in (0,50)); w=rms(b_-a_,.41,.49)-rms(b_-a_,.7,.9); check('Resonance: a pedal pressed just after a chord brings the other strings in softly, not with a jolt',w<-7,'the first 0.1 s %.0f dB below what it grows to'%w)
rp=[(0,0xB0,64,127),(.1,0x90,60,100),(.6,0x80,60,0),(1.5,0xB0,64,0),(1.8,0xB0,64,127)]; a_,b_=(render(rp[:n],4.) for n in (4,5)); w=[rms(b_,2.1,2.6)-rms(b_,1.2,1.5),rms(b_,2.1,2.6)-rms(a_,2.1,2.6)]; check('Resonance: pressing the pedal again does not bring back what the dampers have stopped',w[0]<-35 and w[1]<8,'%.0f dB against before the pedal came up, %.0f dB above leaving it up'%tuple(w))
d=(render(pd,3.)-render(pd,3.,'14=0'))[:,0]; h=ss.sosfilt(ss.butter(4,7500,'hp',fs=sr,output='sos'),d)[int(.3*sr):]; w=20*np.log10(np.abs(h).max()/d.std()+1e-9); check('Resonance: the answer of the open strings has no ticks in it',w<-60,'loudest one %.0f dB below it'%-w)
al=[[render([(0,0xB0,64,127),(.1,0x90,k,80)],2.2,'14=%d'%v) for v in (0,50)] for k in range(26,96,5)]; q=[rms(b,.8,2.)-rms(a,.8,2.) for a,b in al]; check('   ... evenly: no key blooms far above the rest',max(q)<9 and np.median(q)<4,'adds %.1f dB, at most %.1f'%(np.median(q),max(q)))
w=kinks([(0,0xB0,64,127),(.05,0x90,45,110),(.05,0x90,57,110)]+[(1+i*.4,0xB0,64,127*(i%2)) for i in range(8)],[1+i*.4 for i in range(8)],5.); check('no click when the pedal moves while everything rings',w<3,'%.1f'%w)
a_,b_=render([(.1,0x90,96,100),(.3,0x80,96,0)],3.),render([(.1,0x90,96,100)],3.); check('the top strings have no dampers: letting go changes little',abs(rms(a_,1.,1.5)-rms(b_,1.,1.5))<4,'%.1f dB'%(rms(a_,1.,1.5)-rms(b_,1.,1.5)))
sys.exit(not ok)
