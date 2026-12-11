"""Generate original geometric product icon with no additional runtime dependency."""
from pathlib import Path
from PIL import Image,ImageDraw
from math import sin,cos,pi
out=Path("assets");out.mkdir(exist_ok=True)
im=Image.new("RGBA",(1024,1024));d=ImageDraw.Draw(im)
d.rounded_rectangle((40,40,984,984),radius=225,fill="#182339")
d.rounded_rectangle((60,60,964,964),radius=211,outline="#465D92",width=10)
cx=cy=512;r=320
pts=[(cx+r*cos(-pi/2+i*pi/3),cy+r*sin(-pi/2+i*pi/3)) for i in range(6)]
d.polygon(pts,fill="#243B67")
d.line(pts+[pts[0]],fill="#9EB9FF",width=34,joint="curve")
for i in [1,3,5]:d.line([(cx,cy),pts[i]],fill="#9EB9FF",width=30)
d.ellipse((477,477,547,547),fill="#C2D3FF")
im=im.resize((256,256),Image.Resampling.LANCZOS)
im.save(out/"app.png");im.save(out/"app.ico",sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
