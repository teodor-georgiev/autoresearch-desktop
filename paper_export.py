"""Structured paper exports; no TeX engine or shell execution."""
import io,re,math,textwrap,zipfile,os,tempfile
from pathlib import Path
from paper_store import validate_formula
def escape(s):
 chars={"\\":r"\textbackslash{}","{":r"\{","}":r"\}","$":r"\$","&":r"\&","#":r"\#","%":r"\%","_":r"\_","~":r"\textasciitilde{}","^":r"\textasciicircum{}"}
 return "".join(chars.get(x,x) for x in s)
def blocks(p):
 for l in p["body"].splitlines():
  if l.startswith("# "):yield "heading",l[2:]
  elif l.startswith("## "):yield "subheading",l[3:]
  elif l.strip():yield "text",l
  else:yield "space",""
def figure_name(g):
 if not re.fullmatch(r"[a-f0-9]{32}",g["id"]):raise ValueError("Invalid figure identifier")
 return "figures/"+g["id"]+".png"
def latex_source(p,formulas,graphs):
 parts=[r"\documentclass[11pt,a4paper]{article}",r"\usepackage[utf8]{inputenc}",r"\usepackage[T1]{fontenc}",r"\usepackage{amsmath,amssymb,graphicx,geometry}",r"\geometry{margin=25mm}",r"\title{"+escape(p["title"])+"}",r"\author{"+escape(p["authors"])+"}",r"\date{}",r"\begin{document}",r"\maketitle",r"\begin{abstract}",escape(p["abstract"]),r"\end{abstract}"]
 for k,l in blocks(p):
  parts.append((r"\section{"+escape(l)+"}") if k=="heading" else (r"\subsection{"+escape(l)+"}") if k=="subheading" else escape(l))
 if formulas:
  parts.append(r"\section*{Equations}")
  for f in formulas:parts += [r"\paragraph{"+escape(f["name"])+"}",r"\["+validate_formula(f["latex"])+r"\]"]
 if graphs:
  parts.append(r"\section*{Figures}")
  for g in graphs:parts += [r"\begin{figure}[htbp]",r"\centering",r"\includegraphics[width=0.9\linewidth]{"+figure_name(g)+"}",r"\caption{"+escape(g["name"])+"}",r"\end{figure}"]
 if p["references"].strip():parts += [r"\section*{References}",escape(p["references"])]
 return "\n".join(parts+[r"\end{document}",""])
def safe_renderer():
 import matplotlib
 matplotlib.rcParams['text.usetex']=False

def plot_figure(g):
 safe_renderer()
 from matplotlib.figure import Figure
 f=Figure(figsize=(7,4.2),layout="constrained");ax=f.subplots()
 vals=g["data"];x=[r[0] for r in vals];k=g["chart"]
 if k=="histogram":ax.hist(x,bins=min(30,max(1,int(math.sqrt(len(x))))),edgecolor="white");ax.set_ylabel("Count")
 else:
  y=[r[1] for r in vals]
  if k=="line":ax.plot(x,y,marker="o" if len(x)<80 else None,linewidth=1.6)
  elif k=="scatter":ax.scatter(x,y,s=14,alpha=.7)
  elif k=="bar":ax.bar(x,y)
  else:raise ValueError("Unsupported chart")
  ax.set_ylabel(g["labels"][1],parse_math=False)
 ax.set_xlabel(g["labels"][0],parse_math=False);ax.set_title(g["name"],parse_math=False);ax.grid(axis="y",alpha=.2);ax.set_axisbelow(True)
 return f
def plot_png(g):
 f=plot_figure(g);b=io.BytesIO();f.savefig(b,format="png",dpi=150);f.clear();return b.getvalue()
def equation_png(expr):
 safe_renderer()
 from matplotlib.figure import Figure
 validate_formula(expr);f=Figure(figsize=(7,1.4));f.text(.5,.5,"$"+expr+"$",ha="center",va="center",fontsize=16);b=io.BytesIO();f.savefig(b,format="png",dpi=120,bbox_inches="tight",pad_inches=.25);f.clear();return b.getvalue()
def atomic_output(path,writer):
 p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
 fd,tmp=tempfile.mkstemp(prefix=".paper-",suffix=p.suffix,dir=p.parent);os.close(fd)
 try:writer(Path(tmp));os.replace(tmp,p)
 finally:Path(tmp).unlink(missing_ok=True)
def export_bundle(path,p,formulas,graphs):
 def write(tmp):
  with zipfile.ZipFile(tmp,"w",compression=zipfile.ZIP_DEFLATED) as z:
   z.writestr("paper.tex",latex_source(p,formulas,graphs))
   for g in graphs:z.writestr(figure_name(g),plot_png(g))
   z.writestr("README.txt","Generated LaTeX source. Compile with your own trusted LaTeX installation. No shell escape required.\n")
 atomic_output(path,write)
def export_pdf(path,p,formulas,graphs):
 """Readable structured draft PDF, not a full LaTeX compilation."""
 safe_renderer()
 from matplotlib.backends.backend_pdf import PdfPages
 from matplotlib.figure import Figure
 def write(tmp):
  with PdfPages(tmp,metadata={"Title":p["title"],"Author":p["authors"],"Subject":"Structured research draft"}) as pdf:
   page=0;y=0;f=None
   def fresh():
    nonlocal f,y,page
    if f is not None:pdf.savefig(f);f.clear()
    page+=1;f=Figure(figsize=(8.27,11.69));y=.93
    f.text(.1,.045,"AutoResearch · Structured draft",fontsize=8,color="#64748b",parse_math=False)
    f.text(.9,.045,str(page),fontsize=8,ha="right")
   def line(text,size=10,bold=False,math_expr=False):
    nonlocal y
    step=(size+6)/842
    if y-step<.09:fresh()
    f.text(.1,y,text,fontsize=size,fontweight="bold" if bold else "normal",va="top",parse_math=math_expr)
    y-=step
   def paragraph(text,size=10,bold=False):
    nonlocal y
    for l in text.splitlines() or [""]:
     for s in textwrap.wrap(l,width=max(22,int(1050/size)),break_long_words=True,break_on_hyphens=False) or [""]:line(s,size,bold)
    y-=.012
   fresh();paragraph(p["title"],19,True);paragraph(p["authors"],11)
   paragraph("Abstract",13,True);paragraph(p["abstract"])
   for k,l in blocks(p):
    if k=="space":y-=.01
    else:paragraph(l,14 if k=="heading" else 12 if k=="subheading" else 10,k in ("heading","subheading"))
   if formulas:
    paragraph("Equations",14,True)
    for e in formulas:
     if y<.18:fresh()
     paragraph(e["name"],11,True);line("$"+validate_formula(e["latex"])+"$",13,math_expr=True);y-=.025
   if graphs:
    for g in graphs:
     if y<.49:fresh()
     paragraph(g["name"],12,True)
     from matplotlib.image import imread
     ax=f.add_axes([.1,y-.33,.8,.33]);ax.imshow(imread(io.BytesIO(plot_png(g)),format="png"));ax.axis("off");y-=.35
   if p["references"].strip():paragraph("References",14,True);paragraph(p["references"])
   pdf.savefig(f);f.clear()
 atomic_output(path,write)
