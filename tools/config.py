#!/usr/bin/env python3
"""Reads plugin.conf.  config.py headers <folder>: writes the two headers the code includes.  config.py sets: the folder of notes.  config.py fill: puts the values into @NAME@ and so on, stdin to stdout.
config.py check: says what still belongs to the template; exits with 1 if this is not ready to give to people."""
import os,re,shlex,sys,datetime
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def load():
    c={}
    for line in open(ROOT+'/plugin.conf',encoding='utf-8'):
        w=shlex.split(line,comments=True)
        if not w: continue
        if len(w)>1 or '=' not in w[0]: sys.exit('plugin.conf, cannot read: '+line)
        a,b=w[0].split('=',1); c[a]=b
    for k in ('BRAND_ID','UNIQUE_ID'):
        if not re.fullmatch('[A-Za-z][A-Za-z0-9]{3}',c[k]) or c[k].islower(): sys.exit(f'plugin.conf: {k} must be 4 letters or digits with at least one capital')
    if not re.fullmatch('[A-Za-z][A-Za-z0-9]*',c['FILE']): sys.exit('plugin.conf: FILE may only have plain letters and digits')
    if not re.fullmatch('[a-z][a-z0-9-]*',c['SLUG']): sys.exit('plugin.conf: SLUG may only have small letters, digits and dashes')
    if not re.fullmatch(r'\d+\.\d+\.\d+',c['VERSION']): sys.exit('plugin.conf: VERSION must look like 1.0.0')
    if len(sets(c))!=1 or len(c['NOISES'].split())>1: sys.exit('plugin.conf: SAMPLES needs one folder, and NOISES at most one')
    if any(len(numbers(c,a))!=len(numbers(c,b)) or numbers(c,a)!=sorted(numbers(c,a)) for a,b in (('CURVE_VELOCITY','CURVE_DB'),('BALANCE_KEYS','BALANCE_DB'))): sys.exit('plugin.conf: CURVE and BALANCE need as many dB values as velocities or keys, from low to high')
    c['YEAR']=str(datetime.date.today().year); return c
def numbers(c,k): return [float(x) for x in c[k].split()]
def curve(c): return numbers(c,'CURVE_DB'),numbers(c,'CURVE_VELOCITY')
def balance(c): return numbers(c,'BALANCE_KEYS'),numbers(c,'BALANCE_DB')
def sets(c): return c['SAMPLES'].split()
def headers(c,folder):
    s=lambda x:'"'+x.replace('\\','\\\\').replace('"','\\"')+'"'; f=lambda x:repr(float(x))+'f'; os.makedirs(folder,exist_ok=True); top='// Made from plugin.conf by tools/config.py. Change it there.\n#pragma once\n'
    a=top+''.join(f'#define PLUGIN_{k} {v}\n' for k,v in dict(NAME=s(c['NAME']),FILE=s(c['FILE']),BRAND=s(c['BRAND']),DESCRIPTION=s(c['DESCRIPTION']),BRAND_ID=c['BRAND_ID'],UNIQUE_ID=c['UNIQUE_ID'],URI=s('urn:pkcubed:'+c['SLUG']),CLAP_ID=s('net.pkcubed.'+c['SLUG']),VERSION_NUMBERS=', '.join(str(int(x)) for x in c['VERSION'].split('.')),LINK_NAME=s(c['LINK_NAME']),LINK_BRAND=s(c['LINK_BRAND'])).items())
    b=top+f"""static constexpr int kSets = 1;                      // sets of notes in the bank
static constexpr bool kHasNoises = {'true' if c['NOISES'] else 'false'};
static constexpr float kCurve[][2] = {{ {', '.join('{ %s, %s }'%(f(v),f(d)) for d,v in zip(*curve(c)))} }};     // velocity, dB
static constexpr int kHardFrom = {int(c['HARD_FROM'])};      // velocity
static constexpr int kUndampedFrom = {int(c['UNDAMPED_FROM'])};
"""
    for n,t in (('PluginConfig.h',a),('InstrumentConfig.hpp',b)):
        p=f'{folder}/{n}'
        if not os.path.exists(p) or open(p,encoding='utf-8').read()!=t:       # only when it changed, so nothing is compiled again for no reason
            open(p+'.new','w',encoding='utf-8').write(t); os.replace(p+'.new',p)
def fill(c,t):                # @IF NOISES@ ... @END@ : only when that is not empty in plugin.conf
    t=re.sub(r'@IF ([A-Z_0-9]+)@\n(.*?)@END@\n',lambda m:m[2] if c[m[1]] else '',t,flags=re.S); return re.sub('@([A-Z_]+)@',lambda m:c[m[1]] if m[1] in c else m[0],t)
def check(c):
    bad=[f'{k} still belongs to the template: {c[k]}' for k,v in dict(NAME='Template Piano',FILE='TemplatePiano',UNIQUE_ID='Tmpl',SLUG='template-piano').items() if c[k]==v]
    if c['UNIQUE_ID']=='TwFt': bad.append('UNIQUE_ID TwFt is Upright Piano')
    if 'PLACEHOLDER LOOK' in open(ROOT+'/src/Look.hpp',encoding='utf-8').read(): bad.append('src/Look.hpp is still the placeholder drawing')
    photo=ROOT+'/assets/photo.jpg'
    if not os.path.exists(photo) or b'stand-in' in open(photo,'rb').read(4096): bad.append('assets/photo.jpg is still the drawn stand-in: tools/make_photo.py puts the real photo there')
    return bad
if __name__=='__main__':
    c=load(); do=sys.argv[1]
    if do=='headers': headers(c,sys.argv[2]); print('ok')
    elif do=='fill': sys.stdout.write(fill(c,sys.stdin.read()))
    elif do=='sets': print(' '.join(sets(c)))
    elif do=='check':
        bad=check(c); print('\n'.join('NOT READY  '+x for x in bad) or 'ok   nothing left from the template'); sys.exit(bool(bad))
    else: sys.exit(__doc__)
