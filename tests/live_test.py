#!/usr/bin/env python3
"""Real-time check through JACK (or PipeWire: run with pw-jack). Starts the standalone app, sends it MIDI, records what it plays."""
import jack,os,queue,re,subprocess,sys,time,numpy as np
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,R+'/tools'); import config; C=config.load(); app=subprocess.Popen([R+'/bin/linux/'+C['FILE']],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
    c=jack.Client('livetest'); mo=c.midi_outports.register('midi'); ins=[c.inports.register('l'),c.inports.register('r')]; q=queue.Queue(); rec=[]
    @c.set_process_callback
    def _(n):
        mo.clear_buffer()
        while not q.empty(): mo.write_midi_event(0,q.get_nowait())
        rec.append(np.stack([p.get_array().copy() for p in ins],1))
    with c:
        for _i in range(80):
            m=c.get_ports(re.escape(C['NAME'])+':.*',is_midi=True,is_input=True); a=c.get_ports(re.escape(C['NAME'])+':.*',is_audio=True,is_output=True)
            if m and len(a)>1: break
            time.sleep(.1)
        else: sys.exit('FAIL the app did not appear in JACK/PipeWire')
        print('ports',[p.name for p in m+a]); c.connect(mo,m[0]); c.connect(a[0],ins[0]); c.connect(a[1],ins[1])
        time.sleep(.5); rec.clear(); t0=len(rec)
        for k in (48,55,60,64): q.put((0x90,k,90)); time.sleep(.3)
        time.sleep(1.2)
        if len(sys.argv)>1: subprocess.call(sys.argv[1],shell=True)
        for k in (48,55,60,64): q.put((0x80,k,0))
        time.sleep(3); y=np.concatenate(rec); sr=c.samplerate
    on=np.abs(y).max(); tail=np.abs(y[-sr//4:]).max(); print('peak %.3f, after release %.5f, %d Hz'%(on,tail,sr)); good=on>.05 and tail<on/100; print('ok   live MIDI in, audio out' if good else 'FAIL'); sys.exit(not good)
finally: app.terminate()
