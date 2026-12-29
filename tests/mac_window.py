#!/usr/bin/env python3
"""Mac only: opens the plugin window, takes a picture of the screen (dist/mac-window.png) and closes it. A person has to look at the picture."""
import os,subprocess,sys,threading,time,pedalboard
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,R+'/tools'); import config; p=pedalboard.load_plugin(f"{R}/bin/mac/{config.load()['FILE']}.vst3"); stop=threading.Event()
def snap(): time.sleep(5); subprocess.call(['screencapture','-x',R+'/dist/mac-window.png']); stop.set()
threading.Thread(target=snap).start(); p.show_editor(stop); print('ok   window opened and closed')
