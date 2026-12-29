#!/usr/bin/env python3
"""Loads the VST3 (Linux or Mac) in a real host library (Spotify's pedalboard, built on JUCE) and plays a chord."""
import os,sys,numpy as np,pedalboard,mido
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,R+'/tools'); import config; p=pedalboard.load_plugin(f"{R}/bin/{'mac' if sys.platform=='darwin' else 'linux'}/{config.load()['FILE']}.vst3")
print(p.name,{k:str(getattr(p,k)) for k in p.parameters if k in('knock','tone','soften','release','drift','tuning','room','volume')})
y=p([mido.Message('note_on',note=k,velocity=90,time=.1) for k in (48,55,60,64)]+[mido.Message('note_off',note=k,time=2) for k in (48,55,60,64)],duration=5,sample_rate=48000)
a=np.abs(y).max(); good=a>.05 and np.isfinite(y).all(); print('ok   VST3 plays, peak %.3f'%a if good else 'FAIL')
def bend(b):       # pitch of A4 in half steps from normal, with the wheel at b
    z=p([mido.Message('pitchwheel',pitch=b,time=0),mido.Message('note_on',note=69,velocity=100,time=.1),mido.Message('note_off',note=69,time=1.9)],duration=2,sample_rate=44100).mean(0)[13000:80000]; Z=np.abs(np.fft.rfft(z*np.hanning(len(z)),1<<19)); F=np.fft.rfftfreq(1<<19,1/44100); w=(F>370)&(F<520); return 12*np.log2(F[w][Z[w].argmax()]/440)
r=[bend(b) for b in(-8192,0,4096,8190,8191,0)]; fine=np.abs(np.array(r)-[-2,0,1,2,2,0]).max()<.06; print('ok  ' if fine else 'FAIL','pitch bend reaches a whole step both ways without jumping',np.round(r,2)); sys.exit(not(good and fine))
