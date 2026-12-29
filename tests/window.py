#!/usr/bin/env python3
"""Linux: opens the plugin window on an invisible screen and saves pictures of it, to look at after changing the drawing.  window.py [folder]  (default dist/window)
quiet.png: nothing played, playing.png: a chord with the pedals down, dark.png and bright.png: Tone at both ends."""
import os,subprocess,sys,threading,time
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); O=os.path.abspath(sys.argv[1] if len(sys.argv)>1 else R+'/dist/window')
if 'ON_INVISIBLE' not in os.environ: sys.exit(subprocess.call(['xvfb-run','-a','-s','-screen 0 1000x640x24',sys.executable,os.path.abspath(__file__),O],env=dict(os.environ,ON_INVISIBLE='1')))
sys.path.insert(0,R+'/tools'); import config,pedalboard,mido; p=pedalboard.load_plugin(f"{R}/bin/linux/{config.load()['FILE']}.vst3"); os.makedirs(O,exist_ok=True)
import ctypes; X=ctypes.CDLL('libX11.so.6'); H=ctypes.CFUNCTYPE(ctypes.c_int,ctypes.c_void_p,ctypes.c_void_p)(lambda d,e:0); X.XSetErrorHandler(H)      # the test host asks about a window manager, and there is none here: not a reason to stop
stop=threading.Event(); bad=[]
def send(notes=()): p([mido.Message('note_on',note=k,velocity=110,time=.01) for k in notes],duration=.3,sample_rate=48000,reset=False)      # knobs only reach the plugin while it is asked for sound
def snap(n): time.sleep(.8); bad.append(subprocess.call(['import','-window','root','-crop','900x540+0+0','+repage',f'{O}/{n}.png']))
def go():
    try:
        time.sleep(1.5); snap('quiet'); P=p.parameters
        for v,n in ((0.,'dark'),(1.,'bright'),(.5,None)):
            P['tone'].raw_value=v; send()
            if n: snap(n)
        for k in ('soft_pedal','sostenuto_pedal','sustain_pedal'):
            if k in P: P[k].raw_value=1.
        send((36,48,55,60,64,67,73)); snap('playing')
    except Exception as e: bad.append(repr(e))
    finally: stop.set()
threading.Thread(target=go).start(); p.show_editor(stop); print('FAIL' if any(bad) else 'ok   pictures in '+O,[b for b in bad if b] or ''); sys.stdout.flush(); os._exit(any(bad))
