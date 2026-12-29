#!/usr/bin/env python3
"""The picture behind the controls -> assets/photo.jpg, cropped to the shape of the window (5:3) and small enough to build in.
make_photo.py my-photo.jpg [x y]     x and y, 0 to 1: which part to keep where it has to be cropped (0.5 0.5 = the middle)
make_photo.py stand-in               draws something to use until there is a photo. tools/config.py check does not let that one out"""
import os,sys
from PIL import Image,ImageDraw,ImageFilter,ImageOps
W,H=1800,1080; BLUR=(275,350)      # where the blur begins and where it is complete, counted from the top of the window (540 high)
OUT=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'assets','photo.jpg')
if sys.argv[1]=='stand-in':
    im=Image.new('RGB',(W,H),(38,24,17)); d=ImageDraw.Draw(im)
    for y in range(H): t=y/H; d.line([(0,y),(W,y)],fill=(int(118-50*t),int(74-38*t),int(40-22*t)))                          # soundboard
    for i in range(9): d.line([(-200+i*260,0),(200+i*260,H)],fill=(74,44,24),width=3)
    for i in range(110): x=60+i*15.6; d.line([(x,0),(x*.86+170,H)],fill=(214,206,190) if i>30 else (190,128,74),width=2 if i>30 else 5)      # strings, copper ones on the left
    for i,x in enumerate((150,560,1010,1480)): d.polygon([(x,0),(x+58,0),(x*.86+232,H),(x*.86+165,H)],fill=(172,132,58)); d.line([(x+8,0),(x*.86+175,H)],fill=(226,190,106),width=5)   # the iron frame
    d.polygon([(0,150),(W,40),(W,118),(0,238)],fill=(26,18,16)); im=im.filter(ImageFilter.GaussianBlur(1.6)); note=b'stand-in'
else:
    im=ImageOps.exif_transpose(Image.open(sys.argv[1])).convert('RGB'); at=(float(sys.argv[2]),float(sys.argv[3])) if len(sys.argv)>3 else (.5,.5); im=ImageOps.fit(im,(W,H),Image.LANCZOS,centering=at); note=b''
    soft=im.filter(ImageFilter.GaussianBlur(9)).filter(ImageFilter.GaussianBlur(16)); mask=Image.new('L',(1,H)); mask.putdata([max(0,min(255,round(255*(y/H*540-BLUR[0])/(BLUR[1]-BLUR[0])))) for y in range(H)]); im.paste(soft,(0,0),mask.resize((W,H)))      # out of focus behind the switch and the knobs
im.save(OUT,quality=88,optimize=True,comment=note); print(OUT,'%d KB'%(os.path.getsize(OUT)>>10))      # saved anew, so where and with what it was taken is not in it
