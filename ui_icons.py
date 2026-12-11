"""Small original line icons drawn locally; no remote assets."""
from PIL import Image,ImageDraw,ImageTk
ICONS=("folder","plug","paper","chart","activity","journal","terminal","refresh","open","save","export","formula","image","bot")
def icon_image(name):
 if name not in ICONS:raise ValueError("Unknown icon")
 scale=3;im=Image.new("RGBA",(18*scale,18*scale));d=ImageDraw.Draw(im);c="#8fcfc5"
 def line(*points):d.line([(int(x*scale),int(y*scale)) for x,y in points],fill=c,width=4,joint="curve")
 def box(x,y,a,b):d.rounded_rectangle((x*scale,y*scale,a*scale,b*scale),radius=3,outline=c,width=4)
 def circle(x,y,r):d.ellipse(((x-r)*scale,(y-r)*scale,(x+r)*scale,(y+r)*scale),outline=c,width=4)
 if name in ("folder","open"):
  line((2,14),(2,5),(7,5),(9,7),(15,7),(15,14),(2,14));line((2,14),(5,9),(17,9),(15,14))
 elif name=="plug":
  line((6,2),(6,6));line((12,2),(12,6));box(4,6,14,10);line((9,10),(9,16))
 elif name in ("paper","journal","save"):
  box(3,2,15,16)
  if name=="save":box(6,3,12,7);box(6,10,12,15)
  else:
   for y in (6,9,12):line((6,y),(12,y))
 elif name in ("chart","activity"):
  line((2,3),(2,15),(16,15));line((4,12),(7,8),(10,10),(15,4))
 elif name=="terminal":
  box(1,3,17,15);line((4,6),(8,9),(4,12));line((10,12),(14,12))
 elif name=="refresh":
  d.arc((3*scale,3*scale,15*scale,15*scale),start=40,end=320,fill=c,width=4);line((15,2),(15,7),(10,7))
 elif name=="export":
  box(3,8,15,16);line((9,2),(9,12));line((5,8),(9,12),(13,8))
 elif name=="formula":
  line((15,3),(4,3),(9,9),(4,15),(15,15))
 elif name=="image":
  box(2,3,16,15);circle(6,7,1.3);line((3,14),(8,9),(11,12),(14,8),(16,11))
 elif name=="bot":
  box(2,5,16,15);line((9,2),(9,5));circle(6,10,1);circle(12,10,1)
 return im.resize((18,18),Image.Resampling.LANCZOS)
def icon(master,name):
 return ImageTk.PhotoImage(icon_image(name),master=master)
def decorate_tabs(notebook,mapping):
 notebook._ar_icons=[]
 for tab in notebook.tabs():
  label=notebook.tab(tab,"text").strip()
  if label in mapping:
   im=icon(notebook,mapping[label]);notebook._ar_icons.append(im);notebook.tab(tab,image=im,compound="left")
